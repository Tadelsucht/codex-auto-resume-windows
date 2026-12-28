"""The opening dimensions and the two README canvases agree with the native window."""

import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
OPENING = (1000, 618)


class NamesOfTheHeightTests(unittest.TestCase):
    def test_what_names_the_windows_height_says_618_and_the_readme_canvas_927(self):
        window = ROOT / "src/rust/crates/car-window/src"
        opening = (window / "app/opening.rs").read_text(encoding="utf-8")
        self.assertIn("let size = (wide(1000.), dpi.pixels(618.).min(work.h));", opening)
        cards = (window / "overview/cards.rs").read_text(encoding="utf-8")
        self.assertIn("comfort: 24.", cards)
        shots = re.search(r"^OPENING_HEIGHT = (\d+)$", (ROOT / "scripts" / "build" / "make_screenshots.py").read_text(encoding="utf-8"),
                          re.M)
        self.assertEqual(int(shots.group(1)), OPENING[1])
        for name in ("readme-en.json", "readme-ko.json"):
            with self.subTest(name):
                plan = json.loads((ROOT / "scripts" / "build" / "motion" / name).read_text(encoding="utf-8"))
                self.assertEqual(plan["canvas"]["size"], [round(OPENING[0] * 1.5), round(OPENING[1] * 1.5)])
        self.assertEqual(round(OPENING[1] * 1.5), 927)


if __name__ == "__main__":
    unittest.main()
