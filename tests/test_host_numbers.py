"""Trace the sampled count to the popup that the native host actually displays.

car-tray pump/tests.rs checks the clock, exact JSON (no managed heap or GC),
integers beyond double precision and continued dispatch after a failed post.
"""
from pathlib import Path
import unittest

TRAY = Path(__file__).resolve().parents[1] / "src/rust/crates/car-tray/src"


class NumbersTests(unittest.TestCase):
    def test_main_starts_it_and_the_popup_counts_where_it_is_shown(self):
        pump = (TRAY / "pump.rs").read_text(encoding="utf-8")
        self.assertIn("const MINUTE: Duration = Duration::from_secs(60);", pump)
        self.assertLess(pump.index("let mut numbers = Instant::now() + MINUTE;"),
                        pump.index("numbers_due(&mut numbers, now, &*ui, |a| actions.post(a))"))
        surfaces = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn("self.views.popup.as_ref().map_or(0, |p| p.openings())", surfaces)
        window = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertRegex(window, r"fn openings\(&self\) -> u64 \{\s*self.gate.count\s*\}")
        gate = (TRAY / "popup/input.rs").read_text(encoding="utf-8")
        self.assertEqual(gate.count("self.count += 1;"), 1)
        self.assertIn("self.visible = true;\n        self.count += 1;", gate.split("pub fn present(")[1])


if __name__ == "__main__":
    unittest.main()
