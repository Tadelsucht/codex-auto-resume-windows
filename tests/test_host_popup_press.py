"""Title input stays local to the popup."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class PopupPressOnHostTests(unittest.TestCase):
    def test_seven_presses_of_the_title_start_it_once(self):
        source = (TRAY / "popup/input.rs").read_text(encoding="utf-8")
        self.assertIn('self.presses.press(car_brand::data::Num::I(ms as i64))', source)

    def test_a_press_anywhere_else_is_not_counted(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('text(i, "kind") == "title_press" && contains(rect(i, "rect"), point)', source)

    def test_with_motion_reduced_no_sweep_and_the_sentence_at_once(self):
        source = (TRAY / "popup/input.rs").read_text(encoding="utf-8")
        self.assertIn('self.animated = !held', source)
        self.assertIn('Some(ms + if held { 0 } else { 850 })', source)

    def test_the_sentence_stands_for_its_moment_and_the_state_line_returns(self):
        source = (TRAY / "popup/input.rs").read_text(encoding="utf-8")
        self.assertIn('(start..start + 4150).contains(&ms)', source)

    def test_it_reaches_nothing_but_the_window(self):
        source = (TRAY / "popup/input.rs").read_text(encoding="utf-8")
        aside = source.split("impl Aside {", 1)[1].split("\n}", 1)[0]
        for name in ("Action::", ".send(", "request(", ".run("):
            self.assertNotIn(name, aside)

    def test_the_title_is_no_target_so_a_press_on_it_does_what_it_always_did(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('self.display.press = press(point)', source)
        self.assertIn('self.display.press.release(target)', source)


if __name__ == "__main__":
    unittest.main()
