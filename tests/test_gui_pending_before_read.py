"""The empty line before and after a dashboard answer. See pending/tests.rs and overview/tests.rs."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_waiting_precedes_an_empty_or_populated_reply(self):
        source = (ROOT / "src/rust/crates/car-ui/src/list/empty.rs").read_text(encoding="utf-8")
        self.assertIn('(waiting || self.rows.is_empty()).then(|| Empty {', source)
        self.assertIn('if waiting { loading } else { message }', source)
        source = (ROOT / "src/rust/crates/car-window/src/actions/table.rs").read_text(encoding="utf-8")
        self.assertIn('let loading = v.word("status.loading");', source)
        self.assertIn('next = l.empty(empty, &loading);', source)
        self.assertIn('v.tree.show(e, next.is_some());', source)

    def test_the_three_views_keep_their_distinct_empty_labels(self):
        source = (ROOT / "src/rust/crates/car-window/src/pending.rs").read_text(encoding="utf-8")
        self.assertIn('"pending.empty"', source)
        source = (ROOT / "src/rust/crates/car-window/src/history.rs").read_text(encoding="utf-8")
        self.assertIn('"history.empty"', source)
        source = (ROOT / "src/rust/crates/car-window/src/overview/model.rs").read_text(encoding="utf-8")
        self.assertIn('w.s("status.loading")', source)
        self.assertIn('if let Part::Got(history) = &dash.history {', source)
        self.assertIn('model.empty = w.s("history.empty");', source)
