//! A timed pass can ask several SQL questions of one complete reduced list.
//! A refusal stands for this conversation until the next pass. Never reuse
//! a partial list, or use a pre-claim answer to authorize a launch.
use super::*;
use std::collections::VecDeque;

pub(super) type Snapshot = Arc<Mutex<Connection>>;

#[derive(Default)]
pub(super) struct Look {
    answers: VecDeque<(usize, String, Snapshot)>,
    refused: BTreeSet<String>,
}

impl Look {
    pub(super) fn repaired(&mut self, slot: usize) {
        self.answers.retain(|(kind, _, _)| *kind != slot);
    }

    pub(super) fn read(
        &mut self,
        slot: usize,
        id: &str,
        load: impl FnOnce() -> Result<Connection>,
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
        let db = load().inspect_err(|_| {
            self.refused.insert(id.to_owned());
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
