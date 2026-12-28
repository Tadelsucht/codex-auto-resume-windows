"""The tray passes the day and its clock to the shared scene renderer.

car-tray/src/scene.rs checks the glow and opaque circles. DaysDiff compares every shape
from car-brand to the reference, including the two scenes at 1,234 ms.
"""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class PopupSceneOnHostTests(unittest.TestCase):
    def test_no_light_is_a_flat_disc(self):
        scene = (CRATES / "car-tray" / "src" / "scene.rs").read_text(encoding="utf-8")
        draw = scene.split("pub fn draw_at(", 1)[1].split("\n}", 1)[0]
        self.assertIn('let look = text(item, "scene")', draw)
        self.assertIn('shown: flag(item, "scene_shown")', draw)
        self.assertIn(".draw(paint, look, ms, r, radius)", draw)

    def test_the_host_s_scene_is_brand_s(self):
        days = (CRATES / "car-ui" / "src" / "days.rs").read_text(encoding="utf-8")
        self.assertIn("scene_frame,", days.split("use car_brand::days::{", 1)[1].split("};", 1)[0])
        self.assertIn("self.render(paint, &Frame::new(look, ms, self.shown)", days)
        self.assertRegex(days, r"scene: if shown \{\s*scene_frame\(look, ms\)")


if __name__ == "__main__":
    unittest.main()
