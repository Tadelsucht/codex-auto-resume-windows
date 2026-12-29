from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_versioned_and_whole_checks_in_the_question(self):
        source = (WINDOW / "arm.rs").read_text(encoding="utf-8")
        self.assertIn('if grade == "auto_checked"', source)
        self.assertIn('self.w("check.auto_checked_whole")', source)
        self.assertIn('self.fill("check.auto_checked", "version", v)', source)
        self.assertIn('let check = self.check(s);', source)
        self.assertIn('body.push_str(&check)', source)

    def test_grade_above_the_tried_line(self):
        source = (WINDOW / "frame.rs").read_text(encoding="utf-8")
        self.assertIn('let check = c.check(s);', source)
        self.assertIn('let tried_top = if check.is_empty() { 8. } else { 0. };', source)
        self.assertIn('prose(v, head, check, Token::Ink, 8., 4.);', source)


if __name__ == "__main__":
    unittest.main()
