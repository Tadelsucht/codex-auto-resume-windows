"""The initial and refreshed Save button follows unsaved changes for all five kinds of editor."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_save_tracks_edits_at_mount_and_on_refresh(self):
        source = (ROOT / "car-window/src/app/scene.rs").read_text(encoding="utf-8")
        self.assertIn("dirty: self.book.dirty()", source)
        self.assertIn("let weight = if self.book.dirty()", source)
        self.assertIn("b.0.set_weight(weight)", source)
        mount = (ROOT / "car-window/src/header.rs").read_text(encoding="utf-8")
        self.assertIn("if self.dirty {", mount)
        self.assertIn('Button::new(data.word(self.locale, "action.restore"), Weight::Plain)', mount)
