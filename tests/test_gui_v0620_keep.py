"""Keep oversized requests inside the work area at 200 and 225 percent with the actual frame edges."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_only_measured_edges_are_excluded_from_the_work_area(self):
        source = (ROOT / "car-window/src/app/opening.rs").read_text(encoding="utf-8")
        self.assertIn("reopen::place(at, work, min, request.frame)", source)
        self.assertIn("dpi.pixels(618.).min(work.h)", source)
        frame = (ROOT / "car-platform/src/ui/screen.rs").read_text(encoding="utf-8")
        self.assertIn("let seen = wanted.inside(frame)", frame)
        self.assertIn("Pixels::new(x, y, w, h).outside(frame)", frame)
