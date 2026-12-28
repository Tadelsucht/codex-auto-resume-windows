"""Window geometry uses the brand outline and profile compared with the tag in ShapeDiff.test_the_corner."""
from pathlib import Path
import unittest

from codex_auto_resume.brand import shape

CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"
UI = CRATES / "car-ui/src"
BRAND = CRATES / "car-brand/src"


class ParityTests(unittest.TestCase):
    def test_every_outline_is_shapes_to_a_thousandth(self):
        # The numeric comparisons run in ShapeDiff. Verify the renderer feeds that same function unrounded inputs.
        drawing = (UI / "paint/shape.rs").read_text(encoding="utf-8")
        self.assertIn("let [left, top] = [rect.x, rect.y].map(f64::from)", drawing)
        self.assertIn("(left + f64::from(rect.w), top + f64::from(rect.h))", drawing)
        self.assertIn("shape::outline([left,top,right,bottom],f64::from(radius),smoothing,&ORDER,)",
                      "".join(drawing.split()))
        for kind in ("Segment::Bezier", "Segment::Arc", "Segment::Point"):
            self.assertIn(kind, drawing)

    def test_soft_rounded_is_the_squircle_and_classic_and_plain_the_circle(self):
        theme = (UI / "theme.rs").read_text(encoding="utf-8")
        shaped = theme.split("fn shaped(", 1)[1].split("\n    }", 1)[0]
        self.assertRegex(shaped, r"if self.is_contrast\(\) \{\s+Design::Soft.name\(\)\s+} else \{\s+self.design.name\(\)")
        self.assertIn("Corner::Round => return side / 2.0", theme)
        self.assertIn(".min(side / 2.0)", theme)
        brand = (BRAND / "shape.rs").read_text(encoding="utf-8")
        self.assertIn("if found.radius * 2.0 <= 1.0", brand)
        drawing = (UI / "paint/shape.rs").read_text(encoding="utf-8")
        self.assertIn("if segments.is_empty()", drawing)
        self.assertIn("pieces: [(right, top), (right, bottom), (left, bottom)]", drawing)

    def test_the_profiles_are_shapes(self):
        drawing = (UI / "paint/shape.rs").read_text(encoding="utf-8")
        self.assertIn("shape::profile(radius, smoothing, half.0.min(half.1))", drawing)
        chrome = (UI / "chrome.rs").read_text(encoding="utf-8")
        self.assertIn("car_brand::shape::profile(radius, self.smoothing, side)", chrome)


class SourceTests(unittest.TestCase):
    def test_soft_rounded_keeps_its_signature_and_draws_the_shape(self):
        chrome = (UI / "chrome.rs").read_text(encoding="utf-8")
        self.assertIn("shape::outline(rect, radius, self.smoothing)", chrome)
        self.assertIn("use crate::paint::shape::outline;", (UI / "controls/mod.rs").read_text(encoding="utf-8"))

    def test_the_day_scene_cuts_its_outer_corners_from_the_shape(self):
        days = (UI / "days.rs").read_text(encoding="utf-8")
        self.assertIn("paint::{Skin, shape::outline}", days)
        self.assertIn(".geometry(&outline(r, radius, paint.skin.theme().smoothing()))", days)
        self.assertIn("p.within(&clip,", days)
        self.assertIn("rtl: flipped", days)

    def test_the_shape_is_a_control_source_and_reads_the_generated_smoothing(self):
        theme = (UI / "theme.rs").read_text(encoding="utf-8")
        self.assertIn("shape::design_smoothing(self.shaped())", theme)
        brand = (BRAND / "shape.rs").read_text(encoding="utf-8")
        self.assertIn("DESIGN_SMOOTHING.at(design).f()", brand)
        tables = (BRAND / "tables_gen.rs").read_text(encoding="utf-8")
        values = tables.split("pub static DESIGN_SMOOTHING:", 1)[1].split(";", 1)[0]
        for design, amount in (("soft", 0.6), ("classic", 0.0), ("plain", 0.0)):
            self.assertEqual(shape.design_smoothing(design), amount)
            self.assertIn(f'("{design}", D::N(Num::F({amount})))', values)


if __name__ == "__main__":
    unittest.main()
