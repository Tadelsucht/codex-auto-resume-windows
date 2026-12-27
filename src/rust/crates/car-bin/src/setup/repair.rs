//! A repair may outlive the Dashboard that launched it.
use super::{CliError, Machine};
use car_platform::sync::KeptMutex;

pub(super) struct Guard(KeptMutex);

impl Drop for Guard {
    fn drop(&mut self) {
        self.0.give()
    }
}

pub(super) fn enter(machine: &Machine) -> Result<Option<Guard>, CliError> {
    if machine.env("CODEX_AUTO_RESUME_SETUP_REPAIR").as_deref() != Some("1") {
        return Ok(None);
    }
    hold(car_platform::names::INSTALL_LOCK)
        .map(Some)
        .map_err(|_| CliError(super::words(machine, "setup_incomplete")))
}

fn hold(name: &str) -> Result<Guard, car_platform::sync::Busy> {
    let gate = KeptMutex::new(name);
    // The caller releases its preflight lock as soon as CreateProcess returns.
    // A child scheduled first must still acquire the lock before doing any work.
    for _ in 0..100 {
        if gate.take().is_ok() {
            return Ok(Guard(gate));
        }
        std::thread::sleep(std::time::Duration::from_millis(10));
    }
    gate.take()?;
    Ok(Guard(gate))
}

#[cfg(test)]
#[test]
fn hunt_the_child_owns_repair_even_when_the_caller_is_gone() {
    let name = format!("car-repair-test-{}", std::process::id());
    let parent = KeptMutex::new(&name);
    parent.take().unwrap();
    parent.give();
    drop(parent);
    let child = hold(&name).unwrap();
    std::thread::scope(|scope| {
        scope.spawn(|| assert!(KeptMutex::new(&name).take().is_err()));
    });
    drop(child);
    std::thread::scope(|scope| {
        scope.spawn(|| {
            let next = KeptMutex::new(&name);
            next.take().unwrap();
            next.give();
        });
    });
}

pub(super) fn startup_enabled(machine: &Machine, home: &str) -> bool {
    machine
        .paths(Some(home))
        .map(|paths| machine.control(paths).startup_enabled())
        .unwrap_or(false)
}

/// A repair can complete without install.ps1, while a failed removal still
/// identifies this home as uninstalled to the next archive.
pub(super) fn retire_removal(home: &str) -> Result<(), CliError> {
    let root = std::path::Path::new(home);
    let note = root.join(".codex-auto-resume-removing");
    let failed = |e: std::io::Error| CliError(e.to_string());
    if note.try_exists().map_err(failed)? {
        std::fs::remove_file(note).map_err(failed)?;
        let sign_in = root.join("config/sign-in-left.txt");
        if sign_in.is_file() && !car_config::paths::is_link(&root.join("config").to_string_lossy())
        {
            std::fs::remove_file(sign_in).map_err(failed)?;
        }
    }
    Ok(())
}
