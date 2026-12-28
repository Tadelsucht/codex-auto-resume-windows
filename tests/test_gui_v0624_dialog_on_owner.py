"""Test visible dialog placement on all work edges and require a held owner for every native modal."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_position_uses_visible_frames_at_first_show(self):
        source = (ROOT / "car-platform/src/ui/window/modal.rs").read_text(encoding="utf-8")
        new = source.split("impl Modal {", 1)[1].split("pub fn prepare(", 1)[0]
        self.assertIn("owner, holds: true", new)
        self.assertLess(new.index("a modal dialog needs a held owner"), new.index("Window::new("))
        self.assertIn("centred(owner.visible_frame(), work, (seen.w, seen.h))", new)
        prepare = source.split("pub fn prepare(", 1)[1].split("pub fn fade(", 1)[0]
        self.assertIn("owner.visible().then(|| owner.visible_frame())", prepare)
        self.assertIn("screen::of_window(owner.handle())", prepare)
        for where in (new, prepare):
            for axis in ("x", "y"):
                self.assertIn(f"at.{axis} + full.{axis} - seen.{axis}", where)
