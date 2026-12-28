"""Reviewer's proof for v0.6.19-beta.2 (issue #50): the Pending note's order in the native Pending page.

Fails on cf2984b6a. Once a row has any usage_check in the last day (control/records.py usage_checks_shown), the note
under Pending shows that old reading INSTEAD of whatever a person's action on that row just said: Retry now's "The
watcher is not running, so usage was not checked" (the issue #50 reply promises "if the watcher is not running, it says
so"), "Postponed until ...", "It may continue now", Cancel all's and Rescan's counts (BulkNote) and once-words' note -
for 24 hours. A second Retry now's "Checking usage now" is hidden behind the first click's reading too.
"""
from __future__ import annotations

from pathlib import Path
import unittest

WINDOW = Path(__file__).resolve().parents[1] / "src/rust/crates/car-window/src"


class NoteOrderTests(unittest.TestCase):
    def test_an_action_just_taken_on_the_row_is_said_before_an_older_usage_reading(self):
        pending = (WINDOW / "pending.rs").read_text(encoding="utf-8")
        note = pending.split("let note = if let Some(demo)", 1)[1].split('v.nodes.id("pending.note")', 1)[0]
        self.assertIn(".note(&w, self.list.selected.as_deref(), list.rows())", note)
        self.assertIn("v.tree.change::<Label>(id, |l| l.set_text(&note))", pending)
        actions = (WINDOW / "actions.rs").read_text(encoding="utf-8")
        reply = actions.split("pub fn note(", 1)[1].split("\n    }", 1)[0]
        self.assertIn("n.id.is_none() || n.id.as_deref() == chosen", reply)
        self.assertIn(".map_or_else(String::new, |n| n.words(w))", reply)
        self.assertNotRegex(note + reply, r"usage_check|checked_text")
        explain = (WINDOW / "pending/explain.rs").read_text(encoding="utf-8")
        self.assertIn('object(r, "usage_check")', explain)
        self.assertIn("usage_check(w, c)", explain)


if __name__ == "__main__":
    unittest.main()
