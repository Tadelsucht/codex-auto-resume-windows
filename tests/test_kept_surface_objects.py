"""Failed presentation releases the slot and closing the layer disconnects its providers."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class KeptObjectTests(unittest.TestCase):
    def test_a_card_that_could_not_be_shown_leaves_nothing_in_the_stack(self):
        source = (TRAY / "cards.rs").read_text(encoding="utf-8")
        self.assertIn('slots.retain_mut(|s|', source)
        self.assertRegex(source, 's.complete\\(false, &mut post\\);\\s+return false;')

    def test_a_window_a_screen_reader_asked_about_is_let_go_once_it_is_destroyed(self):
        source = (CRATES / "car-platform/src/ui/tray/layer.rs").read_text(encoding="utf-8")
        self.assertRegex(source, '(?s)impl Drop for Layer.*?a.close\\(\\).*?DestroyWindow\\(s.hwnd\\)')
        access = (CRATES / "car-platform/src/ui/access.rs").read_text(encoding="utf-8")
        self.assertIn("UiaDisconnectProvider(&provider)", access)
        self.assertIn("self.shared.window.take()", access)
        self.assertIn("self.shared.made.take()", access)


if __name__ == "__main__":
    unittest.main()
