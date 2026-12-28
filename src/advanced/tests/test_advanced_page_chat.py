from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_the_card_has_an_open_action(self):
        source = (WINDOW / "frame.rs").read_text(encoding="utf-8")
        self.assertIn('crate::keep_on::button(v, panel, "chat.open", &c.w("chat.open"), true)', source)

    def test_only_an_armed_page_can_be_opened(self):
        source = (WINDOW / "work.rs").read_text(encoding="utf-8")
        self.assertIn('k == "chat.open" && self.c.open == "codex_chat" && crate::chat::armed(&self.c)', source)
        self.assertIn('Effect::Show("chat")', source)


if __name__ == "__main__":
    unittest.main()
