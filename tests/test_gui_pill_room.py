"""Tabs shrink together only as needed and the visible version moves to the header when the row is full."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_the_strip_uses_the_full_padding_first_and_the_same_minimum_for_each_tab(self):
        source = (ROOT / "car-window/src/header.rs").read_text(encoding="utf-8")
        self.assertIn("for pad in (px(PAD_LEAST)..=px(PAD)).rev()", source)
        self.assertIn("tab.set_pad(dpi.dips(pad))", source)
        self.assertIn("fit(&mut strip, pw + px(12.))", source)
        tabs = (ROOT / "car-ui/src/controls/tab.rs").read_text(encoding="utf-8")
        for line in ("pub const PAD: f32 = 18.0;", "pub const PAD_LEAST: f32 = 9.0;", "const PAD_DOWN: f32 = 8.0;"):
            self.assertIn(line, tabs)
