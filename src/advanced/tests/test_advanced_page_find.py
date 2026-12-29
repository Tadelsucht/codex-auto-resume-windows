from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_only_a_chosen_row_can_be_used(self):
        source = (WINDOW / "find.rs").read_text(encoding="utf-8")
        self.assertIn('twice = l.double(pos, *at).is_some();', source)
        self.assertIn('d.default = d.accept.filter(|_| self.chosen.is_some());', source)
        self.assertIn('if twice && self.chosen.is_some()', source)
        self.assertIn('c.w("find.failed")', source)
        self.assertIn('empty: c.w("find.none")', source)

    def test_the_reset_picker_uses_the_current_request(self):
        source = (WINDOW / "page.rs").read_text(encoding="utf-8")
        self.assertIn('self.finding.take().as_ref() == Some(&self.c.open) && !self.hidden', source)
        self.assertIn('out.push(sheet.ask(&self.c, "reset.find"))', source)
        self.assertIn('self.draft.find = Some(sheet)', source)


if __name__ == "__main__":
    unittest.main()
