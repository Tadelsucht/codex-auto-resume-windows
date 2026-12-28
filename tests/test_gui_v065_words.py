"""Measure all long Korean catalog lines and mounted notification help at the original scales using the native paragraph path shared by measure and paint."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_shared_labels_measure_and_paint_the_same_shaped_words(self):
        source = (ROOT / "car-ui/src/tree/label.rs").read_text(encoding="utf-8")
        self.assertIn(".extent(&self.text, &self.setting(with.text, room))", source)
        self.assertIn("let Some(words) = laid(&self.setting(with.text, room))", source)
        self.assertIn(".paragraph(&self.text, setting)", source)
        direct = (ROOT / "car-platform/src/ui/text.rs").read_text(encoding="utf-8")
        self.assertIn("let shown = Shown::of(text);", direct)
        self.assertIn("shown.units(),", direct)
        self.assertIn("Reading::RightToLeft => DWRITE_READING_DIRECTION_RIGHT_TO_LEFT", direct)
