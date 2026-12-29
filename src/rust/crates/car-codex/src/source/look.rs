//! A timed pass can ask several SQL questions of one complete reduced list.
//! A refusal stands for this conversation until the next pass. Never reuse
//! a partial list, or use a pre-claim answer to authorize a launch.
use super::*;
use std::collections::VecDeque;

// The rollout stamp belongs to this exact history walk. A projection
// rechecks it without replacing the answers used for the safety checks.
pub(super) struct Observed {
    pub(super) db: Connection,
    pub(super) walk: Option<projections::witness::Walk>,
}

pub(super) type Snapshot = Arc<Mutex<Observed>>;

#[derive(Default)]
pub(super) struct Look {
    answers: VecDeque<(usize, String, Snapshot)>,
    refused: BTreeSet<String>,
    // This alone survives a look. Never retain the failed answer or its text.
    retries: indexmap::IndexMap<String, Retry>,
}

struct Retry {
    at: f64,
    seconds: f64,
    pages: bool,
}

impl Retry {
    fn reason(&self) -> Error {
        if self.pages {
            Error::source("history_page_budget")
        } else {
            Error::unavailable()
        }
    }
}

impl Look {
    pub(super) fn begin(&mut self) {
        self.answers.clear();
        self.refused.clear();
    }

    pub(super) fn repaired(&mut self, slot: usize) {
        if DB_KINDS[slot].name == "history" {
            self.retries.clear();
        }
        self.answers.retain(|(kind, _, _)| *kind != slot);
    }

    pub(super) fn read(
        &mut self,
        slot: usize,
        id: &str,
        now: f64,
        load: impl FnOnce() -> Result<Observed>,
    ) -> Result<Snapshot> {
        if self.refused.len() >= 1024 || self.refused.contains(id) {
            return Err(Error::unavailable());
        }
        if let Some((_, _, db)) = self
            .answers
            .iter()
            .find(|(kind, thread, _)| *kind == slot && thread == id)
        {
            return Ok(db.clone());
        }
        let history = DB_KINDS[slot].name == "history";
        if history
            && let Some(wait) = self.retries.get(id)
            && (0.0..wait.seconds).contains(&(now - wait.at))
        {
            return Err(wait.reason());
        }
        let result = load();
        let previous = history.then(|| self.retries.shift_remove(id)).flatten();
        let db = result.map_err(|error| {
            self.refused.insert(id.to_owned());
            if !history {
                return error;
            }
            // A complete walk can exceed the page or time allowance indefinitely.
            // Allow one ordinary retry on a transient failure, then back off.
            let pages = matches!(error, Error::Adapter("page_budget"));
            let seconds = previous
                .filter(|r| now >= r.at)
                .map_or(if pages { 120.0 } else { 60.0 }, |r| {
                    (2.0 * r.seconds).min(900.0)
                });
            let wait = Retry {
                at: now,
                seconds,
                pages,
            };
            let reason = wait.reason();
            if self.retries.len() >= 1024 {
                self.retries.shift_remove_index(0);
            }
            self.retries.insert(id.to_owned(), wait);
            reason
        })?;
        let snapshot = Arc::new(Mutex::new(db));
        if self.answers.len() >= 16 {
            self.answers.pop_front();
        }
        self.answers
            .push_back((slot, id.to_owned(), snapshot.clone()));
        Ok(snapshot)
    }
}

impl LocalSource {
    pub fn discard_snapshot(&self, thread: &str) {
        if let Some(memory) = &self.fallback {
            memory
                .look
                .lock()
                .unwrap_or_else(|p| p.into_inner())
                .answers
                .retain(|(_, id, _)| id != thread);
        }
    }
}
