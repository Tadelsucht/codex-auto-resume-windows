use super::*;
use std::{cell::Cell, rc::Rc};

const GRACE: f64 = 300.;

#[derive(Clone, Copy, PartialEq)]
enum Refusal {
    Read,
    Write,
    Spent,
}

#[derive(Clone, Copy)]
struct Failure {
    since: f64,
    last: f64,
    at: Refusal,
    told: bool,
}

/// One clock and one notice for the file across all watched homes.
/// A successful early read cannot prove a later lock or write works.
#[derive(Default, Clone)]
pub struct WordWait(Rc<Cell<Option<Failure>>>);

impl Engine {
    fn blocked(&self, at: Refusal) -> bool {
        let now = (self.monotonic)();
        let mut run = self.word_wait.0.get().unwrap_or(Failure {
            since: now,
            last: now,
            at,
            told: false,
        });
        run.last = now;
        run.at = at;
        self.word_wait.0.set(Some(run));
        now - run.since >= GRACE
    }

    fn kept_plain(&self) -> bool {
        let Some(mut run) = self.word_wait.0.get() else {
            return false;
        };
        if (self.monotonic)() - run.since < GRACE {
            return false;
        }
        if !run.told {
            run.told = true;
            self.word_wait.0.set(Some(run));
            // The launch guard borrows the engine. Log outside the guard.
            self.kept_notice.set(true);
        }
        true
    }

    pub(crate) fn word_delay(&self) -> f64 {
        let poll = self.options.state_poll_seconds;
        if let Some(run) = self.word_wait.0.get() {
            let left = GRACE - ((self.monotonic)() - run.since);
            if left > 0. {
                return poll.min(left);
            }
        }
        poll
    }

    fn plain_before_launch(&self) -> bool {
        self.word_wait
            .0
            .get()
            .is_some_and(|run| run.at == Refusal::Spent && (self.monotonic)() - run.since >= GRACE)
    }

    pub(crate) fn words_ready(&self, key: &str) -> bool {
        let (Some(seen), Some(file)) = (self.once_seen.get(key), self.once_words.as_ref()) else {
            return true;
        };
        let spent = self.once_sent.contains_key(key);
        // When the draft could not be taken off, compare it in place.
        // A definite edit wins even after the deadline.
        if !spent && seen != &Value::Null {
            return match file.unchanged(key, seen) {
                Ok(Value::Bool(false)) => false,
                Ok(Value::Bool(true)) => {
                    let kept = self.kept_plain();
                    if self.plain_before_launch() {
                        self.word_wait.0.take();
                    }
                    kept
                }
                _ => self.blocked(Refusal::Read) && self.kept_plain(),
            };
        }
        match file.ready(key, spent) {
            Ok(ready) => {
                if spent
                    || !self
                        .word_wait
                        .0
                        .get()
                        .is_some_and(|run| run.at == Refusal::Write)
                {
                    self.word_wait.0.take();
                }
                ready
            }
            Err(_) if spent => {
                self.blocked(Refusal::Spent);
                false
            }
            Err(_) => self.blocked(Refusal::Read) && self.kept_plain(),
        }
    }

    /// `_once_words(row, message, limits)`: (the continuation with this interruption's words for this time after it,
    /// the words), or (`message`, None).
    pub(crate) fn draft(
        &mut self,
        rec: &crate::Rec,
        message: String,
        limits: &LimitsMap,
        resend: bool,
    ) -> Py<Option<(String, Option<Value>)>> {
        let row = rec.row();
        let key = s(row, "interruption_id");
        self.once_seen.remove(&key);
        if resend || !rec.state().is_some_and(RecordState::is_waiting) {
            return Ok(Some((message, None)));
        }
        let Some(once) = self.once_words.as_ref() else {
            return Ok(Some((message, None)));
        };
        // A cancelled recovery may never reach the final check. A
        // later outage gets a fresh grace, even on a different home.
        if self
            .word_wait
            .0
            .get()
            .is_some_and(|run| (self.monotonic)() - run.last > GRACE)
        {
            self.word_wait.0.take();
        }
        // A copied turn and the first default-home note prove no ownership.
        let proven = || {
            Ok(!self.home_key.is_empty()
                || self.store.default_owner(row)?.as_deref()
                    == Some(self.default_home_key.as_str()))
        };
        let folder = if self.home_key.is_empty() {
            &self.default_home_key
        } else {
            &self.home_key
        };
        let words = match once.preparing(&key, folder, &proven) {
            Ok(Some(words)) => words,
            Err(_) if self.blocked(Refusal::Read) => {
                self.kept_plain();
                return Ok(Some((message, None)));
            }
            result => {
                let (event, delay) = if result.is_ok() {
                    ("once_words_kept", 300.)
                } else {
                    ("once_words_unavailable", self.word_delay())
                };
                self.log(Some(rec.thread()), event, Value::Null);
                self.transition(
                    row,
                    "waiting_retry",
                    Some("released_before_send"),
                    Some(delay),
                    None,
                    Row::new(),
                )?;
                return Ok(None);
            }
        };
        self.once_seen.insert(key, words.clone()); // what the file held as this one was built
        let environ = continuation::Environ {
            variable: &|name: &str| (self.environ)(name),
            windows: &|| (self.windows_languages)(),
        };
        let values = self.policy();
        let at = Settings {
            values: &values,
            row: rec.whole(),
            limits: &Value::Object(limits.clone()),
            environ: &environ,
            clock: self.local.as_ref(),
        };
        let joined = continuation::with_once_words(
            &Value::from(message.as_str()),
            &words,
            get(row, "category"),
            &at,
        );
        Ok(Some(match joined {
            Ok(Value::Str(joined)) => {
                let joined = String::from_utf8_lossy(joined.as_bytes()).into_owned();
                if joined != message {
                    (joined, Some(words))
                } else {
                    (message, None)
                }
            }
            _ => (message, None),
        }))
    }

    /// `_spend_once_words(claim, words)`: the words taken off the file as the continuation carrying them is handed to
    /// Codex, so they are never sent twice.
    pub(crate) fn spend_once_words<T>(
        &mut self,
        before: &Row,
        claim: &Row,
        once: Option<Value>,
        message: T,
        plain: T,
    ) -> Py<Option<T>> {
        let key = s(claim, "interruption_id");
        let Some(seen) = self.once_seen.get(&key) else {
            return Ok(Some(plain));
        };
        let file = self.once_words.as_ref().ok_or("OSError")?;
        match file.unchanged(&key, seen) {
            Ok(Value::Bool(false)) => (),
            Ok(Value::Bool(true)) => {
                let Some(words) = once else {
                    return Ok(Some(message));
                };
                // A revoked payload cannot be changed inside the guard.
                // Only rebuild a refused send. A newly due record still
                // gets its own readable words, even after another's stop.
                if text_of(before, "last_error") == Some("released_before_send")
                    && self.plain_before_launch()
                {
                    return Ok(Some(plain));
                }
                if file.remove(&key, &words) == Ok(Value::Bool(true)) {
                    self.once_sent.insert(key, words);
                    self.log(Some(&s(claim, "thread_id")), "once_words_sent", Value::Null);
                    return Ok(Some(message));
                }
                if file.unchanged(&key, &Value::Null) == Ok(Value::Bool(true)) {
                    self.once_seen.insert(key, Value::Null);
                    return Ok(Some(plain));
                }
                if file.unchanged(&key, seen) != Ok(Value::Bool(false))
                    && self.blocked(Refusal::Write)
                {
                    return Ok(Some(plain));
                }
            }
            _ if self.blocked(Refusal::Read) => return Ok(Some(plain)),
            _ => (),
        }
        self.refund_launch(before, claim, "waiting_retry", "released_before_send")?;
        Ok(None)
    }

    pub(crate) fn finish_once_words(&mut self, key: &str, not_started: bool) {
        if let Some(words) = self.once_sent.remove(key)
            && let Some(once) = self.once_words.as_ref()
        {
            if !not_started {
                let _ = once.forget(key);
            } else if once.restore(key, &words).is_err() {
                self.once_back.insert(key.to_owned(), words); // put back at the next look
            }
        }
    }

    /// Words of a send that never started which could not be put back then (a busy file): tried until they are.
    fn restore_once_words(&mut self) {
        if let Some(once) = &self.once_words {
            self.once_back
                .retain(|key, words| once.restore(key, words).is_err());
        }
    }

    /// `_prune_once_words()`: words of an interruption no longer waiting, deleted (the default home's engine only).
    pub(crate) fn prune_once_words(&mut self) {
        self.restore_once_words();
        // What a file held as a continuation was built is asked for in that same look: one whose claim was refused, or
        // given back before, leaves it behind.
        self.once_seen.clear();
        if self.once_words.is_none() || !self.home_key.is_empty() {
            return;
        }
        let store = self.store.as_ref();
        let mut keep = |key: &str| -> Py<bool> {
            Ok(store
                .get(key)?
                .as_ref()
                .and_then(crate::rec::state_of)
                .is_some_and(|state| state.is_waiting() || state.is_claimed()))
        };
        let pruned = self
            .once_words
            .as_ref()
            .map_or(Ok(()), |once| once.prune(&mut keep));
        if pruned.is_err() {
            self.log(None, "once_words_unavailable", Value::Null);
        }
    }
}
