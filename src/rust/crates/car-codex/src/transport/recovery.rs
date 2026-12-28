//! A recovery keeps the main's identity through the launch guard. A server named by
//! the databases is diagnostic and may be different on the very next look.
use super::*;

// Only cache evidence of the convention, never the answer about a conversation.
// The server on recovery_identity is deliberately null. Use the fresh pairing.
pub(super) struct LockCheck {
    folder: String,
    app: Value,
    started: u64,
    at: f64,
    current: bool,
}

fn created(row: &Value) -> Option<u64> {
    let Value::Int(time) = index(row, "created").ok()? else {
        return None;
    };
    u64::try_from(time.as_i64()?).ok().filter(|at| *at > 0)
}

impl Backend {
    fn current_locks(&mut self, folder: &str, app: &Value) -> bool {
        let Ok(server) = index(app, "server") else {
            return false;
        };
        let started = if matches!(server, Value::Null) {
            // Several possible servers. Evidence must postdate every candidate.
            self.rows()
                .unwrap_or_default()
                .iter()
                .filter(|row| pairing::engine_row(self.system.as_ref(), row))
                .try_fold(0, |latest, row| Some(latest.max(created(row)?)))
                .filter(|at| *at > 0)
        } else {
            created(server)
        };
        let Some(started) = started else { return false };
        let now = self.system.monotonic();
        if let Some(check) = &self.lock_check
            && check.folder == folder
            && check.app == *app
            && check.started == started
            && (0.0..pairing::INVENTORY_SECONDS).contains(&(now - check.at))
        {
            return check.current;
        }
        let current = self.check_folder(folder, server, started).unwrap_or(false);
        self.lock_check = Some(LockCheck {
            folder: folder.into(),
            app: app.clone(),
            started,
            at: now,
            current,
        });
        current
    }

    fn check_folder(&self, folder: &str, server: &Value, started: u64) -> Option<bool> {
        // Windows reports file and process creation in the same FILETIME units.
        let dir = std::fs::symlink_metadata(folder).ok()?;
        if !dir.is_dir() || dir.file_attributes() & 0x400 != 0 {
            return None;
        }
        if dir.creation_time() >= started {
            return Some(true);
        }
        let mut paths = Vec::new();
        for entry in std::fs::read_dir(folder).ok()?.take(256) {
            let entry = entry.ok()?;
            let name = entry.file_name();
            if !name
                .to_str()?
                .strip_suffix(".lock")
                .is_some_and(|id| canonical_uuid(id).is_ok())
            {
                continue;
            }
            let info = entry.metadata().ok()?;
            if !info.is_file() || info.file_attributes() & 0x400 != 0 {
                continue;
            }
            if info.creation_time().max(info.last_write_time()) >= started {
                return Some(true);
            }
            paths.push(entry.path().to_str()?.to_owned());
        }
        let pid = index(server, "pid").ok()?;
        if paths.is_empty() {
            return None;
        }
        let users = self.system.resource_users(&paths).ok()?;
        Some(
            users
                .iter()
                .any(|row| index(row, "pid").ok() == Some(pid) && created(row) == Some(started)),
        )
    }

    fn lock_path(&self, thread_id: &str) -> String {
        winpath::path_str(&winpath::join(
            &winpath::join(&self.codex_home, "thread-writer-locks"),
            &format!("{thread_id}.lock"),
        ))
    }

    pub(super) fn users(&self, thread_id: &str) -> Result<Vec<Value>> {
        self.system.resource_users(&[self.lock_path(thread_id)])
    }

    /// `loaded(thread_id, app_identity)`: "loaded", "notLoaded", "elsewhere" or "unknown".
    pub fn loaded(&mut self, thread_id: &str, app_identity: &Value) -> Result<&'static str> {
        self.session_holder = None;
        match self.loaded_inner(thread_id, app_identity) {
            Ok(word) => Ok(word),
            Err(
                Error::Adapter(_)
                | Error::Os
                | Error::Python("ValueError" | "KeyError" | "TypeError"),
            ) => Ok("unknown"),
            Err(other) => Err(other),
        }
    }

    fn loaded_inner(&mut self, thread_id: &str, app_identity: &Value) -> Result<&'static str> {
        canonical_uuid(thread_id)?;
        self.compatible()?;
        if !pyval::truthy(app_identity)
            || (self.named_engine && self.app_look_why == Some("named_engine"))
        {
            return Ok("unknown");
        }
        let folder = winpath::join(&self.codex_home, "thread-writer-locks");
        if !std::path::Path::new(&folder).is_dir() {
            return Ok("unknown");
        }
        let system = self.system.as_ref();
        let rows = pairing::inventory(system)?;
        let (writer, users) =
            pairing::conversation_writer(system, &rows, app_identity, &self.lock_path(thread_id))?;
        if let Some(path) = writer {
            if path.to_lowercase() == self.codex_exe.to_lowercase() {
                return Ok("loaded");
            }
            // A refreshed inventory can disprove a descendant immediately.
            // Only a writer absent from the tree needs a short-lived hint.
            let descendants = pairing::server_engines(system, &rows)?;
            self.writer_hint = (!descendants
                .iter()
                .any(|p| p.to_lowercase() == path.to_lowercase()))
            .then(|| (path.clone(), system.monotonic()));
            self.served_elsewhere = vec![path];
            return Ok("unknown");
        }
        let Some(app) = self
            .app_identity()?
            .filter(|app| pairing::same_process(app, app_identity))
        else {
            return Ok("unknown");
        };
        if users.is_empty() {
            return Ok(if self.current_locks(&folder, &app) {
                "notLoaded"
            } else {
                "unknown"
            });
        }
        if users.len() == 1
            && self.server_holds == Some(true)
            && pairing::session_kind(
                self.system.as_ref(),
                self.rows.as_deref(),
                &users[0],
                &self.codex_exe,
            )?
        {
            self.session_holder = Some((
                index(&users[0], "pid")?.clone(),
                index(&users[0], "created")?.clone(),
            ));
            return Ok("elsewhere");
        }
        Ok("unknown")
    }

    // Keep a writer's build across other looks until engine_moved takes it.
    pub(super) fn retain_writer(&mut self, mut previous: Vec<String>) {
        if let Some((path, at)) = &self.writer_hint
            && previous.contains(path)
            && (0.0..=pairing::INVENTORY_SECONDS).contains(&(self.system.monotonic() - at))
        {
            self.served_elsewhere = vec![path.clone()];
        } else if self.app_look == Some("matched")
            && let Some(rows) = self.rows()
            && let Ok(paths) = pairing::server_engines(self.system.as_ref(), rows)
        {
            previous.retain(|path| paths.contains(path));
            self.served_elsewhere = previous;
        }
    }

    pub fn recovery_identity(&mut self, thread: Option<&str>) -> Result<Value> {
        if let Some(Value::Object(mut app)) = self.app_identity()? {
            app.insert("server".into(), Value::Null);
            return Ok(Value::Object(app));
        }
        // A second home without a database holder must prove this very conversation.
        // Never carry the proof over to another thread or a home-wide query.
        let (Some(id), Some("unmatched"), Some(rows)) =
            (thread, self.app_look, self.rows.as_deref())
        else {
            return Ok(Value::Null);
        };
        let Ok(mut app) = pairing::live_main(self.system.as_ref(), rows) else {
            return Ok(Value::Null);
        };
        if self.loaded(id, &app)? != "loaded" {
            return Ok(Value::Null);
        }
        self.app_look = Some("matched");
        self.app_look_why = None;
        self.served_elsewhere.clear();
        self.server_holds = Some(false);
        if let Value::Object(map) = &mut app {
            map.insert("server".into(), Value::Null);
        }
        Ok(app)
    }
}
