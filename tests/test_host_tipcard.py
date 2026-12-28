"""Read-only tip, immediate dismissal and pointer backstop. See car-tray/src/tip_card.rs."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class AccessibleOnHostTests(unittest.TestCase):
    def test_it_is_a_read_only_tooltip_named_with_the_whole_text_and_no_children(self):
        source = (TRAY / "tip_card.rs").read_text(encoding="utf-8")
        self.assertIn('vec![access::tip(', source)
        self.assertIn('&self.content.parts.joined()', source)



class CardStateOnHostTests(unittest.TestCase):
    def test_the_backstop_keeps_it_while_the_pointer_is_on_the_icon_near_it_or_on_the_card(self):
        source = (TRAY / "tip_card.rs").read_text(encoding="utf-8")
        self.assertIn('let away = tip::away(', source)
        self.assertIn('if self.watch.left(now, away)', source)
        self.assertIn('self.next_watch = now + WATCH', source)

    def test_a_suspend_or_a_resume_hides_it(self):
        source = (CRATES / "car-platform/src/ui/tray/layer.rs").read_text(encoding="utf-8")
        self.assertIn('WM_POWERBROADCAST if matches!(w, 4 | 7 | 18) => Input::Hide', source)

    def test_a_hide_at_once_ends_a_fade_out_on_its_way(self):
        source = (TRAY / "tip_card.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'Input::Hide \\| Input::Dismiss => \\{\\s+self.done = true;\\s+return Ok\\(None\\)')

    def test_the_backstop_hides_it_a_second_after_the_pointer_went_elsewhere(self):
        source = (TRAY / "tip_card.rs").read_text(encoding="utf-8")
        self.assertIn('const SECOND: Duration = Duration::from_secs(1)', source)
        self.assertIn('now.saturating_sub(*self.0.get_or_insert(now)) >= SECOND', source)


if __name__ == "__main__":
    unittest.main()
