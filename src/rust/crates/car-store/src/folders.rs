//! A Codex home that changed its part: the folder of the default home became one of the others in Settings, or back.
//!
//! The default home's records have no folder in them - an empty `home_key`, and the ids v0.6.26 and v0.6.28 make, which
//! wait on people's PCs and which those versions must find again. So the store keeps, beside the state, which folder the
//! default home was and since when: `default-home.txt`, a line for each change, `<since> <key>`. A record those lines
//! would give to another folder, as one made after the clock went back, has a line of its own, `record:<id> <key>`. No
//! path is in it.
use std::path::PathBuf;

use car_machine::domain::states::RecordState;
use car_machine::json::Value;
use rusqlite::Connection;

use crate::Store;
use crate::errors::{Error, Result};
use crate::journal::{Event, event};
use crate::machine::{ids, vocab::WAITING};
use crate::records::Register;
use crate::validate::now as check_now;
use crate::value::{Row, execute, first, get, marks, string, text, text_of, words};

const FILE: &str = "default-home.txt";
const KEPT: usize = 50;
const OWNERS: usize = 200;

#[derive(Default)]
struct Defaults {
    changes: Vec<(f64, String)>,
    owners: Vec<(String, String)>,
}

impl Defaults {
    fn at(&self, detected: &Value) -> Option<&str> {
        let at = car_machine::pyval::Num::of(detected)?.as_f64();
        let then = self.changes.iter().rev().find(|(since, _)| *since <= at);
        then.or(self.changes.first()).map(|(_, key)| key.as_str())
    }
}

impl Store {
    fn default_homes(&self) -> Result<(PathBuf, Defaults)> {
        let path = self.state_dir.join(FILE);
        if self.links.is_name_surrogate(&path) {
            return Err(Error::store("State paths must not be symbolic links"));
        }
        let said = match car_machine::pyfile::read(&path) {
            Ok(bytes) => String::from_utf8_lossy(&bytes).into_owned(),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => String::new(),
            Err(_) => return Err(Error::store("Cannot read which home was the default")),
        };
        let mut homes = Defaults::default();
        // Unknown formats belong to a later version. Leave the entire file alone.
        let unknown = || Error::store("A later version noted the default home");
        for line in said.lines().filter(|line| !line.trim().is_empty()) {
            let (tag, key) = line
                .split_once(' ')
                .filter(|(_, key)| ids::is_digest_text(key))
                .ok_or_else(unknown)?;
            if let Some(id) = tag
                .strip_prefix("record:")
                .filter(|id| ids::is_digest_text(id))
            {
                homes.owners.push((id.to_owned(), key.to_owned()));
            } else {
                let since = tag
                    .parse::<f64>()
                    .ok()
                    .filter(|at| at.is_finite())
                    .ok_or_else(unknown)?;
                homes.changes.push((since, key.to_owned()));
            }
        }
        Ok((path, homes))
    }

    /// The record `id`, made at `detected`, is the folder's of `key`. Written only where the lines of the changes say
    /// otherwise, so that the file does not grow with the history.
    pub(crate) fn note_record_home(&self, id: &str, detected: &Value, key: &str) -> Result<()> {
        let (path, mut homes) = self.default_homes()?;
        if !ids::is_digest_text(key) || homes.at(detected).is_none_or(|known| known == key) {
            return Ok(());
        }
        homes.owners.push((id.to_owned(), key.to_owned()));
        Self::write_homes(path, homes)
    }

    /// The default home is the folder of `key` from now on. Written only where that is news; the first line stands for
    /// every record from before there was one.
    pub fn note_default_home(&self, key: &str) -> Result<()> {
        let (path, mut homes) = self.default_homes()?;
        let lines = &mut homes.changes;
        if !ids::is_digest_text(key) || lines.last().is_some_and(|(_, last)| last == key) {
            return Ok(());
        }
        let mut since = 0.0;
        if let Some((last, _)) = lines.last() {
            // After every record there is, though the clock has gone back since: they are the folder's before.
            let made = self.read(|connection| {
                let newest = "SELECT max(detected_at) FROM interruptions WHERE home_key=''";
                Ok(first(connection, newest, &[])?)
            })?;
            let made = made.and_then(|row| car_machine::pyval::Num::of(&row[0]));
            let made = made.map_or(0.0, |at| at.as_f64().next_up());
            since = last.max((self.clock)()).max(made);
        }
        lines.push((since, key.to_owned()));
        Self::write_homes(path, homes)
    }

    fn write_homes(path: PathBuf, homes: Defaults) -> Result<()> {
        let (lines, owners) = (homes.changes, homes.owners);
        let from = lines.len().saturating_sub(KEPT);
        let own = owners.len().saturating_sub(OWNERS);
        let lines = lines[from..].iter();
        let owners = owners[own..].iter();
        let said: String = lines
            .map(|(since, key)| format!("{since} {key}\n"))
            .chain(owners.map(|(id, key)| format!("record:{id} {key}\n")))
            .collect();
        let failed = |_| Error::store("Cannot keep which home is the default");
        let temp = path.with_extension(format!("{}.tmp", std::process::id()));
        car_machine::pyfile::write(&temp, said).map_err(failed)?;
        car_machine::pyfile::replace(&temp, &path).map_err(|error| {
            let _ = std::fs::remove_file(&temp);
            failed(error)
        })
    }

    /// `cancel_home(home_key, now, reason)`: how many of that home's waiting records were cancelled.
    pub fn cancel_home(&self, home_key: &str, now: f64, reason: &str) -> Result<i64> {
        check_now(now)?;
        if home_key.is_empty() {
            return Err(Error::store("The default Codex home is never removed"));
        }
        let waiting = words(WAITING);
        self.transaction(|connection| {
            let mut parameters = vec![string(home_key)];
            parameters.extend(waiting.iter().cloned());
            let found = self.records(connection, &format!(" WHERE home_key=? AND state IN ({})", marks(waiting.len())), &parameters)?;
            for row in &found {
                execute(
                    connection,
                    "UPDATE interruptions SET state='cancelled', cancel_requested=1, last_error=?, outcome_at=? WHERE interruption_id=?",
                    &[string(reason), Value::Float(now), get(row, "interruption_id").clone()],
                )?;
                event(connection, now, "state", Event {
                    record: Some(row),
                    from_state: text_of(row, "state"),
                    to_state: Some(RecordState::Cancelled.as_str()),
                    reason: string(reason),
                    ..Event::default()
                })?;
            }
            Ok(found.len() as i64)
        })
    }

    /// Whether the failure of `row`, which has no record of its id, is one the store knows already: the same turn under
    /// another identity (journaled), or the same folder's under the part it had before.
    pub(crate) fn known_otherwise(
        &self,
        connection: &Connection,
        now: f64,
        row: &Row,
        options: &Register,
    ) -> Result<bool> {
        let (thread, turn) = (get(row, "thread_id"), get(row, "turn_id"));
        let home = &options.home_key;
        let drift = first(
            connection,
            "SELECT interruption_id FROM interruptions WHERE thread_id=? AND turn_id=? AND home_key=? AND interruption_id<>? LIMIT 1",
            &[
                thread.clone(),
                turn.clone(),
                home.clone(),
                get(row, "interruption_id").clone(),
            ],
        )?;
        if let Some(drift) = drift {
            let other = self.row(connection, text(&drift[0]).unwrap_or_default())?;
            let said = Event {
                record: other.as_ref(),
                ..Event::default()
            };
            event(connection, now, "identity_drift", said)?;
            return Ok(true);
        }
        let others = self.records(
            connection,
            " WHERE thread_id=? AND turn_id=? AND home_key<>? AND (home_key='' OR ?='')",
            &[thread.clone(), turn.clone(), home.clone(), home.clone()],
        )?;
        for other in others.iter().filter(|other| decided(other)) {
            let same = if *home == string("") {
                text_of(other, "home_key") == Some(options.folder.as_str())
            } else {
                self.default_owner(other)
                    .is_some_and(|key| *home == string(&key))
            };
            if same {
                return Ok(true);
            }
        }
        Ok(false)
    }

    /// The folder that was the default home when `row` was made, or None where that cannot be read: then another folder's
    /// record is never taken for this one's, as in v0.6.28.
    pub fn default_owner(&self, row: &Row) -> Option<String> {
        let (_, homes) = self.default_homes().ok()?;
        let id = text_of(row, "interruption_id")?;
        let own = homes.owners.iter().rev().find(|(known, _)| known == id);
        own.map(|(_, key)| key.as_str())
            .or_else(|| homes.at(get(row, "detected_at")))
            .map(str::to_owned)
    }
}

/// Whether a record says more of its failure than that it waited: a person's cancel, a send, an end. One that only
/// waited, was cancelled because its home left Settings, or was closed by an engine that reads another folder decides
/// nothing: the folder's engine of now takes the failure up, as in v0.6.28.
fn decided(row: &Row) -> bool {
    let why = text_of(row, "last_error");
    match text_of(row, "state").and_then(RecordState::parse) {
        Some(state) if state.is_waiting() => false,
        Some(RecordState::Cancelled) => why != Some("home_removed"),
        Some(RecordState::Superseded) => why != Some("latest_turn_changed"),
        _ => true,
    }
}

// Optional restart hints in the existing receipts database. The state schema stays unchanged.
impl Store {
    pub fn remember_folder(&self, key: &str, path: &str) -> Result<()> {
        let mut db = crate::session::connect(&self.receipts()?)?;
        db.busy_timeout(std::time::Duration::ZERO)?;
        db.execute_batch("PRAGMA trusted_schema=OFF; CREATE TABLE IF NOT EXISTS watched_folders (key TEXT PRIMARY KEY,path TEXT NOT NULL)")?;
        let tx = db.transaction()?;
        tx.execute(
            "INSERT OR REPLACE INTO watched_folders VALUES (?,?)",
            [key, path],
        )?;
        tx.execute("DELETE FROM watched_folders WHERE rowid <= (SELECT rowid FROM watched_folders ORDER BY rowid DESC LIMIT 1 OFFSET 16)",[])?;
        tx.commit()?;
        Ok(())
    }
    pub fn watched_folders(&self) -> Result<Vec<(String, String)>> {
        let path = self.receipts()?;
        if !path.exists() {
            return Ok(vec![]);
        }
        let db = crate::session::connect(&path)?;
        db.busy_timeout(std::time::Duration::ZERO)?;
        db.execute_batch("PRAGMA trusted_schema=OFF")?;
        let mut query=db.prepare("SELECT key,path FROM watched_folders WHERE length(key)=64 AND length(path)<=260 ORDER BY rowid DESC LIMIT 16")?;
        Ok(query
            .query_map([], |r| Ok((r.get(0)?, r.get(1)?)))?
            .collect::<rusqlite::Result<_>>()?)
    }
}
