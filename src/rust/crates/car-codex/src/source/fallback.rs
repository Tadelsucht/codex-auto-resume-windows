//! Only after a sustained break in this kind, for this reader's own home.
use super::*;
use crate::documented::{self, After, Scope};

/// Borrow the inputs. A healthy read never builds a scope or lists sessions.
pub(super) enum About<'a> {
    DatabaseOnly,
    Window(&'a Window<'a>),
    Thread(&'a str),
    Chain(&'a [String]),
    After(&'a [String], Option<&'a str>, &'a Value),
    Many(&'a BTreeSet<&'a str>),
    Selected(&'a [Row]),
}

impl About<'_> {
    fn scope(self) -> Option<Scope> {
        let mut after = None;
        let threads = match self {
            Self::DatabaseOnly => return None,
            Self::Thread(id) => vec![id.to_owned()],
            Self::Chain([id]) => vec![id.clone()],
            Self::After([id], Some(turn), ordinal) if is_uuid(turn) => {
                let n = whole(ordinal)?;
                if !(0..SPAN).contains(&n) {
                    return None;
                }
                after = Some(After {
                    turn_id: turn.to_owned(),
                    ordinal: i64::try_from(n).ok()?,
                });
                vec![id.clone()]
            }
            Self::Many(ids) if ids.len() <= 20 => ids.iter().map(|id| (*id).to_owned()).collect(),
            Self::Selected(rows) if rows.len() <= 20 => rows
                .iter()
                .map(|row| row.get("thread_id").text().map(str::to_owned))
                .collect::<Option<_>>()?,
            // Split chains and ordinals without a known turn are unmeasured.
            _ => return None,
        };
        (!threads.is_empty() && threads.iter().all(|id| is_uuid(id)))
            .then_some(Scope { threads, after })
    }
}

#[derive(Default, Clone, Copy)]
struct Break {
    since: f64,
    looks: u8,
    last_look: u64,
    active: bool,
    next_tick: f64,
    next_watch: f64,
    deferred: bool,
}

#[derive(Default)]
pub(super) struct Memory {
    cycle: std::sync::atomic::AtomicU64,
    pub(super) rounds: survey::Rounds,
    breaks: Mutex<[Break; DB_KINDS.len()]>,
}

impl Memory {
    fn breaks(&self) -> std::sync::MutexGuard<'_, [Break; DB_KINDS.len()]> {
        self.breaks
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
    }
}

impl LocalSource {
    fn read_clock(&self) -> f64 {
        #[cfg(test)]
        if let Some(clock) = &self.clock {
            return clock();
        }
        rollout::monotonic()
    }

    pub(super) fn reset_break(&self, slot: usize) {
        if let Some(memory) = &self.fallback {
            let mut held = memory.breaks();
            if held[slot].active {
                memory.rounds.reset(DB_KINDS[slot].name);
            }
            held[slot] = Break::default();
        }
    }

    pub(super) fn using_documented(&self, kind: &str) -> bool {
        self.fallback.as_ref().is_some_and(|memory| {
            documented::on()
                && DB_KINDS
                    .iter()
                    .zip(memory.breaks().iter())
                    .any(|(spec, b)| spec.name == kind && b.active)
        })
    }

    pub(super) fn alternative(
        &self,
        slot: usize,
        about: About<'_>,
        missing: bool,
    ) -> Option<Result<Connection>> {
        let by = self.documented.as_ref()?;
        let memory = self.fallback.as_ref()?;
        if !documented::on() || matches!(about, About::DatabaseOnly) {
            return None;
        }
        let spec = crate::paths::kind(DB_KINDS[slot].name)?;
        if missing {
            let occupied = match spec.name {
                "history" => true, // open_checked already checked for HistoryNotYet
                "state" => self.has_sessions(),
                _ => self
                    .no_conversation()
                    .map_or_else(|_| self.has_sessions(), |empty| !empty),
            };
            if !occupied {
                self.reset_break(slot);
                return None;
            }
        }
        let now = self.read_clock();
        {
            let mut held = memory.breaks();
            let broken = &mut held[slot];
            if broken.looks == 0 || now < broken.since {
                *broken = Break {
                    since: now,
                    ..Break::default()
                };
            }
            let cycle = memory.cycle.load(std::sync::atomic::Ordering::Relaxed);
            if cycle == 0 || broken.last_look != cycle {
                broken.looks = broken.looks.saturating_add(1);
                broken.last_look = cycle;
            }
            if broken.looks < 3 || now - broken.since < 60.0 {
                return None;
            }
            if !broken.active {
                broken.active = true;
                broken.next_tick = now + 60.;
                broken.next_watch = now + 5.;
            }
            if broken.deferred {
                return None;
            }
        }
        let tables = |scope: &Scope| {
            let db = by.tables(spec, scope).map_err(|_| Error::unavailable())?;
            // Even a count over the remaining columns can succeed on a partial table.
            if !Self::schema_ok(&db, spec).unwrap_or(false) {
                return Err(Error::unavailable());
            }
            Ok(db)
        };
        if let About::Window(window) = about {
            return Some(
                window
                    .open(self, tables, &memory.rounds)
                    .map_err(|e| match e {
                        Error::Source(_) => e,
                        _ => Error::unavailable(),
                    }),
            );
        }
        let scope = about.scope()?;
        Some((|| {
            let db = tables(&scope)?;
            if let Some(after) = &scope.after {
                let anchor = sql::query(
                    &db,
                    "SELECT rollout_ordinal FROM thread_turns WHERE thread_id=? AND turn_id=?",
                    &[Param::Text(&scope.threads[0]), Param::Text(&after.turn_id)],
                )
                .map_err(|_| Error::unavailable())?;
                if !matches!(anchor.as_slice(),[row] if row.at(0)==&Cell::Int(after.ordinal)) {
                    return Err(Error::unavailable());
                }
            }
            Ok(db)
        })())
    }
}

impl LocalSource {
    /// Start an engine tick or a between-tick queue watch. Only the second
    /// path is paced. Each SQL call still tries the file first, even mid-minute.
    pub fn begin_documented_look(&self, watch: bool) -> bool {
        let Some(memory) = self.fallback.as_ref().filter(|_| documented::on()) else {
            return true;
        };
        memory
            .cycle
            .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
        let mut held = memory.breaks();
        if !held.iter().any(|b| b.active) {
            return true;
        }
        let now = self.read_clock();
        if watch && held.iter().any(|b| b.active && b.next_watch > now) {
            return false;
        }
        for (kind, b) in DB_KINDS
            .iter()
            .zip(held.iter_mut())
            .filter(|(_, b)| b.active)
        {
            // A queued item needs the marker in history and its owner in
            // state too. A watch pass does not postpone the next full look.
            b.deferred = if watch || kind.name == "queue" {
                now < b.next_watch
            } else {
                now < b.next_tick
            };
            if !watch && !b.deferred {
                b.next_tick = now + 60.;
            }
            if now >= b.next_watch {
                b.next_watch = now + 5.;
            }
        }
        true
    }

    /// Seconds to a full look (if any) and to a watch pass (only when needed).
    /// No extra wake while the files read. The watcher takes the earliest home.
    pub fn documented_wait(&self) -> Option<(Option<f64>, f64)> {
        let memory = self.fallback.as_ref().filter(|_| documented::on())?;
        let held = memory.breaks();
        let active = DB_KINDS.iter().zip(held.iter()).filter(|(_, b)| b.active);
        let watch = active.clone().map(|(_, b)| b.next_watch).reduce(f64::max)?;
        let now = self.read_clock();
        let tick = active
            .filter(|(kind, _)| kind.name != "queue")
            .map(|(_, b)| (b.next_tick - now).max(0.))
            .reduce(f64::min);
        Some((tick, (watch - now).max(0.)))
    }
}
