//! Discovery by name only. B6's split listing matches only *_*.jsonl and
//! skips unreadable folders. Here a missed folder would mean a missed failure.
use super::*;
use crate::documented::Scope;
use std::collections::BTreeMap;
use std::time::SystemTime;

const PAGE: usize = 20;
const MAX_ENTRIES: usize = 100_000;
const MAX_THREADS: usize = 4096;
const MAX_RESULTS: usize = 4096;

type File = (SystemTime, String);

fn visit(
    dir: &Path,
    depth: usize,
    left: &mut usize,
    each: &mut impl FnMut(File, bool) -> Result<()>,
) -> Result<()> {
    use std::os::windows::fs::MetadataExt;
    // DirEntry supplies the same metadata as the existing sessions walk.
    // Reject reparse points (including junctions) before descending.
    if depth > 16 || std::fs::symlink_metadata(dir)?.file_attributes() & 0x400 != 0 {
        return Err(Error::unavailable());
    }
    for entry in std::fs::read_dir(dir)? {
        *left = left.checked_sub(1).ok_or(Error::unavailable())?;
        let entry = entry?;
        let meta = entry.metadata()?;
        if meta.file_attributes() & 0x400 != 0 {
            return Err(Error::unavailable());
        }
        if meta.is_dir() {
            visit(&entry.path(), depth + 1, left, each)?;
            continue;
        }
        let name = entry.file_name();
        let name = name.to_string_lossy();
        let Some(stem) = name.strip_suffix(".jsonl") else {
            continue;
        };
        if !meta.is_file() {
            return Err(Error::unavailable());
        }
        let Some(id) = stem
            .get(stem.len().saturating_sub(36)..)
            .filter(|s| is_uuid(s))
        else {
            if stem.starts_with("rollout-") {
                return Err(Error::unavailable());
            }
            continue;
        };
        let prefix = &stem[..stem.len() - id.len()];
        if !prefix.is_empty() && !prefix.ends_with(['-', '_']) {
            continue;
        }
        let split = prefix
            .strip_suffix('_')
            .and_then(|first| first.get(first.len().saturating_sub(36)..))
            .is_some_and(|owner| rollout::continued_id(owner, &name).is_some());
        each((meta.modified()?, id.to_owned()), split)?;
    }
    Ok(())
}

impl LocalSource {
    fn session_names(&self, each: &mut impl FnMut(File, bool) -> Result<()>) -> Result<()> {
        let mut left = MAX_ENTRIES;
        visit(&Path::new(&self.home).join("sessions"), 0, &mut left, each)
    }

    pub(super) fn has_sessions(&self) -> bool {
        let mut any = false;
        self.session_names(&mut |_, _| {
            any = true;
            Ok(())
        })
        .is_ok()
            && any
    }
}

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub(super) enum Purpose {
    Failures,
    Report,
    Passed,
    Remember,
    Check,
    Newest,
    Stalled,
    Changes,
    Offsets,
    Conversations,
    Running,
    Queued,
}

impl Purpose {
    fn kind(self) -> &'static str {
        match self {
            Self::Queued => "queue",
            Self::Conversations => "state",
            _ => "history",
        }
    }
    fn combines(self) -> bool {
        matches!(
            self,
            Self::Failures
                | Self::Report
                | Self::Passed
                | Self::Remember
                | Self::Check
                | Self::Stalled
        )
    }
}

#[derive(Default)]
struct Round {
    start: f64,
    files: Vec<File>,
    at: usize,
    incomplete: bool,
    // Only the small, normalized answers (ids, classifications, times and counts).
    answers: Vec<Map>,
    seen: i64,
    unchecked: i64,
}

#[derive(Default)]
pub(super) struct Rounds(Mutex<BTreeMap<Purpose, Round>>);
impl Rounds {
    fn lock(&self) -> std::sync::MutexGuard<'_, BTreeMap<Purpose, Round>> {
        self.0
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
    }
    pub(super) fn reset(&self, kind: &str) {
        self.lock().retain(|purpose, _| purpose.kind() != kind);
    }
}

enum Since<'a> {
    At(&'a Value),
    Seconds(f64),
    Boot(&'a Value),
    Recent(&'a Value, &'a Value),
}

pub(super) struct Window<'a> {
    purpose: Purpose,
    since: Since<'a>,
    own: &'a [String],
    page: std::cell::RefCell<Option<Round>>,
}
impl<'a> Window<'a> {
    pub(super) fn new(purpose: Purpose, since: &'a Value) -> Self {
        Self {
            purpose,
            since: Since::At(since),
            own: &[],
            page: Default::default(),
        }
    }

    fn files(&self, source: &LocalSource) -> Result<(f64, Vec<File>)> {
        let start = match self.since {
            Since::At(value) => pyval::minus(value, &Value::from(0))?,
            Since::Seconds(s) => s,
            Since::Boot(s) => pyval::minus(s, &Value::Float(states::BOOT_MARGIN))?,
            Since::Recent(now, recent) => pyval::minus(now, recent)?,
        };
        if !start.is_finite() || self.own.len() > MAX_THREADS {
            return Err(Error::unavailable());
        }
        let mut names = BTreeMap::new();
        for id in self.own.iter().filter(|id| is_uuid(id)) {
            names.insert(id.clone(), SystemTime::UNIX_EPOCH);
        }
        source.session_names(&mut |(modified, id), split| {
            let time = modified
                .duration_since(SystemTime::UNIX_EPOCH)
                .map_err(|_| Error::unavailable())?;
            if time.as_secs_f64() >= start || names.contains_key(&id) {
                if split {
                    return Err(Error::unavailable());
                }
                let at = names.entry(id).or_insert(modified);
                *at = (*at).max(modified);
                if names.len() > MAX_THREADS {
                    return Err(Error::unavailable());
                }
            }
            Ok(())
        })?;
        let mut files: Vec<_> = names.into_iter().map(|(id, time)| (time, id)).collect();
        files.sort_unstable_by(|a, b| b.cmp(a));
        Ok((start, files))
    }

    pub(super) fn open(
        &self,
        source: &LocalSource,
        tables: impl FnOnce(&Scope) -> Result<Connection>,
        rounds: &Rounds,
    ) -> Result<Connection> {
        let mut round = rounds.lock().remove(&self.purpose).unwrap_or_default();
        let (start, files) = self
            .files(source)
            .map_err(|_| LocalSource::unsupported(self.purpose.kind()))?;
        if start < round.start {
            // Prior pages did not ask about the beginning of the wider interval.
            round = Round::default();
        }
        if files.is_empty() {
            return Err(LocalSource::unsupported(self.purpose.kind()));
        }
        if round.files != files {
            // Never ask a previous window's ids outside the current one.
            // Where new writes only move the front, still visit the tail.
            let current: BTreeSet<_> = files.iter().map(|(_, id)| id).collect();
            if round.files.is_empty() || round.files.iter().any(|(_, id)| !current.contains(id)) {
                round = Round {
                    start,
                    files: files.clone(),
                    ..Round::default()
                };
            }
        }
        let end = (round.at + PAGE).min(round.files.len());
        let scope = Scope {
            threads: round.files[round.at..end]
                .iter()
                .map(|(_, id)| id.clone())
                .collect(),
            after: None,
        };
        let Ok(db) = tables(&scope) else {
            rounds.lock().insert(self.purpose, round);
            return Err(Error::unavailable());
        };
        round.at = end;
        if end == round.files.len() && round.files != files {
            // A moving window or a change to an earlier page invalidates the whole answer.
            return Err(Error::unavailable());
        }
        if round.files.len() > PAGE {
            if self.purpose == Purpose::Stalled
                && !sql::columns(&db, "thread_items")?
                    .iter()
                    .any(|name| name == "created_at_ms")
            {
                round.incomplete = true;
            }
            if !self.purpose.combines() || round.incomplete {
                // One current observation is required for power, changes and global ordering.
                if end < round.files.len() {
                    rounds.lock().insert(self.purpose, round);
                }
                return Err(Error::unavailable());
            }
            self.page.replace(Some(round));
        }
        Ok(db)
    }

    pub(super) fn paged(&self) -> bool {
        self.page.borrow().is_some()
    }

    pub(super) fn finish(
        self,
        source: &LocalSource,
        mut answers: Vec<Map>,
        seen: &mut i64,
        unchecked: &mut i64,
    ) -> Result<Vec<Map>> {
        let Some(mut round) = self.page.into_inner() else {
            return Ok(answers);
        };
        if round.answers.len() + answers.len() > MAX_RESULTS {
            return Err(Error::unavailable());
        }
        round.answers.append(&mut answers);
        *seen += round.seen;
        *unchecked += round.unchecked;
        if round.at < round.files.len() {
            round.seen = *seen;
            round.unchecked = *unchecked;
            source
                .fallback
                .as_ref()
                .ok_or(Error::unavailable())?
                .rounds
                .lock()
                .insert(self.purpose, round);
            return Err(Error::unavailable());
        }
        Ok(round.answers)
    }
}

impl LocalSource {
    pub(super) fn activity_db<T>(
        &self,
        purpose: Purpose,
        now: &Value,
        recent: &Value,
        own: &[String],
        body: impl FnOnce(&Connection) -> Result<T>,
    ) -> Result<T> {
        let window = Window {
            purpose,
            since: if matches!(purpose, Purpose::Queued | Purpose::Running) {
                Since::Boot(recent)
            } else {
                Since::Recent(now, recent)
            },
            own,
            page: Default::default(),
        };
        self.with_db(purpose.kind(), About::Window(&window), body)
    }

    pub(super) fn change_db<T>(
        &self,
        start: f64,
        body: impl FnOnce(&Connection) -> Result<T>,
    ) -> Result<T> {
        let window = Window {
            purpose: Purpose::Changes,
            since: Since::Seconds(start),
            own: &[],
            page: Default::default(),
        };
        self.with_db("history", About::Window(&window), body)
    }
}
