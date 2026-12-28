"""A waiting Dashboard holds input until the replacement presents its first frame or exits."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_only_an_uncloaked_child_can_finish_the_handoff_early(self):
        source = (ROOT / "car-window/src/app/replacement.rs").read_text(encoding="utf-8")
        self.assertIn("pid == self.child.id()", source)
        self.assertIn("found.is_some_and(|(w, _)| peer::held_off(w))", source)
        self.assertIn("reopen::await_frame(", source)
        peer = (ROOT / "car-platform/src/ui/peer.rs").read_text(encoding="utf-8")
        self.assertIn("& DWM_CLOAKED_APP != 0", peer)
        self.assertIn("DWMWA_CLOAKED,", peer)
        self.assertIn("if asked.is_ok() { why } else { 0 }", peer)
        app = (ROOT / "car-window/src/app.rs").read_text(encoding="utf-8")
        launch = app.split("handoff = Some(next);", 1)[1].split("return Ok(None)", 1)[0]
        self.assertIn("hold = Some(window.hold_input())", launch)
        self.assertIn("state.borrow_mut().at_work()", launch)
        self.assertIn("window.set_cursor(pointer)", launch)
        self.assertIn("reopen::Handoff::Close => return Ok(Some(0))", app)
