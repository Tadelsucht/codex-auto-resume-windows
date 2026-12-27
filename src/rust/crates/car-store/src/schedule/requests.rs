//! Usage requests have a wall time for freshness and a separate identity for acknowledgement.
//! Keep the latter with the answer in one SQLite commit, without changing the state schema.
use std::path::Path;
use std::sync::atomic::{AtomicU64, Ordering};

use car_machine::{hash, pyfile};
use rusqlite::Connection;

use super::{USAGE_BY_RESCAN, USAGE_BY_RETRY, read_ascii};
use crate::{Error, Result, Store};

pub(super) fn unique() -> String {
    static NEXT: AtomicU64 = AtomicU64::new(0);
    format!(
        "{}-{}-{}",
        std::process::id(),
        crate::session::wall_clock().to_bits(),
        NEXT.fetch_add(1, Ordering::Relaxed)
    )
}

// Writers and consumers exclude one another only for publication or comparison and removal.
// Windows releases the lock on process exit, including an interrupted write.
pub(super) fn lock(path: &Path) -> std::io::Result<std::fs::File> {
    let lock = path.with_extension("lock");
    if lock.is_symlink() {
        return Err(std::io::ErrorKind::PermissionDenied.into());
    }
    crate::session::publication_lock(&lock)
}

pub(crate) struct Request {
    pub(super) key: String,
    pub(super) source: &'static str,
    pub(super) at: f64,
    pub(super) fingerprint: String,
}

impl Request {
    pub(super) fn read(path: &Path, key: &str) -> Option<Self> {
        let bytes = read_ascii(path)?;
        let source = if car_machine::pytext::split(&bytes).nth(1) == Some(USAGE_BY_RESCAN) {
            USAGE_BY_RESCAN
        } else {
            USAGE_BY_RETRY
        };
        let at = car_machine::pytext::split(&bytes)
            .next()
            .and_then(|word| car_machine::pytext::float_from_text(word).ok())
            .unwrap_or(0.0);
        Some(Self {
            at,
            key: key.into(),
            source,
            fingerprint: hash::hex(&hash::sha256(bytes.as_bytes())),
        })
    }

    pub(super) fn take(&self, store: &Store) {
        if let Some(path) = store.usage_request(&self.key)
            && let Ok(_lock) = lock(&path)
            && let Some(current) = Self::read(&path, &self.key)
            && current.fingerprint == self.fingerprint
        {
            let _ = pyfile::unlink(path);
        }
    }
}

impl Store {
    pub(super) fn standing(&self, key: &str) -> Option<Request> {
        Request::read(&self.usage_request(key)?, key)
    }

    pub(super) fn observed(&self, key: &str) -> Option<Request> {
        self.usage_request_seen
            .borrow_mut()
            .take()
            .filter(|request| request.key == key)
            .or_else(|| self.standing(key))
    }

    pub(crate) fn receipts(&self) -> Result<std::path::PathBuf> {
        let path = self.state_dir.join("usage-answers.sqlite");
        if self.links.is_name_surrogate(&path) {
            return Err(Error::store("State paths must not be symbolic links"));
        }
        Ok(path)
    }

    pub(super) fn answered(&self, request: &Request) -> Result<bool> {
        let path = self.receipts()?;
        if !path.exists() {
            return Ok(false);
        }
        let db = crate::session::connect(&path)?;
        db.busy_timeout(std::time::Duration::ZERO)?;
        db.execute_batch("PRAGMA trusted_schema=OFF")?;
        // A file without the table was made by an answer that could not be written: no request has one yet.
        let made =
            "SELECT EXISTS(SELECT 1 FROM sqlite_master WHERE type='table' AND name='answers')";
        if !db.query_row(made, [], |row| row.get(0))? {
            return Ok(false);
        }
        Ok(db.query_row(
            "SELECT EXISTS(SELECT 1 FROM answers WHERE id=? AND token=?)",
            [&request.key, &request.fingerprint],
            |row| row.get(0),
        )?)
    }

    /// The receipts' file with its table, before the state's transaction asks for it. A receipt only says that one
    /// request was answered, so a file that is no database any more is made again: Retry now goes on working.
    fn receipts_made(path: &Path) -> Result<()> {
        let make = || {
            let db = crate::session::connect(path)?;
            db.busy_timeout(std::time::Duration::ZERO)?;
            db.execute_batch(
                "CREATE TABLE IF NOT EXISTS answers (id TEXT PRIMARY KEY, token TEXT NOT NULL)",
            )
        };
        let damaged = [
            rusqlite::ErrorCode::NotADatabase,
            rusqlite::ErrorCode::DatabaseCorrupt,
        ];
        match make() {
            Err(rusqlite::Error::SqliteFailure(why, _)) if damaged.contains(&why.code) => {
                std::fs::remove_file(path)
                    .map_err(|_| Error::store("Cannot replace the damaged receipts"))?;
                Ok(make()?)
            }
            made => Ok(made?),
        }
    }

    /// One receipt per recovery. The state and receipts use SQLite's rollback
    /// journal, so an interruption leaves both writes or neither.
    pub(super) fn answer<T: Default>(
        &self,
        request: Option<&Request>,
        write: impl Fn(&Connection) -> Result<T>,
    ) -> Result<T> {
        let Some(request) = request else {
            return self.transaction(write);
        };
        let answer = self.with_receipts(|db| {
            let known = "SELECT EXISTS(SELECT 1 FROM receipts.answers WHERE id=? AND token=?)";
            let request = [&request.key, &request.fingerprint];
            if db.query_row(known, request, |row| row.get(0))? {
                return Ok(T::default());
            }
            db.execute("INSERT OR REPLACE INTO receipts.answers VALUES (?,?)", request)?;
            // A receipt is asked for only while its request's file stands: the newest are enough.
            db.execute(
                "DELETE FROM receipts.answers WHERE rowid <= (SELECT max(rowid) FROM receipts.answers) - 1000",
                [],
            )?;
            write(db)
        });
        // If the pair could not be committed, SQLite rolled both writes back.
        // Finish in the main database alone, then remove only this exact request.
        let answer = answer.or_else(|_| self.transaction(write))?;
        request.take(self);
        Ok(answer)
    }

    fn with_receipts<T>(&self, write: impl FnOnce(&Connection) -> Result<T>) -> Result<T> {
        self.open_connection()?;
        let path = self.receipts()?;
        Self::receipts_made(&path)?;
        let path = pyfile::extended(&path);
        let name = path
            .to_str()
            .ok_or_else(|| Error::store("Invalid state path"))?;
        // Use a separate connection so no failed detach can block later writes.
        let db = Connection::open_with_flags(
            pyfile::extended(&self.path),
            rusqlite::OpenFlags::SQLITE_OPEN_READ_WRITE,
        )?;
        db.busy_timeout(std::time::Duration::ZERO)?;
        db.execute_batch(
            "PRAGMA trusted_schema=OFF; PRAGMA foreign_keys=ON; PRAGMA synchronous=FULL",
        )?;
        db.execute("ATTACH DATABASE ? AS receipts", [name])?;
        crate::session::begin(&db, crate::tx::Begin::Immediate, write)
    }
}
