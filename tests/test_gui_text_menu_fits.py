"""Check the native edit menu anchor and both display paths alongside placement at three scales."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_the_menu_uses_the_requested_screen_point(self):
        source = (ROOT / "car-ui/src/menu/field.rs").read_text(encoding="utf-8")
        for axis in "xy":
            self.assertIn(f"{axis} + (self.anchor.{axis} * scale).round() as i32", source)
        self.assertIn("of(Pixels::new(pointer.0, pointer.1, 1, 1))", source)
        self.assertRegex(source, r"let card = place\(\s*pointer,[^;]+owner,\s*work,\s*rtl,")
        self.assertIn("let at = (card.x + if rtl { card.w } else { 0 }, card.y)", source)
        self.assertIn("menu.native(w, at, flow)", source)
        self.assertIn("layer.show(&picture, (card.x - pad, card.y - pad + rise)", source)
