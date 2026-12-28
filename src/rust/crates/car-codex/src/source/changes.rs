//! Extra evidence for the minute self-check only. Never used to grant eligibility.
use super::*;
use crate::values::{DESKTOP_ORIGINATORS, INTERNAL_THREAD_SOURCES, OWN_THREAD_SOURCES};
use car_machine::pyval::text;

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum Scan {
    Plain,
    Remember,
    Check,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum HistoryChange {
    None,
    DesktopMode,
    NeedsHistory,
}

fn internal(word: &str) -> bool {
    INTERNAL_THREAD_SOURCES.contains(&word)
        || matches!(word, "exec" | "review" | "internal" | "mcp" | "codex_exec")
        || word.to_ascii_lowercase().contains("subagent")
}

fn label_changed(value: &Value) -> Option<bool> {
    let word = match value {
        Value::Null => return Some(false),
        _ => text(value)?,
    };
    if internal(word) || word.is_empty() {
        return None;
    }
    Some(!OWN_THREAD_SOURCES.contains(&Some(word)))
}

impl LocalSource {
    pub(super) fn inspect_row(
        &self,
        id: &str,
        turn: Option<&str>,
        row: &Row,
        change: Option<&mut HistoryChange>,
    ) -> Result<Verdict> {
        let verdict =
            self.eligible_row(id, false, &self.session_kinds, turn, &self.widened, row)?;
        if let Some(change) = change
            && let Some(why) = &verdict.1
            && why.reason == skips_other_kind()
            && let Some(kind) = why.kind.as_deref()
            && !matches!(kind, "archived" | "file")
            && (!kind.starts_with("originator ") || crate::unknown::unknown_label(kind).is_some())
        {
            *change = self.change(id, row).unwrap_or(HistoryChange::None);
        }
        Ok(verdict)
    }

    fn change(&self, id: &str, row: &Row) -> Option<HistoryChange> {
        if !matches!(row.get("archived"), Cell::Int(0) | Cell::Real(0.0)) {
            return None;
        }
        let source = row.get("source").text()?;
        if matches!(source, "" | "cli") || internal(source) {
            return None;
        }
        let own = row.value("thread_source");
        let thread = label_changed(&own)?;
        let mode = row.get("history_mode").text().filter(|s| !s.is_empty())? != "paginated";
        let path =
            rollout::confined(self.os(), &self.home, id, &row.value("rollout_path")).ok()??;
        let payload = Value::Object(rollout::session_meta(&path).ok()??);
        let Value::Object(first) = &payload else {
            return None;
        };
        if text(first.get("id")?)? != id {
            return None;
        }
        let file = text(first.get("source")?)?;
        if file.is_empty() || internal(file) {
            return None;
        }
        let label = first
            .get("thread_source")
            .unwrap_or(&car_machine::json::NULL);
        let changed = label_changed(label)?;
        if !thread && !changed && !pyval::eq(&own, label) {
            return None;
        }
        let author = text(first.get("originator")?)?;
        if author.is_empty() || (internal(author) && author != "codex_exec") {
            return None;
        }
        let new_author = !crate::unknown::known_originator(author);
        let new_file = !matches!(file, "vscode" | "cli");
        // A known part of the header must still fit an app conversation.
        // A handoff can be a previous conversation, never a new desktop one.
        let possible = eligibility::APPS.iter().any(|kind| {
            eligibility::shape(kind).is_some_and(|shape| {
                (new_file || file == shape.first_source)
                    && (new_author || shape.originators.contains(&author))
                    && (!eligibility::FORKS_ONLY.contains(kind) || eligibility::forked(&payload))
            })
        });
        if !possible {
            return None;
        }
        if source != "vscode" || new_file || thread || changed || new_author {
            Some(HistoryChange::NeedsHistory)
        } else if mode {
            Some(if DESKTOP_ORIGINATORS.contains(&author) {
                HistoryChange::DesktopMode
            } else {
                HistoryChange::NeedsHistory
            })
        } else {
            None
        }
    }

    // A bounded witness for a turn accepted before it reached the store.
    pub(super) fn accepted(&self, id: &str, turn: &str) {
        let mut owners = self
            .owners
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if owners.accepted.get(id).is_some_and(|old| old == turn) {
            return;
        }
        owners.accepted.shift_remove(id);
        if owners.accepted.len() >= OWNERS_HELD {
            owners.accepted.shift_remove_index(0);
        }
        owners.accepted.insert(id.to_owned(), turn.to_owned());
    }

    pub(super) fn mark_change(&self, entry: &mut Map, change: HistoryChange) {
        if change == HistoryChange::None {
            return;
        }
        let (Some(id), Some(turn)) = (text(&entry["thread_id"]), text(&entry["turn_id"])) else {
            return;
        };
        let known = change == HistoryChange::DesktopMode
            || self
                .owners
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .accepted
                .get(id)
                .is_some_and(|old| old != turn);
        // False still needs proof from this home's recovery records.
        entry.insert("changed_history".into(), Value::Bool(known));
    }

    /// The minute check alone needs private evidence beside the ordinary skip reason.
    pub fn watch_skips(
        &self,
        since: &Value,
        before: &Value,
        known: &BTreeSet<String>,
    ) -> Result<Map> {
        self.passed_over_with(since, before, false, known, None, None, Scan::Check)
    }

    /// What `look` finds (`owner(turns_id, turn_id)`), remembered where `remember` is set and both ids are text.
    pub(super) fn owner_for(
        &self,
        turns_id: Option<&str>,
        turn_id: Option<&str>,
        scan: Scan,
        look: impl FnOnce(Option<&mut HistoryChange>) -> Result<Owned>,
    ) -> Result<Observed> {
        let (Scan::Check | Scan::Remember, Some(thread), Some(turn)) = (scan, turns_id, turn_id)
        else {
            return Ok((look(None)?, HistoryChange::None));
        };
        let owners = || {
            self.owners
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
        };
        let key = (thread.to_owned(), turn.to_owned());
        let now = rollout::monotonic();
        {
            let mut held = owners();
            held.scoped(&self.widened, &self.session_kinds);
            if let Some(found) = held.get(&key, now) {
                return Ok(found);
            }
        }
        let mut change = HistoryChange::None;
        let found = (look(Some(&mut change))?, change);
        owners().put(key, now, found.clone());
        Ok(found)
    }
}
