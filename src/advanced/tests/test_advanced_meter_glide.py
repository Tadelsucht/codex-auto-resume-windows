from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"
STANDARD = ROOT / "src/rust/crates"


class NativeWindowTests(unittest.TestCase):
    def test_each_meter_glides_from_its_own_previous_share(self):
        source = (WINDOW / "meter.rs").read_text(encoding="utf-8")
        self.assertIn('let key = format!("{}/{k}", get(m, "id"));', source)
        self.assertIn('let old = self.0.borrow_mut().insert(key, left).unwrap_or(left);', source)
        self.assertIn('Glide::at(if left < 0. { left } else { old.max(0.) })', source)
        self.assertIn('share.go(v.clock, left, TRANSITION);', source)
        self.assertIn('width(self.share.value(w.clock), inner * scale, h * scale)', source)

    def test_what_remains_is_shown_and_warns_from_ninety_used(self):
        source = (WINDOW / "meter.rs").read_text(encoding="utf-8")
        self.assertIn('let mut left = -1.;', source)
        self.assertIn('left = (100. - used.min(100.)) as f32;', source)
        self.assertIn('low = used >= 90.;', source)
        self.assertIn('usage_left(used)', source)

    def test_the_last_fraction_is_not_zero(self):
        source = (STANDARD / "car-window/src/display.rs").read_text(encoding="utf-8")
        self.assertIn('100 - used.clamp(0., 100.).floor() as i32', source)

    def test_analytics_keeps_the_last_tenth(self):
        source = (WINDOW / "analytics.rs").read_text(encoding="utf-8")
        self.assertIn('if used >= 100.', source)
        self.assertIn('((100. - used.max(0.)) * 10.).round_ties_even().max(1.) / 10.', source)


if __name__ == "__main__":
    unittest.main()
