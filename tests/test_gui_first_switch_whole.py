"""Verify a single presentation after the page and compatibility reply settle and repaint all changed pixels."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_switch_and_report_are_laid_out_before_the_only_paint(self):
        source = (ROOT / "car-window/src/app.rs").read_text(encoding="utf-8")
        turn = source.split("Action::Page(name) =>", 1)[1]
        self.assertLess(turn.index("data.show(name, ms)"), turn.index("surface.rebuild("))
        self.assertLess(turn.index("surface.rebuild("), turn.index("surface.contents("))
        self.assertLess(turn.index("surface.contents("), turn.index("surface.paint("))
        self.assertEqual(turn.count("surface.paint("), 1)
        scene = (ROOT / "car-window/src/app/scene.rs").read_text(encoding="utf-8")
        update = scene.split("pub(super) fn contents(", 1)[1].split("pub(super) fn paint(", 1)[0]
        self.assertLess(update.index("self.book.update("), update.index("shell.tree.arrange_slots("))
        self.assertEqual(update.count("arrange_slots("), 1)
        self.assertNotIn("canvas.draw(", update)
        draw = scene.split("pub(super) fn draw(", 1)[1]
        self.assertEqual(draw.count("canvas.draw("), 1)
        self.assertLess(draw.index("p.fill(area, ground)"), draw.index("tree.paint(&paint, area)"))
