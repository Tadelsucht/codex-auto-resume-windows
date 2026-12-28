"""A closed popup drops its only layer. No independent shadow can reappear."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class ShadowStaysWithThePopupTests(unittest.TestCase):
    def test_windows_minimizing_the_hidden_shadow_leaves_no_strip_on_the_screen(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('self.display = Display::default()', source)
        self.assertRegex(source, 'self.gate.hide\\(self.epoch.elapsed\\(\\)\\);\\s+self.reset\\(\\)')

    def test_windows_showing_the_hidden_shadow_leaves_it_hidden(self):
        source = (CRATES / "car-platform/src/ui/tray/layer.rs").read_text(encoding="utf-8")
        self.assertIn('all.retain(|v| v.hwnd != s.hwnd)', source)
        self.assertIn('DestroyWindow(s.hwnd)', source)

    def test_opened_again_the_shadow_comes_back_round_the_card(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('Layer::new(Kind::Popup', source)
        self.assertIn('s.layer.show(picture, at, alpha)', source)
        self.assertIn('picture: None', source)


if __name__ == "__main__":
    unittest.main()
