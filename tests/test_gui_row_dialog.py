"""Only a displayed window accepts a bounded row request and Pending checks its identity and eligibility."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_the_first_draw_precedes_accepting_bounded_requests(self):
        source = (ROOT / "car-window/src/app.rs").read_text(encoding="utf-8")
        accept = source.index("window.open_to_others(updates.accepts())")
        self.assertLess(source.index("show(&window, &request, behind);"), accept)
        self.assertLess(source.index("Shown::Yes =>"), accept)
        self.assertLess(source.index("window.drawn();"), accept)
        peer = (ROOT / "car-platform/src/ui/peer.rs").read_text(encoding="utf-8")
        self.assertIn("const LONGEST: usize = 512;", peer)
        self.assertIn("length > LONGEST || !length.is_multiple_of(2)", peer)
        pending = (ROOT / "car-window/src/pending.rs").read_text(encoding="utf-8")
        self.assertIn("self.request.take().filter(|s| crate::reopen::row(s))", pending)
        self.assertIn("a.offered(Some(m), false, d.now)", pending)
