//! What a page asks the shell to run in the setup window, over this one (InstallUpdate, InstallPick).
use crate::bootstrap::Hearing;
use car_installer::{Edition, Flow, look};
use std::path::Path;

/// The run itself, on that window's worker. It answers the code the window ends on.
type Work = Box<dyn FnOnce(&dyn Hearing) -> i32 + Send>;
pub struct Setup {
    pub(crate) flow: Flow,
    pub(crate) work: Work,
}
impl Setup {
    /// `edition` is the one asked for: a pick's, or none for the update of the one that is here.
    pub(crate) fn new(
        root: &Path,
        version: &str,
        edition: Option<Edition>,
        work: impl FnOnce(&dyn Hearing) -> i32 + Send + 'static,
    ) -> Self {
        let kept = || look::edition(&root.join("app"));
        let facts = look::installed(root, edition.unwrap_or_else(kept), version.into());
        Self {
            flow: Flow::update(facts, edition.is_some()),
            work: Box::new(work),
        }
    }
}

/// How that window closed.
#[derive(Default)]
pub struct Ended {
    /// The run's code, or nothing where the window closed before it: the bootstrap may still be at work.
    pub code: Option<i32>,
    /// The new version's Dashboard is this one's to open.
    pub dashboard: bool,
    pub log: String,
    /// Closed for another installation, which this window answers now: nothing more is said or opened here.
    pub taken: bool,
}

use super::{Book, Data, Key, Message, ResultOf};

impl Book {
    pub fn dirty(&self) -> bool {
        self.pages.values().any(|p| p.dirty())
    }

    pub(super) fn offer_setup(&mut self, owner: Key, key: Key, setup: Setup, d: &Data) {
        let locale = d
            .words
            .as_ref()
            .and_then(|w| w.language.as_str())
            .unwrap_or("en");
        let first = self
            .pages
            .iter()
            .filter(|(_, page)| page.dirty())
            .map(|(&name, page)| {
                let tab = page.draft_tab();
                let name = tab.as_ref().map_or(name, |t| t.0);
                let tabs = crate::pages::STANDARD;
                let rank = tabs
                    .iter()
                    .position(|p| p.name == name)
                    .unwrap_or(tabs.len());
                let title = tabs.get(rank).map_or("diag.tools", |p| p.tab);
                (rank, tab.map_or_else(|| d.word(locale, title), |t| t.1))
            })
            .min_by_key(|p| p.0);
        if let Some((_, page)) = first {
            self.deliver(owner, Message::Answered(key, ResultOf::Unsaved(page)), d)
        } else {
            self.setup = Some((owner, key, setup));
        }
    }
}
