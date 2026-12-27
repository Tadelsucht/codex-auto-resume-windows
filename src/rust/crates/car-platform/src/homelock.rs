//! Two locks: the installer's, which is waited for, and our own home's, which is held (`win/homelock.py`,
//! `win/folderid.py`).
//!
//! While an installation, a repair or an update holds its lock nothing starts a watcher, and a watcher holds an
//! exclusive lock on the home it is watching for its whole life, so two of them cannot run over one state. The lock
//! is a byte-range lock on the first byte of a file of ours (`LockFileEx`, exclusive, fail at once) - the range
//! `msvcrt.locking` locks - so a Rust watcher and a Python watcher exclude one another.
//!
//! No `LockFileEx`/byte-lock probe exists anywhere in this tool on a file of Codex's, by design: acquiring the
//! thread writer lock, even for microseconds, could make the ChatGPT app's own try-lock fail.

use std::fs::File;
use std::os::windows::io::AsRawHandle;
use std::path::{Path, PathBuf};

use windows::Win32::Foundation::{ERROR_ACCESS_DENIED, ERROR_FILE_NOT_FOUND, HANDLE};
use windows::Win32::Storage::FileSystem::{
    FILE_ATTRIBUTE_DIRECTORY, LOCKFILE_EXCLUSIVE_LOCK, LOCKFILE_FAIL_IMMEDIATELY, LockFileEx,
    UnlockFileEx,
};
use windows::Win32::System::IO::OVERLAPPED;
use windows::core::HRESULT;

use crate::kernel::refuse_if_squatted;
use crate::names::{INSTALL_LOCK, identity_lock_path};
use crate::paths::wide;
use crate::win::Handle;
use car_machine::domain::errors::AdapterError;

const READ_CONTROL: u32 = 0x0002_0000;

/// True while an installation, repair or update holds its lock; it only opens the mutex, never waits on it and
/// never owns it, even for an instant. A name that does not exist is no installation - and nor is one a program of lower
/// rights or of another account made, which would keep every watcher from starting for as long as it liked.
pub fn install_in_progress() -> bool {
    installation_holds(INSTALL_LOCK)
}

fn installation_holds(name: &str) -> bool {
    match crate::win::open_mutex(READ_CONTROL, &wide(name)) {
        // The handle is closed at once: the lock is only looked at. One whose maker cannot be told is an installation's.
        Ok(handle) => {
            Handle::new(handle).is_none_or(|handle| match refuse_if_squatted(handle, true) {
                Ok(_) => true,
                Err(squatted) => squatted.open.is_some(),
            })
        }
        // Its maker may always ask who made it, and an installer lets this account: one refused is neither's.
        Err(error) => ![ERROR_FILE_NOT_FOUND, ERROR_ACCESS_DENIED]
            .map(|code| HRESULT::from_win32(code.0))
            .contains(&error.code()),
    }
}

/// `<volume serial>-<file index>` of the folder `path` names, as 8 and 16 lowercase hex digits - or None where it
/// cannot be told: no such folder, a file, or a folder Windows will not open. It names the folder whatever it is
/// spelled as (a junction, a subst drive, a share of the same disk). Read only.
pub fn folder_identity(path: &Path) -> Option<String> {
    if !path.is_dir() {
        return None;
    }
    let found = crate::files::information(path)?;
    if found.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY.0 == 0 {
        return None;
    }
    let index = (u64::from(found.nFileIndexHigh) << 32) | u64::from(found.nFileIndexLow);
    Some(format!("{:08x}-{:016x}", found.dwVolumeSerialNumber, index))
}

fn locked_range() -> OVERLAPPED {
    OVERLAPPED::default()
}

/// A file of ours with its first byte held exclusively.
struct Held {
    file: File,
}

impl Held {
    fn take(path: &Path) -> Result<Held, AdapterError> {
        if let Some(parent) = path.parent() {
            let safe = || {
                use car_machine::pyfile::ordinary;
                parent.parent().is_some_and(|top| ordinary(top, true))
                    && ordinary(parent, true)
                    && ordinary(path, false)
            };
            if !safe() {
                return Err(AdapterError("home_lock_unavailable"));
            }
            std::fs::create_dir_all(parent).map_err(|_| AdapterError("home_lock_unavailable"))?;
            if !safe() {
                return Err(AdapterError("home_lock_unavailable"));
            }
        }
        // Shared for reading and writing only, as os.open shares: a held lock cannot be deleted (Remove-HomeLocks).
        let file = car_machine::pyfile::options()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(path)
            .map_err(|_| AdapterError("home_lock_unavailable"))?;
        if !file.metadata().is_ok_and(|meta| meta.len() == 0) {
            return Err(AdapterError("home_lock_unavailable"));
        }
        let mut range = locked_range();
        // SAFETY: the handle belongs to `file`, which outlives the lock.
        let locked = unsafe {
            LockFileEx(
                HANDLE(file.as_raw_handle()),
                LOCKFILE_EXCLUSIVE_LOCK | LOCKFILE_FAIL_IMMEDIATELY,
                None,
                1,
                0,
                &mut range,
            )
        };
        if locked.is_err() {
            return Err(AdapterError("home_lock_busy"));
        }
        Ok(Held { file })
    }
}

impl Drop for Held {
    fn drop(&mut self) {
        let mut range = locked_range();
        // SAFETY: the range this value locked.
        unsafe {
            let _ = UnlockFileEx(HANDLE(self.file.as_raw_handle()), None, 1, 0, &mut range);
        }
    }
}

/// An exclusive lock, for the watcher's whole life, on our own files for one Codex home: the one named by the
/// home's resolved path (as since v0.6.0, so a watcher of an earlier version is still excluded by the same
/// spelling) and one named by the folder's identity, which no spelling changes. Either busy is busy, and nothing is
/// left held. A folder whose identity cannot be read now is locked by its path alone; a home that needs it
/// (`require_identity`) is not locked at all then: "home_unavailable".
pub struct HomeLock {
    pub home: PathBuf,
    pub root: String,
    pub path: PathBuf,
    pub require_identity: bool,
    pub identity: Option<String>,
    path_lock: Option<Held>,
    id_lock: Option<Held>,
}

impl HomeLock {
    pub fn new(
        codex_home: &str,
        base: Option<&str>,
        require_identity: bool,
    ) -> Result<Self, AdapterError> {
        let root = crate::names::lock_root(base).ok_or(AdapterError("home_lock_unavailable"))?;
        let path = crate::names::home_lock_path(codex_home, Some(&root))
            .ok_or(AdapterError("windows_required"))?;
        Ok(HomeLock {
            home: PathBuf::from(codex_home),
            root,
            path,
            require_identity,
            identity: None,
            path_lock: None,
            id_lock: None,
        })
    }

    pub fn held(&self) -> bool {
        self.path_lock.is_some()
            && self.id_lock.is_some()
            && folder_identity(&self.home) == self.identity
    }

    /// A default home can appear after startup. Bind it before building its engine.
    /// Never transfer a running engine's claims to a replacement folder.
    pub fn ready(&mut self) -> bool {
        if self.path_lock.is_some() && self.id_lock.is_none() {
            let Some(id) = folder_identity(&self.home) else {
                return false;
            };
            let Ok(lock) = Held::take(&identity_lock_path(&self.root, &id)) else {
                return false;
            };
            self.id_lock = Some(lock);
            self.identity = Some(id);
        }
        self.held()
    }

    pub fn enter(&mut self) -> Result<(), AdapterError> {
        let identity = folder_identity(&self.home);
        // A default home that does not exist yet may bind later (ready). A folder
        // Windows cannot identify, including a dangling link, is not such a home.
        if identity.is_none()
            && (self.require_identity
                || !std::fs::symlink_metadata(&self.home)
                    .is_err_and(|e| e.kind() == std::io::ErrorKind::NotFound))
        {
            return Err(AdapterError("home_unavailable"));
        }
        let first = Held::take(&self.path)?;
        let second = match &identity {
            Some(identity) => Some(Held::take(&identity_lock_path(&self.root, identity))?),
            None => None,
        };
        self.path_lock = Some(first);
        self.id_lock = second;
        self.identity = identity;
        Ok(())
    }

    pub fn exit(&mut self) {
        self.id_lock = None;
        self.path_lock = None;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use windows::Win32::Security::Authorization::{
        ConvertStringSecurityDescriptorToSecurityDescriptorW, SDDL_REVISION_1,
    };
    use windows::Win32::Security::{PSECURITY_DESCRIPTOR, SECURITY_ATTRIBUTES};
    use windows::Win32::System::Threading::CreateMutexW;
    use windows::core::PCWSTR;

    /// A mutex made with the security `sddl` says.
    fn made(name: &str, sddl: &str) -> Handle {
        let (name, sddl) = (wide(name), wide(sddl));
        let mut descriptor = PSECURITY_DESCRIPTOR::default();
        // SAFETY: terminated names that outlive the calls; the descriptor is freed once the mutex is made.
        unsafe {
            ConvertStringSecurityDescriptorToSecurityDescriptorW(
                PCWSTR(sddl.as_ptr()),
                SDDL_REVISION_1,
                &mut descriptor,
                None,
            )
            .unwrap();
            let _descriptor = crate::win::Local::new(descriptor.0);
            let attributes = SECURITY_ATTRIBUTES {
                nLength: size_of::<SECURITY_ATTRIBUTES>() as u32,
                lpSecurityDescriptor: descriptor.0,
                bInheritHandle: false.into(),
            };
            Handle::new(CreateMutexW(Some(&attributes), true, PCWSTR(name.as_ptr())).unwrap())
                .unwrap()
        }
    }

    /// Never the installer's own name: the watcher of this PC looks at that one.
    #[test]
    fn an_installation_holds_only_a_lock_of_this_account_at_its_own_level() {
        let name = format!(
            "Local\\car-install-lock-{}",
            crate::random::token_hex(8).unwrap()
        );
        assert!(!installation_holds(&name), "nobody holds it");
        let own = crate::win::create_mutex(&wide(&name)).0.unwrap();
        assert!(installation_holds(&name), "an installer's, as it makes it");
        drop(Handle::new(own));
        // Made by a program of low rights, which may put anything on it: open to everyone, or to nobody.
        for low in [
            "D:(A;;GA;;;WD)S:(ML;;NW;;;LW)",
            "D:(D;;0x100000;;;WD)S:(ML;;NW;;;LW)",
        ] {
            let held = made(&name, low);
            assert!(!installation_holds(&name), "{low}");
            drop(held);
        }
        // One that refuses even its maker's question is no installer's.
        let held = made(&name, "D:(D;;GA;;;WD)(D;;GA;;;OW)");
        assert!(!installation_holds(&name));
        drop(held);
    }
}
