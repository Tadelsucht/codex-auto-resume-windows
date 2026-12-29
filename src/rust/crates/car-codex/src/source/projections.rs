//! Ordered observations. Only database rows are prefetched. The split algorithm,
//! session metadata, confinement and the final stat all run at observation time.
use super::*;
use batch::{ReadBatch, Rows};

const THREADS: &str =
    "SELECT w.pos,t.id,t.rollout_path,t.source,t.thread_source,t.archived,t.history_mode
    FROM wanted w JOIN threads t ON t.id=w.key";
const OFFSETS: &str = "SELECT p.next_rollout_byte_offset,w.pos
    FROM wanted w JOIN thread_history_projection_state p ON p.thread_id=w.key";

pub(super) fn split(id: &str, path: Option<&str>) -> bool {
    path.and_then(|file| rollout::continued_id(id, &name_of(file)))
        .is_some()
}

impl LocalSource {
    /// One independent result per input, including duplicate and malformed IDs.
    pub fn projections<'a>(&'a self, ids: &'a [String]) -> impl Iterator<Item = Result<Map>> + 'a {
        let mut state = Rows::default();
        let mut history = Rows::default();
        (0..ids.len()).map(move |i| {
            let id = &ids[i];
            if !is_uuid(id) {
                return self.projection(id);
            }
            let mut batch = ReadBatch::new(self);
            let Some((_, rows)) = state.get(&mut batch, "state", &ids[i..], THREADS) else {
                return self.projection(id);
            };
            let [row] = rows.as_slice() else {
                return self.projection(id);
            };
            let outcome = (|| {
                let (file, why) =
                    self.eligible_row(id, false, &self.session_kinds, None, &self.widened, row)?;
                if split(id, file.as_deref()) {
                    state.clear();
                    history.clear();
                    batch.release(&["state", "history"]);
                    let (_, chain, _) = self.chain_from(id, file, why)?;
                    return self.project_current(id, chain.last().map_or(id, String::as_str));
                }
                let (offsets, current) = if let Some(hit) = history.cached_offsets(self, id, &state)
                {
                    hit
                } else {
                    let Some((table, offsets)) =
                        history.get(&mut batch, "history", &ids[i..], OFFSETS)
                    else {
                        batch.release(&["state", "history"]);
                        return self.project_current(id, id);
                    };
                    batch.release(&["history"]);
                    if !table {
                        return Ok(Projection::File(None, false, None));
                    }
                    if offsets.len() > 1 {
                        batch.release(&["state"]);
                        return self.project_current(id, id);
                    }
                    (offsets, state.current(self, "state"))
                };
                let path = if current {
                    rollout::confined(self.os(), &self.home, id, &row.value("rollout_path"))?
                } else {
                    self.path_in(id, &mut batch)?
                };
                Ok(Projection::File(offsets.into_iter().next(), true, path))
            })();
            drop(batch);
            Self::projection_result(outcome)
        })
    }
}

pub(super) enum Projection {
    File(Option<Row>, bool, Option<String>),
    Documented(Option<bool>),
}

pub(super) fn documented(_source: &LocalSource, db: &Connection, id: &str) -> Result<Projection> {
    let lag = crate::documented::LAG_MS;
    #[cfg(feature = "soak-probe")]
    let lag = _source.lag_ms.or(lag);
    let Some(lag) = lag else {
        return Ok(Projection::Documented(None));
    };
    let rows = sql::query(
        db,
        "SELECT started_at,completed_at FROM thread_turns WHERE thread_id=?",
        &[Param::Text(id)],
    )?;
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_err(|_| Error::unavailable())?
        .as_secs_f64();
    #[cfg(feature = "soak-probe")]
    let now = if _source.clock.is_some() {
        _source.read_clock()
    } else {
        now
    };
    Ok(Projection::Documented(older_than(&rows, now, lag)?))
}

pub(super) fn older_than(rows: &[Row], now: f64, lag: u64) -> Result<Option<bool>> {
    if rows.is_empty() {
        return Ok(None);
    }
    let mut fresh = true;
    for row in rows {
        let (start, end) = (row.at(0).value(), row.at(1).value());
        if !epoch(&start)? || !epoch(&end)? || !pyval::less_or_equal(&start, &end)? {
            return Ok(None);
        }
        fresh &= pyval::minus(&Value::Float(now), &end)? * 1000.0 > lag as f64;
    }
    Ok(Some(fresh))
}
