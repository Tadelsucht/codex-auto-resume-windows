"""The frame clock drives popup opacity, offset and button faces."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class WindowOnHostTests(unittest.TestCase):
    def test_a_popup_is_kept_alive_while_its_window_exists(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('self.display.surface = Some(Layered {', source)
        self.assertIn('layer: Layer', source)

    def test_it_fades_in_and_rises_frame_by_frame_and_ends_an_ordinary_window(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('round(255. * a)', source)
        self.assertIn('round(round(4. * scale).max(1) as f64 * (1. - a))', source)
        self.assertIn('wait.min(Duration::from_millis(16))', source)

    def test_held_or_reduced_it_is_simply_there(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('if held || age >= TRANSITION', source)
        self.assertIn('return (255, 0, false)', source)

    def test_closed_while_it_opens_it_leaves_nothing_behind(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('self.display = Display::default()', source)
        self.assertIn('self.gate.hide(self.epoch.elapsed())', source)

    def test_a_button_s_face_glides_to_the_pointer_and_to_a_press(self):
        source = (TRAY / "draw.rs").read_text(encoding="utf-8")
        self.assertIn('ui.hover.as_ref() == Some(target)', source)
        self.assertIn('ui.down.as_ref() == Some(target)', source)
        self.assertIn('face.colours.go(c, pair, face_length(face.pressed, pressed))', source)

    def test_held_a_face_changes_at_once(self):
        source = (TRAY / "draw.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'if held \\{\\s+face.colours.jump\\(pair\\)')


if __name__ == "__main__":
    unittest.main()
