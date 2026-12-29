"""Preserve tab rings across keyboard navigation and hide them on mouse and popup presses."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_owner_observes_input_before_dispatch(self):
        source = (ROOT / "car-window/src/app.rs").read_text(encoding="utf-8")
        self.assertLess(source.index("floating::outside_scene("), source.index("surface.route_with_menu("))
        floating = (ROOT / "car-window/src/app/floating.rs").read_text(encoding="utf-8")
        self.assertIn("car_ui::controls::touch::cues(tree, clock, event)", floating)
        tab = (ROOT / "car-ui/src/controls/tab.rs").read_text(encoding="utf-8")
        self.assertIn("ring(with, &self.touch, face, Corner::Control)", tab)
