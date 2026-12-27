//! The last paths we could watch. Save before the first tick that could
//! submit: the watcher may stop before it even sees a settings removal.
//! Only an outstanding store record can reopen a missing home, watch-only.
//! Neither a stale note nor its absence can authorize or prevent a send.
use super::{
    Homes, HomesApp, OBSERVING, RETRY_SECONDS, Res, Store, Str, Value, WATCHED, configured, find,
    put,
};
use std::collections::{BTreeMap, BTreeSet};
use std::io::{Read, Write};
use std::path::Path;
use std::rc::Rc;

const FILE: &str = "watch-homes.txt";
const TEMP: &str = "watch-homes.tmp";
// Three settings slots, plus room for repeated removals while queues settle.
const MAX: usize = 64;
const BYTES: u64 = 96 * 1024;

#[derive(Default)]
pub(super) struct Saved {
    entries: BTreeMap<String, String>,
    removing: BTreeSet<String>,
    loaded: bool,
    dirty: bool,
}

impl Saved {
    pub(super) fn load(
        &mut self,
        dir: &Path,
        removed: &mut BTreeSet<String>,
        os: &dyn car_policy::settings::os::Os,
    ) {
        if self.loaded {
            return;
        }
        self.loaded = true;
        let path = dir.join(FILE);
        if car_config::paths::is_link(&path.to_string_lossy()) {
            return;
        }
        let Ok(file) = std::fs::File::open(path) else {
            return;
        };
        let mut body = String::new();
        if file.take(BYTES + 1).read_to_string(&mut body).is_err() || body.len() as u64 > BYTES {
            return;
        }
        for line in body.lines().take(MAX) {
            let (line, retiring) = match line.strip_prefix("-") {
                Some(rest) => (rest, true),
                None => (line, false),
            };
            if let Some((key, path)) = line.split_once(' ')
                && car_store::machine::ids::is_digest_text(key)
                && valid(path)
                && configured::key(os, &Str::from(path)).as_deref() == Ok(key)
            {
                self.entries.insert(key.into(), path.into());
                if retiring {
                    self.removing.insert(key.into());
                    removed.insert(key.into());
                }
            }
        }
    }

    // Removal may have happened while the watcher was down. The usual
    // waiting-only sweep cannot see a home with just a queue item left.
    pub(super) fn keys(&self) -> impl Iterator<Item = &String> {
        self.entries.keys()
    }

    pub(super) fn keep(&mut self, key: &str, path: &str) {
        if self.entries.get(key).is_some_and(|known| known == path)
            || self.entries.len() >= MAX
            || !valid(path)
            || !car_store::machine::ids::is_digest_text(key)
        {
            return;
        }
        self.entries.insert(key.into(), path.into());
        self.dirty = true;
    }

    pub(super) fn removing(&self, key: &str) -> bool {
        self.removing.contains(key)
    }

    // Only a removal confirmed under the settings lock is replayed when
    // the list contains the home again. A lost list never sets this bit.
    pub(super) fn removal(&mut self, dir: &Path, key: &str) {
        if self.entries.contains_key(key) && self.removing.insert(key.into()) {
            self.dirty = true;
            self.save(dir);
        }
    }

    pub(super) fn settled(&mut self, key: &str) {
        self.dirty |= self.removing.remove(key);
    }

    fn save(&mut self, dir: &Path) {
        if !self.dirty {
            return;
        }
        let path = dir.join(FILE);
        let temp = dir.join(TEMP);
        if car_config::paths::is_link(&path.to_string_lossy())
            || car_config::paths::is_link(&temp.to_string_lossy())
        {
            return;
        }
        let _ = std::fs::remove_file(&temp);
        let Ok(mut file) = std::fs::File::create_new(&temp) else {
            return;
        };
        let written = self.entries.iter().all(|(key, path)| {
            let mark = if self.removing(key) { "-" } else { "" };
            writeln!(file, "{mark}{key} {path}").is_ok()
        }) && file.sync_all().is_ok();
        drop(file);
        if written && car_machine::pyfile::replace(&temp, &path).is_ok() {
            self.dirty = false;
        } else {
            let _ = std::fs::remove_file(temp);
        }
    }
}

fn valid(path: &str) -> bool {
    let bytes = path.as_bytes();
    bytes.len() >= 3
        && bytes[0].is_ascii_alphabetic()
        && bytes[1] == b':'
        && matches!(bytes[2], b'/' | b'\\')
        && path.chars().count() <= configured::PATH_MAX
        && !path.chars().any(char::is_control)
}

pub(super) fn in_flight(store: &Store, key: &str) -> Res<bool> {
    let watched: Vec<String> = WATCHED
        .iter()
        .chain(OBSERVING)
        .map(|each| (*each).to_owned())
        .collect();
    for row in store.records_in(&watched, Some(key))? {
        let state = row.get("state").unwrap_or(&Value::Null);
        let queue = row.get("queue_id").unwrap_or(&Value::Null);
        if OBSERVING.iter().any(|s| car_machine::pyval::is(state, s))
            || car_store::machine::may_be_queued(state, queue)?
        {
            return Ok(true);
        }
    }
    Ok(false)
}

impl Homes {
    pub(super) fn retired(
        &mut self,
        app: &mut dyn HomesApp,
        store: &Rc<Store>,
        wanted: &[(String, (String, Value))],
        now: f64,
        exe: Option<&str>,
    ) -> Res<()> {
        // Only on startup, a removal or a failed reopen. A running home
        // already checks settlement in sync, and drops its entry on close.
        let missing: Vec<_> = self
            .saved
            .entries
            .iter()
            .filter(|(key, _)| {
                find(wanted, key).is_none() && !self.runs.iter().any(|run| &run.key == *key)
            })
            .map(|(key, path)| (key.clone(), path.clone()))
            .collect();
        for (key, path) in missing {
            if find(&self.tried, &key).is_some_and(|at| now - at < RETRY_SECONDS) {
                continue;
            }
            if !in_flight(store, &key)? {
                self.saved.settled(&key);
                self.saved.entries.remove(&key);
                self.saved.dirty = true;
                continue;
            }
            put(&mut self.tried, &key, now);
            let os = app.path_os();
            let text = Str::from(path.as_str());
            if configured::problem(&*os, &text).is_some()
                || configured::key(&*os, &text).as_deref() != Ok(key.as_str())
            {
                continue;
            }
            match self.start(app, store, &key, &path, &Value::Null, exe) {
                Ok("watched") => {
                    let run = self.runs.last_mut().expect("just started");
                    run.retiring = true;
                    run.engine.set_retiring(true);
                }
                Err(error) => app.record_failure("other Codex homes", &error),
                _ => {}
            }
        }
        for run in &self.runs {
            self.saved.keep(&run.key, &run.path);
        }
        self.saved.save(&store.state_dir);
        self.tried
            .retain(|(key, _)| find(wanted, key).is_some() || self.saved.entries.contains_key(key));
        Ok(())
    }
}
