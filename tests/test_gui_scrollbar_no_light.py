"""The scroll thumb alone omits light. car-ui paint/depth/tests.rs checks both edges."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ScrollLightTests(unittest.TestCase):
    def test_only_the_scroll_thumb_omits_lights(self):
        ui = ROOT / "src/rust/crates/car-ui/src"
        without = []
        for path in ui.rglob("*.rs"):
            if path.name != "tests.rs":
                source = path.read_text(encoding="utf-8")
                without.extend([path] * source.count("lights: false"))
        self.assertEqual(without, [ui / "paint/mod.rs"])
        source = without[0].read_text(encoding="utf-8")
        pill = source.split("fn pill(", 1)[1].split("\n    }", 1)[0]
        self.assertRegex(pill, r"recipe: Recipe::Control,\s*side: Side::Out,\s*lights: false")
        depth = (ui / "paint/depth.rs").read_text(encoding="utf-8")
        self.assertIn("if !lights && (dx < 0.0 || dy < 0.0)", depth)
