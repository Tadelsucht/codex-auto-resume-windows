from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_one_stored_switch_and_note_for_both_cards(self):
        source = (WINDOW / "options.rs").read_text(encoding="utf-8")
        self.assertIn('.chain(self.full_email().map(|o| ("full.email", o)))', source)
        self.assertIn('if c.full_email().is_some()', source)
        self.assertIn('c.w("option.full_email_note")', source)


if __name__ == "__main__":
    unittest.main()
