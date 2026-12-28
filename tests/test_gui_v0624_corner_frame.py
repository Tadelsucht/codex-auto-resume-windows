"""Native dashboard frame and resize routing."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SourceTests(unittest.TestCase):
    def test_the_custom_frame_alone_suppresses_windows_paint(self):
        source = (ROOT / "src/rust/crates/car-platform/src/ui/window/answer.rs").read_text(encoding="utf-8")
        self.assertIn('WM_NCPAINT | WM_NCUAHDRAWCAPTION | WM_NCUAHDRAWFRAME if ours => DONE,', source)
        self.assertIn('WM_NCACTIVATE if ours => Some(default(window, message, w, LPARAM(-1))),', source)
        self.assertIn('WM_SETTEXT | WM_SETICON if ours => Some(unframed(window, message, w, l)),', source)

    def test_a_new_window_is_cloaked_until_unveiled(self):
        source = (ROOT / "src/rust/crates/car-platform/src/ui/window.rs").read_text(encoding="utf-8")
        self.assertIn('if attribute(handle, DWMWA_CLOAK, 1) {', source)
        self.assertIn('self.inner.veiled.set(true);', source)
        self.assertIn('attribute(self.window.get(), DWMWA_CLOAK, 0);', source)

    def test_the_maximised_caption_restores_and_edges_keep_the_grip(self):
        source = (ROOT / "src/rust/crates/car-platform/src/ui/window/answer.rs").read_text(encoding="utf-8")
        self.assertIn('Button::Maximise if stance(window) == Stance::Maximised => SC_RESTORE,', source)
        self.assertIn('hit(at, size, self.grip(window), &caption)', source)
        source = (ROOT / "src/rust/crates/car-platform/src/ui/frame.rs").read_text(encoding="utf-8")
        self.assertIn('Hit::Button(Button::Maximise) => 9,', source)
        self.assertIn('return Hit::Edge(side);', source)
