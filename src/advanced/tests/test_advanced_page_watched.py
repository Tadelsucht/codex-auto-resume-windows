from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_setup_cards_when_standing(self):
        source = (WINDOW / "work.rs").read_text(encoding="utf-8")
        self.assertIn('if !standing(m) {', source)
        self.assertIn('"reset_credit" | "reset_message" => self.reset_card(v, p)', source)
        self.assertIn('"keep_going" => self.keep_card(v, p)', source)
        self.assertIn('"prompt_queue" if c.cards.contains_key("advanced-prompts")', source)


if __name__ == "__main__":
    unittest.main()
