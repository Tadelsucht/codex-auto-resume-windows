"""Check the native color table and clock wiring. car-ui exercises the rendered frames."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from codex_auto_resume.brand import days as brand_days  # noqa: E402

CRATES = ROOT / "src/rust/crates"


class PillHintSourceTests(unittest.TestCase):
    def test_the_hint_follows_the_windows_clock_and_moves_the_pill_in_its_slot(self):
        scene = (CRATES / "car-window/src/app/scene.rs").read_text(encoding="utf-8")
        self.assertIn("p.0.follow(&s.clock, theme, self.egg_day)", scene)
        measure = (CRATES / "car-window/src/app/measure.rs").read_text(encoding="utf-8")
        self.assertIn("egg_day: None", measure)
        pill = (CRATES / "car-ui/src/controls/pill.rs").read_text(encoding="utf-8")
        self.assertIn("self.paint_ring(", pill)
        self.assertIn("self.nudge(", pill)

    def test_every_native_ring_matches_the_reference_palette(self):
        source = (CRATES / "car-brand/src/tables_gen.rs").read_text(encoding="utf-8")
        table = source.split("pub static DAY_RINGS:", 1)[1].split(";", 1)[0]
        pairs = re.findall(r'"([a-z_]+)", D::S\("(#[0-9a-fA-F]{6})"', table)
        self.assertEqual(len(pairs), 5)
        self.assertEqual(dict(pairs), brand_days.DAY_RINGS)


if __name__ == "__main__":
    unittest.main()
