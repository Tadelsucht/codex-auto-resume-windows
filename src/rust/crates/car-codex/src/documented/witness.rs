//! Rollout metadata only. A self-consistent list can still lag behind the writer.
use super::*;
use std::time::{Duration, SystemTime};

#[derive(PartialEq)]
struct Stamp {
    path: String,
    len: u64,
    written: SystemTime,
}

fn stamp(source: &LocalSource, id: &str) -> Option<Stamp> {
    let path = source.rollout_path(id).ok()??;
    let file = std::fs::metadata(&path).ok()?;
    if !file.is_file() {
        return None;
    }
    Some(Stamp {
        path,
        len: file.len(),
        written: file.modified().ok()?,
    })
}

pub(crate) struct Walk {
    before: Stamp,
    start: SystemTime,
}

impl LocalSource {
    pub(crate) fn observe_rollout(&self, id: &str) -> Option<Walk> {
        let start = SystemTime::now();
        let before = stamp(self, id)?;
        start.duration_since(before.written).ok()?;
        Some(Walk { before, start })
    }
}

impl Walk {
    // Check both ends, and check again if a live comparison was delayed
    // by another question. No witness survives this projection.
    pub(crate) fn unchanged(&self, source: &LocalSource, id: &str) -> bool {
        stamp(source, id)
            .is_some_and(|after| self.before == after && self.start <= SystemTime::now())
    }

    pub(super) fn quiet(&self, source: &LocalSource, id: &str, lag: u64) -> Option<(bool, f64)> {
        if !self.unchanged(source, id) {
            return None;
        }
        let age = self.start.duration_since(self.before.written).ok()?;
        Some((
            age > Duration::from_millis(lag),
            self.start
                .duration_since(SystemTime::UNIX_EPOCH)
                .ok()?
                .as_secs_f64(),
        ))
    }
}
