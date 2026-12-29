//! Whole-home queries require a database. A failure scan still counts as a
//! look at history, so a waiting recovery need not trigger the switch itself.
use super::*;

impl LocalSource {
    pub(super) fn scan<T>(
        &self,
        kind: &str,
        body: impl FnOnce(&Connection) -> Result<T>,
    ) -> Result<T> {
        self.with_db(kind, About::DatabaseOnly, body)
    }
}

use crate::documented::{self, After, Need};
use std::collections::BTreeMap;

const MAX_RECORDS: usize = 1024;

#[derive(PartialEq)]
struct Anchor {
    turn: String,
    ordinal: i64,
    completed: Value,
}

#[derive(Default)]
pub(super) struct Records {
    entries: BTreeMap<String, Vec<Anchor>>,
    count: usize,
    overflow: bool,
}

impl LocalSource {
    pub(super) fn recorded(&self, id: &str, row: &Row) -> bool {
        matches!(row.get("rollout_ordinal"), Cell::Int(_))
            && self
                .fallback
                .as_ref()
                .and_then(|m| m.records.lock().ok())
                .is_some_and(|r| r.contains(id))
    }

    /// Borrow this home's existing store read. Never collect a position from Codex.
    pub fn recorded_turns(&self, rows: &mut dyn Iterator<Item = &Map>) {
        let Some(memory) = self.fallback.as_ref().filter(|_| documented::on()) else {
            return;
        };
        for row in rows {
            let text = |name: &str| {
                row.get(name)
                    .and_then(pyval::text)
                    .unwrap_or_default()
                    .to_owned()
            };
            let thread = text("thread_id");
            let anchor = Anchor {
                turn: text("turn_id"),
                ordinal: row
                    .get("ordinal")
                    .and_then(whole)
                    .and_then(|n| i64::try_from(n).ok())
                    .unwrap_or(-1),
                completed: row.get("completed_at").cloned().unwrap_or(Value::Null),
            };
            let mut records = memory.records.lock().unwrap_or_else(|p| p.into_inner());
            if records
                .entries
                .get(&thread)
                .is_some_and(|v| v.contains(&anchor))
            {
                continue;
            }
            if records.count == MAX_RECORDS {
                records.overflow = true;
                break;
            }
            records.count += 1;
            records
                .entries
                .entry(thread.clone())
                .or_default()
                .push(anchor);
            drop(records);
            self.discard_snapshot(&thread);
        }
    }
}

impl Records {
    pub(super) fn contains(&self, id: &str) -> bool {
        self.overflow || self.entries.contains_key(id)
    }

    /// The reader returns a complete conversation, oldest first in ordinal order.
    /// Only exact matches can become INTEGERs. The other positions stay REAL,
    /// usable for comparisons within this read but never for a new interruption.
    pub(super) fn place(&self, db: &Connection, id: &str) -> Result<()> {
        if self.overflow {
            return Err(Error::unavailable());
        }
        let Some(anchors) = self.entries.get(id) else {
            return Ok(());
        };
        let mut ordered: Vec<_> = anchors.iter().collect();
        ordered.sort_by_key(|a| a.ordinal);
        let rows = sql::query(
            db,
            "SELECT turn_id,completed_at FROM thread_turns WHERE thread_id=? ORDER BY rollout_ordinal LIMIT 8193",
            &[Param::Text(id)],
        )?;
        if rows.len() > 8192 {
            return Err(Error::unavailable());
        }
        let mut positions = BTreeMap::new();
        let mut next = 0;
        for a in ordered {
            if !(0..SPAN).contains(&i128::from(a.ordinal))
                || !is_uuid(&a.turn)
                || !epoch(&a.completed)?
            {
                return Err(Error::unavailable());
            }
            let at = next
                + rows[next..]
                    .iter()
                    .position(|r| r.at(0).text() == Some(&a.turn))
                    .ok_or_else(Error::unavailable)?;
            if !pyval::eq(&rows[at].at(1).value(), &a.completed) {
                return Err(Error::unavailable());
            }
            positions.insert(at, a.ordinal);
            next = at + 1;
        }
        let (&first, &base) = positions.first_key_value().ok_or_else(Error::unavailable)?;
        let mut number = base - first as i64;
        // Only Tables' private, in-memory connection can be numbered.
        if db.path().is_some_and(|path| !path.is_empty()) {
            return Err(Error::unavailable());
        }
        db.execute_batch("PRAGMA query_only=OFF")?;
        let mut update = db
            .prepare("UPDATE thread_turns SET rollout_ordinal=? WHERE thread_id=? AND turn_id=?")?;
        for (at, row) in rows.iter().enumerate() {
            let value = if let Some(&stored) = positions.get(&at) {
                if stored < number {
                    return Err(Error::unavailable());
                }
                number = stored;
                Param::Int(stored)
            } else {
                Param::Real(number as f64)
            };
            if update.execute(rusqlite::params![value, id, row.at(0).text()])? != 1 {
                return Err(Error::unavailable());
            }
            number += 1;
        }
        db.execute_batch("PRAGMA query_only=ON")?;
        for a in anchors {
            documented::require(
                db,
                Need::After(&After {
                    turn_id: a.turn.clone(),
                    ordinal: a.ordinal,
                }),
            )?;
        }
        Ok(())
    }
}
