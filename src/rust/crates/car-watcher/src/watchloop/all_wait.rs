use super::impossible;
use super::{Loop, Res, Store, TickEngine, World};
use car_machine::json::{Map, Value};
use car_machine::pyval::text;
use car_policy::classify::selfcheck::{all_wait_view, wait_key};

struct Sample<'a> {
    cause: &'a str,
    count: i64,
    success: f64,
    proof: bool,
}

fn proven(cause: &str) -> bool {
    matches!(
        cause,
        "engine_missing"
            | "history_unreadable"
            | "engine_incompatible"
            | "projection_table_missing"
            | "usage_probe_broken_answer"
            | "usage_probe_broken_request"
            | "held_elsewhere"
            | "locks_unread"
            | "stale_database"
    )
}

fn number(map: &Map, key: &str) -> i64 {
    if let Some(Value::Int(n)) = map.get(key) {
        n.as_i64().unwrap_or_default()
    } else {
        0
    }
}

// At capacity, keep the warning visible but stop adding notices until a
// confirmed recovery. Evicting an old key would allow a repeat on rollback.
const LIMIT: usize = 48;
fn update(note: &mut Map, s: Sample<'_>, now: i64, version: &str, enabled: bool) -> bool {
    let previous = match note.get("all_wait") {
        Some(Value::Object(m)) => m,
        _ => &Map::new(),
    };
    let last = match previous.get("success") {
        Some(Value::Float(n)) if n.is_finite() => *n,
        _ => 0.,
    };
    let progressed = s.success > last;
    let mut told = match previous.get("told") {
        Some(Value::Array(keys)) if !progressed => keys
            .iter()
            .take(LIMIT)
            .filter(|v| {
                text(v).is_some_and(|k| k.len() == 32 && k.bytes().all(|b| b.is_ascii_hexdigit()))
            })
            .cloned()
            .collect::<Vec<_>>(),
        _ => Vec::new(),
    };
    let mut wait = Map::new();
    let mut tell = false;
    if wait_key(s.cause).is_some() {
        let since = number(previous, "since");
        let same = !progressed
            && previous.get("cause").and_then(text) == Some(s.cause)
            && (0..=now).contains(&since);
        let since = if same { since } else { now };
        let looks = if s.proof {
            if same {
                number(previous, "looks").clamp(0, impossible::TICKS - 1) + 1
            } else {
                1
            }
        } else {
            0
        };
        let ready = if s.proof {
            looks >= impossible::TICKS
        } else {
            now - since >= 1800
        };
        wait.insert("cause".into(), Value::from(s.cause));
        wait.insert("count".into(), Value::from(s.count.min(999_999)));
        wait.insert("since".into(), Value::from(since));
        wait.insert("looks".into(), Value::from(looks));
        wait.insert("ready".into(), Value::Bool(ready));
        if ready && enabled && told.len() < LIMIT {
            use car_machine::hash::{hex, sha256};
            let key = Value::from(hex(
                &sha256(format!("{}|{version}", s.cause).as_bytes())[..16]
            ));
            if !told.contains(&key) {
                told.push(key);
                tell = true;
            }
        }
    }
    if !told.is_empty() {
        wait.insert("told".into(), Value::Array(told));
    }
    if wait.is_empty() {
        note.shift_remove("all_wait");
    } else {
        wait.insert("success".into(), Value::Float(s.success.max(last)));
        note.insert("all_wait".into(), Value::Object(wait));
    }
    tell
}
#[derive(Default)]
struct Due {
    first: String,
    count: i64,
    mixed: bool,
    any: bool,
}
impl Due {
    fn add(&mut self, why: &str) {
        self.any = true;
        match why {
            "paused"
            | "thread_disabled"
            | "observe_only"
            | "held"
            | "cancel_requested"
            | "quiet_hours"
            | "not_due"
            | "waiting_reset"
            | "usage_unavailable"
            | "postponed"
            | "desktop_app_unavailable"
            | "after_sleep"
            | "workspace_changed"
            | "account_changed"
            | "context_cost" => return,
            _ => {}
        }
        if self.count == 0 && wait_key(why).is_some() {
            self.first = why.to_owned();
        }
        self.mixed |= self.first.is_empty() || self.first != why;
        self.count += 1;
    }

    fn handed(&mut self, waits: &Map) {
        for reason in waits.values() {
            self.add(text(reason).unwrap_or(""));
        }
    }

    fn cause<'a>(
        &'a self,
        detection: Option<&'a str>,
        unmatched: Option<&'a str>,
        rule: Option<&'a str>,
    ) -> (&'a str, i64) {
        if let Some(problem) = detection {
            return (problem, self.count);
        }
        if !self.any {
            return (unmatched.unwrap_or(""), 0);
        }
        if self.mixed || self.count == 0 {
            return ("", 0);
        }
        let raw = self.first.as_str();
        let proved = rule.filter(|r| match *r {
            "held_elsewhere" => impossible::ELSEWHERE_REASONS.contains(&raw),
            "locks_unread" => impossible::LOCKS_UNREAD_REASONS.contains(&raw),
            "stale_database" => impossible::history_wait(raw),
            _ => false,
        });
        (proved.unwrap_or(raw), self.count)
    }
}
fn suppressed(enabled: bool, observing: bool, quiet: bool, power: bool) -> bool {
    !enabled || observing || quiet || power
}
pub(super) fn shown(state: &Loop) -> Value {
    match state.self_check_written.as_ref() {
        Some(Value::Object(note)) => all_wait_view(note),
        _ => Value::Null,
    }
}

pub(crate) fn previous_check(path: &std::path::Path) -> Option<Value> {
    use std::io::Read;
    if car_platform::links::is_symlink(path) || !path.is_file() {
        return None;
    }
    let mut bytes = Vec::new();
    std::fs::File::open(path)
        .ok()?
        .take(4097)
        .read_to_end(&mut bytes)
        .ok()?;
    if bytes.len() > 4096 {
        return None;
    }
    let note = car_machine::json::from_slice(&bytes).ok()?;
    if matches!(&note,Value::Object(m) if m.get("format").and_then(text)==Some(car_machine::vocab_gen::domain_public::SELF_CHECK_FORMAT))
    {
        Some(note)
    } else {
        None
    }
}

#[derive(Default)]
pub(super) struct Look {
    pub detection: Option<&'static str>,
    pub rule: Option<&'static str>,
    pub sampled: bool,
    pub checked_labels: bool,
    pub power: bool,
}

impl Look {
    pub(super) fn apply(
        &self,
        world: &dyn World,
        store: &Store,
        state: &Loop,
        engine: Option<&dyn TickEngine>,
        note: &mut Map,
        time: (f64, &Value),
    ) -> Res<Option<Map>> {
        use car_policy::settings;
        let (now, version) = time;
        let seen = engine.map_or(Value::Null, TickEngine::version_seen);
        let version = text(&seen).or_else(|| text(version)).unwrap_or("");
        let settings = world.values();
        let managed = world.managed();
        let facts = store.settings_facts()?;
        let quiet = settings::managed::quiet_sources(&settings, &managed)
            .iter()
            .any(|source| {
                car_policy::classify::quiet::quiet_until(
                    &Value::Float(now),
                    source,
                    crate::notices::local_clock().as_ref(),
                )
                .map_or(true, |until| until.is_some())
            });
        let skip = suppressed(
            facts.enabled && !managed.disable_auto_resume,
            facts.observe_only,
            quiet,
            self.power,
        );
        let mut due = Due::default();
        let success =
            store.visit_due_waits(now, engine.map_or(0., TickEngine::reset_grace), |reason| {
                due.add(reason)
            })?;
        for e in engine.into_iter().chain(
            state
                .homes
                .runs
                .iter()
                .filter(|r| !r.retiring)
                .map(|r| &*r.engine),
        ) {
            due.handed(&e.handed_waits());
        }
        let unmatched = world.unmatched();
        let old = match note.get("all_wait") {
            Some(Value::Object(w)) => Some(w),
            _ => None,
        };
        let previous = old
            .and_then(|m| m.get("cause"))
            .and_then(text)
            .map(str::to_owned);
        let rule = if self.sampled {
            self.rule
        } else {
            previous.as_deref()
        };
        let (cause, count) = if skip {
            ("", 0)
        } else if self.detection.is_none() && engine.is_some() && state.labels.changed > 0 {
            // Hold the previous sample between minute looks. Fast ticks and a failed
            // read must never turn one skipped conversation into three observations.
            if !self.checked_labels {
                return Ok(None);
            }
            ("history_unreadable", state.labels.changed)
        } else {
            due.cause(self.detection, unmatched, rule)
        };
        if !self.sampled
            && matches!(cause, "locks_unread" | "stale_database" | "held_elsewhere")
            && old.is_some_and(|m| m.get("success") == Some(&Value::Float(success)))
        {
            if let Some(Value::Object(cell)) = note.get_mut("all_wait") {
                cell.insert("count".into(), Value::from(count.min(999_999)));
            }
            return Ok(None);
        }
        let proof = proven(cause);
        let enabled = settings::notification_enabled(&settings, "all_wait").unwrap_or(false);
        if update(
            note,
            Sample {
                cause,
                count,
                proof,
                success,
            },
            now as i64,
            version,
            enabled,
        ) && let Ok(mut detail) = all_wait_view(note).into_object()
        {
            detail.insert("now".into(), Value::from(now as i64));
            return Ok(Some(detail));
        }
        Ok(None)
    }
}

#[cfg(test)]
#[path = "all_wait_tests.rs"]
mod tests;
