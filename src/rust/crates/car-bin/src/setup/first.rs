//! A first archive installation can be a reinstall over kept recovery settings.
use super::CliError;
use std::{fs, path::Path};

const RECORD: &str = ".codex-auto-resume-installing";

pub(super) struct First {
    pub fresh: bool,
}

pub(super) fn read(home: &str) -> Result<Option<First>, CliError> {
    let root = Path::new(home);
    if !root
        .join("app")
        .join(RECORD)
        .try_exists()
        .map_err(|e| CliError(e.to_string()))?
    {
        return Ok(None);
    }
    // A tag left after the root record was retired carries no choices of its own.
    let record = match fs::read_to_string(root.join(RECORD)) {
        Ok(text) => text,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => return Ok(None),
        Err(e) => return Err(CliError(e.to_string())),
    };
    let mut fields = record.split(' ');
    if !matches!(fields.next(), Some("first" | "first-advanced")) {
        return Ok(None);
    }
    // Records from earlier builds don't say. An existing database wins in that case.
    let fresh = fields.next().is_some_and(|s| s.ends_with("-new"))
        || !root
            .join("config/state.sqlite")
            .try_exists()
            .map_err(|e| CliError(e.to_string()))?;
    Ok(Some(First { fresh }))
}

/// Publish the new edition before the watcher can run. The archive still owns the
/// install lock and will retire this record after checking the replacement.
pub(super) fn commit(
    home: &str,
    edition: &str,
    version: &str,
    startup: bool,
    running: bool,
) -> Result<(), CliError> {
    use std::io::Write;
    let root = Path::new(home);
    let temp = root.join(format!("{RECORD}.writing"));
    // A cut before rename may have left this one staging file behind. Never open it for writing.
    if fs::symlink_metadata(&temp).is_ok_and(|m| m.is_file())
        && !car_config::paths::is_link(&temp.to_string_lossy())
    {
        fs::remove_file(&temp).map_err(|e| CliError(e.to_string()))?;
    }
    let mut file = fs::File::create_new(&temp).map_err(|e| CliError(e.to_string()))?;
    let save = || -> std::io::Result<()> {
        let sign_in = if startup { "on" } else { "off" };
        let watcher = if running { "running" } else { "stopped" };
        write!(file, "{edition} {watcher} {sign_in} {version}")?;
        file.sync_all()?;
        drop(file);
        fs::rename(&temp, root.join(RECORD))
    };
    save()
        .inspect_err(|_| {
            let _ = fs::remove_file(&temp);
        })
        .map_err(|error| CliError(error.to_string()))
}
