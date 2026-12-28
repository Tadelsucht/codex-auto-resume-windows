"""The setup window keeps receiving results while hidden and restores itself independently of its owner."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_worker_delivery_and_restoration_precede_the_visibility_check(self):
        source = (ROOT / "car-installer/src/live.rs").read_text(encoding="utf-8")
        step = source.split("fn step(&mut self)", 1)[1].split("pub fn present", 1)[0]
        delivery = step.index("self.session.turn(n, &self.receive)")
        follow = step.index("self.follow.tick(n, now)")
        self.assertLess(delivery, follow)
        self.assertLess(follow, step.index("if s.window.closed"))
        self.assertLess(follow, step.index("if self.native.handle.seen()"))
        self.assertIn("self.restore(&s.window, !n.handle.is_shown())", source)
        self.assertIn("n.handle.show(Show::Beside)", source)
        self.assertIn("self.session.after_draw(&mut self.receive, result)", source)
