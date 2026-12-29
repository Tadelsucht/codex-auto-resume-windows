"""Keep the common rounded control lift and answer-driven colours alongside the native bitmap checks."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_palette_and_depth_follow_the_shared_controls(self):
        source = (ROOT / "car-window/src/statistics/chart.rs").read_text(encoding="utf-8")
        self.assertIn("depth: Some(Recipe::Control)", source)
        self.assertEqual(source.count("corner: Corner::Round"), 2)
        self.assertIn("p.skin.colour(b.colour)", source)
        self.assertIn("label(&b.label).paint", source)
        page = (ROOT / "car-window/src/statistics.rs").read_text(encoding="utf-8")
        self.assertIn('object(stats, "outcome_groups")', page)
        for code in ("no_progress", "handed_over", "cancelled", "exhausted"):
            self.assertNotIn(f'"{code}"', source + page)
