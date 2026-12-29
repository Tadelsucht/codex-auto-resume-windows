//! NU12b: Codex's own documented reads, asked only while one of its databases cannot be read (standards B4, B5, B7).
//!
//! A read keeps its one SQL. Where the database behind it is missing or of another form, that SQL runs over a small
//! database in memory that holds what the documented reads answered for the conversations it is about.
use rusqlite::Connection;

use crate::errors::Result;
use crate::paths::Kind;

/// Off until its measurements (MDS, MDR) passed on the engine in force.
pub const DOCUMENTED_READS: bool = false;

static ON: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(DOCUMENTED_READS);

/// What the watcher asks before it gives a reader a second way.
pub fn on() -> bool {
    ON.load(std::sync::atomic::Ordering::SeqCst)
}

/// For tests and the harness alone.
pub fn set_on(on: bool) {
    ON.store(on, std::sync::atomic::Ordering::SeqCst);
}

/// The turn a read counts from: the recorded one that failed, with the ordinal it had in the database.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct After {
    pub turn_id: String,
    pub ordinal: i64,
}

/// What one read is about. Nothing is asked about any other conversation.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Scope {
    pub threads: Vec<String>,
    pub after: Option<After>,
}

/// Who answers instead of a database that cannot be read.
pub trait Tables: Send + Sync {
    /// The tables of `kind` in memory, with the columns [`crate::paths::DB_KINDS`] names and rows for `scope` alone.
    /// Anything refused, late, cut short or not read to its end is an error, never fewer rows.
    /// A caller needing a stored position, comparison anchor, delivery proof, queue id or
    /// fingerprint must also check [`require`] before passing this connection to the SQL.
    fn tables(&self, kind: &'static Kind, scope: &Scope) -> Result<Connection>;
}

/// No documented turn list proves freshness until the projection lag has been measured.
pub const LAG_MS: Option<u64> = None;

mod ask;
mod reduce;
#[cfg(test)]
#[path = "../tests/nu12/refuse.rs"]
mod refuse;
mod tables;

use crate::{appserver::ReadHelper, errors::Error, system::System, transport::Backend};
use std::sync::{Arc, Condvar, Mutex};
use std::time::Duration;

const IDLE: f64 = 60.0;
type Signature = (u64, u64);

/// One watcher home and engine file. Constructing a reader is inert.
/// The caller does the schema check on this engine, replaces the reader
/// when the file changes, and calls tables from a source read outside
/// both the store write transaction and the launch guard.
pub struct Reader {
    system: Arc<dyn System>,
    home: String,
    engine: String,
    version: String,
    state: Arc<State>,
}

#[derive(Default)]
struct State {
    held: Mutex<Held>,
    changed: Condvar,
}

#[derive(Default)]
struct Held {
    engine: Option<Signature>,
    backend: Option<Backend>,
    helper: Option<ReadHelper>,
    last: f64,
    failures: u32,
    retry: f64,
    timer: Option<std::thread::JoinHandle<()>>,
}

impl Held {
    fn failed(&mut self, now: f64) {
        self.helper = None;
        self.failures = self.failures.saturating_add(1);
        if self.failures >= 3 {
            self.retry = now + (60_u32 << (self.failures - 3).min(4)).min(900) as f64;
        }
    }

    fn idle(&self, now: f64) -> bool {
        !(0.0..IDLE).contains(&(now - self.last))
    }
}

impl Reader {
    pub fn new(
        system: Arc<dyn System>,
        codex_home: &str,
        codex_exe: &str,
        product_version: &str,
    ) -> Self {
        Self {
            system,
            home: codex_home.into(),
            engine: codex_exe.into(),
            version: product_version.into(),
            state: Arc::default(),
        }
    }

    fn signature(&self) -> Result<Signature> {
        use std::os::windows::fs::MetadataExt;
        let file = std::fs::metadata(&self.engine).map_err(|_| Error::unavailable())?;
        Ok((
            file.len(),
            crate::transport::mtime_ns(file.last_write_time()),
        ))
    }

    fn read(&self, held: &mut Held, kind: &'static Kind, scope: &Scope) -> Result<Connection> {
        ask::thread(scope)?;
        let stamp = self.signature()?;
        if *held.engine.get_or_insert(stamp) != stamp {
            return Err(Error::unavailable());
        }
        if held.helper.is_none() {
            let backend = held.backend.get_or_insert_with(|| {
                Backend::new(
                    self.system.clone(),
                    &self.home,
                    &self.engine,
                    false,
                    &self.version,
                )
            });
            held.helper = Some(ReadHelper::open(backend)?);
            if self.signature()? != stamp {
                return Err(Error::unavailable());
            }
        }
        let helper = held.helper.as_mut().ok_or_else(Error::unavailable)?;
        let db = ask::read(kind, scope, |method, params| helper.call(method, params))?;
        if self.signature()? != stamp {
            return Err(Error::unavailable());
        }
        held.last = self.system.monotonic();
        if held.timer.is_none() {
            let state = self.state.clone();
            let clock = self.system.clone();
            held.timer = Some(
                car_machine::stack::try_spawn_deep("read-idle", move || {
                    let mut held = state.held.lock().unwrap_or_else(|e| e.into_inner());
                    while held.helper.is_some() {
                        let now = clock.monotonic();
                        if held.idle(now) {
                            held.helper = None;
                            break;
                        }
                        let left = Duration::from_secs_f64(IDLE - (now - held.last));
                        held = state
                            .changed
                            .wait_timeout(held, left)
                            .unwrap_or_else(|e| e.into_inner())
                            .0;
                    }
                    held.timer = None;
                })
                .map_err(|_| Error::unavailable())?,
            );
        }
        Ok(db)
    }
}

impl Tables for Reader {
    fn tables(&self, kind: &'static Kind, scope: &Scope) -> Result<Connection> {
        let mut held = self.state.held.lock().map_err(|_| Error::unavailable())?;
        let now = self.system.monotonic();
        if !on() || !now.is_finite() || now < held.retry {
            held.helper = None;
            self.state.changed.notify_one();
            return Err(Error::unavailable());
        }
        if held.idle(now) {
            held.helper = None;
        }
        let result = self.read(&mut held, kind, scope);
        if result.is_err() {
            held.failed(self.system.monotonic());
            self.state.changed.notify_one();
        } else {
            held.failures = 0;
            held.retry = 0.0;
        }
        result.map_err(|_| Error::unavailable())
    }
}

impl Drop for Reader {
    fn drop(&mut self) {
        let mut held = self.state.held.lock().unwrap_or_else(|e| e.into_inner());
        held.helper = None;
        let timer = held.timer.take();
        drop(held);
        self.state.changed.notify_one();
        if let Some(timer) = timer {
            let _ = timer.join();
        }
    }
}
#[cfg(test)]
#[path = "../tests/nu12/clock.rs"]
mod tests;

/// What a particular SQL caller needs in addition to the required columns.
pub enum Need<'a> {
    /// latest, latest_failures, passed_over and any consumer that could persist a position.
    StoredOrdinals,
    /// later_turns_after or progress_after. Without the recorded id, refuse the fallback.
    After(&'a After),
    /// Every instr query. A UUID may have been in arbitrary discarded text.
    Marker(&'a str),
    /// queue_row. A marker could have been edited away on a still-present row.
    QueueId(&'a str),
    /// queued_fingerprints hashes the complete original text.
    QueueFingerprint,
}

/// Call at the documented branch only, before running SQL whose answer needs these
/// facts. In particular queued_rows and queued_fingerprints run identical SQL.
/// A connection by itself cannot know which question its caller is asking.
pub fn require(db: &Connection, need: Need<'_>) -> Result<()> {
    let known = match need {
        Need::StoredOrdinals => db.query_row(
            "SELECT NOT EXISTS(SELECT 1 FROM thread_turns WHERE typeof(rollout_ordinal)!='integer')",
            [], |r| r.get(0)),
        Need::After(at) => db.query_row(
            "SELECT EXISTS(SELECT 1 FROM thread_turns WHERE turn_id=?1
             AND typeof(rollout_ordinal)='integer' AND rollout_ordinal=?2)",
            rusqlite::params![at.turn_id, at.ordinal], |r| r.get(0)),
        Need::Marker(proof) => Ok(car_machine::domain::ids::is_marker(&car_machine::json::Value::from(proof))),
        Need::QueueId(id) => db.query_row(
            "SELECT EXISTS(SELECT 1 FROM queued_items WHERE id=?1)
             OR NOT EXISTS(SELECT 1 FROM queued_items WHERE id IS NULL)",
            [id], |r| r.get(0)),
        Need::QueueFingerprint => Ok(false),
    };
    match known {
        Ok(true) => Ok(()),
        _ => Err(Error::unavailable()),
    }
}
