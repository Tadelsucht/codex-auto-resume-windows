"""Dashboard dimensions and mounted controls."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SourceTests(unittest.TestCase):
    def test_opening_size_and_hero_match_the_design(self):
        source = (ROOT / "src/rust/crates/car-window/src/app/opening.rs").read_text(encoding="utf-8")
        self.assertIn('let size = (wide(1000.), dpi.pixels(618.).min(work.h));', source)
        source = (ROOT / "src/rust/crates/car-window/src/header.rs").read_text(encoding="utf-8")
        self.assertIn('Pixels::new(px(14.), px(12.), room.width - 2 * px(14.), px(76.))', source)

    def test_the_pill_follows_the_current_day(self):
        source = (ROOT / "src/rust/crates/car-window/src/header.rs").read_text(encoding="utf-8")
        self.assertIn('pill.follow(self.clock, self.theme, self.theme.day());', source)
