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
    fn tables(&self, kind: &'static Kind, scope: &Scope) -> Result<Connection>;
}

/// No documented turn list proves freshness until the projection lag has been measured.
pub const LAG_MS: Option<u64> = None;
