//! A Codex engine that someone else could put another program in the place of, held as it is from the look at its
//! signature to its start.
//!
//! An engine trusted by its signature may lie anywhere, and a folder made under a drive's root lets every account of the
//! PC change it. What was read there once says nothing of what is there now, so where the access lists let another
//! account, or a program of lower rights, write the file or its folder, [`held`] opens the file so that nobody can write,
//! rename or delete it, has its signature read again, and is kept until the process exists. Everywhere else it asks the
//! two lists and nothing more. An engine it cannot tell this of - a list that cannot be read, a name with no folder - is
//! started as it always was.

use std::fs::File;
use std::os::windows::fs::OpenOptionsExt;
use std::path::Path;

use windows::Win32::Foundation::{ERROR_ACCESS_DENIED, GENERIC_ALL, GENERIC_WRITE};

use crate::acl::{self, Ace, Kind, Security};
use crate::kernel::{SECURITY_MANDATORY_MEDIUM_RID, user_sid};
use crate::spawn::SpawnError;

/// Windows' own installer of system files, who owns what the Store installs.
const TRUSTED_INSTALLER: &str = "S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464";
/// Windows, the administrators, its installer, and the names an access list has for a file's maker and owner.
const NO_OTHERS: [&str; 5] = [
    "S-1-5-18",
    "S-1-5-32-544",
    TRUSTED_INSTALLER,
    "S-1-3-0",
    "S-1-3-4",
];
/// This sign-in's own identifier, whatever its number.
const SIGN_IN: &str = "S-1-5-5-";
const EVERYONE: &str = "S-1-1-0";

/// Deleting or renaming it, changing its access list or its owner.
const REPLACE: u32 = 0x0001_0000 | 0x0004_0000 | 0x0008_0000;
/// Writing into a file, or at its end.
const FILE: u32 = REPLACE | 0x2 | 0x4;
/// Putting a file into a folder, or deleting one of its files.
const FOLDER: u32 = REPLACE | 0x2 | 0x40;

/// An engine nobody can change while this is kept; nothing where nobody else could.
#[derive(Debug)]
pub struct Held(#[allow(dead_code)] Option<File>);

/// `program` ready to be started: held, and still trusted (`still`), where another could have changed it. Refused as a
/// program Windows does not let us start where it is trusted no more; Windows' own error where somebody has it open for
/// writing now. `test`: a crate's own tests, which touch no engine of this PC (`realengine`).
pub fn held(program: &str, test: bool, still: &dyn Fn(&str) -> bool) -> Result<Held, SpawnError> {
    let path = Path::new(program);
    let real = crate::realengine::refused(test || cfg!(test), program);
    if real || !path.is_absolute() || !others_can_change(path) {
        return Ok(Held(None));
    }
    const FILE_SHARE_READ: u32 = 1;
    let file = File::options()
        .read(true)
        .share_mode(FILE_SHARE_READ)
        .open(path)
        .map_err(SpawnError::Os)?;
    if still(program) {
        return Ok(Held(Some(file)));
    }
    let refused = std::io::Error::from_raw_os_error(ERROR_ACCESS_DENIED.0 as i32);
    Err(SpawnError::Os(refused))
}

/// Whether another account or a program of lower rights can write the file at `path` or its folder; false where neither
/// list can be read.
fn others_can_change(path: &Path) -> bool {
    let Some(own) = user_sid() else {
        return false;
    };
    let can = |place: &Path, rights| {
        acl::security(place).is_some_and(|security| others_have(&security, &own, rights))
    };
    can(path, FILE) || path.parent().is_some_and(|folder| can(folder, FOLDER))
}

/// Whether what `security` says gives anyone but `own`, Windows and the administrators one of `rights`. A refusal counts
/// for whom it names, and for all where it names everyone; one it cannot be told of is not counted. Pure.
fn others_have(security: &Security, own: &str, rights: u32) -> bool {
    let other = |sid: &str| sid != own && !NO_OTHERS.contains(&sid) && !sid.starts_with(SIGN_IN);
    // An owner may always change the access list.
    if other(&security.owner) || security.level < SECURITY_MANDATORY_MEDIUM_RID {
        return true;
    }
    let whole = |mask: u32| match mask {
        mask if mask & GENERIC_ALL.0 != 0 => u32::MAX,
        mask if mask & GENERIC_WRITE.0 != 0 => mask | 0x2 | 0x4,
        mask => mask,
    };
    let mut refused: Vec<(&str, u32)> = Vec::new();
    for Ace {
        kind, sid, mask, ..
    } in security.entries.iter().filter(|each| !each.inherit_only)
    {
        if *kind == Kind::Refuses {
            refused.push((sid, whole(*mask)));
            continue;
        }
        let without = refused
            .iter()
            .filter(|(each, _)| each == sid || *each == EVERYONE)
            .fold(0, |found, (_, mask)| found | mask);
        if other(sid) && whole(*mask) & !without & rights != 0 {
            return true;
        }
    }
    false
}

#[cfg(test)]
mod tests;
