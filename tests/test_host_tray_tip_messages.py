"""Shell messages, fallback and pointer transparency for the native tray tip."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class ShowOnHostTests(unittest.TestCase):
    def test_the_pointer_resting_shows_the_card_at_the_shells_anchor(self):
        source = (TRAY / "icon.rs").read_text(encoding="utf-8")
        self.assertIn('(true, 0x406) => Input::Tip(point)', source)

    def test_not_over_the_popup_or_the_menu(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('if self.native.is_some()', source)
        self.assertIn('|| self.views.visible()', source)
        self.assertIn('|| self.menu.as_ref().is_some_and(MenuWindow::visible)', source)

    def test_without_version_4_there_is_no_card(self):
        source = (TRAY / "icon.rs").read_text(encoding="utf-8")
        self.assertIn('match callback(self.version4, note, point)?', source)
        self.assertNotIn('(false, 0x406)', source)

    def test_the_first_rest_makes_the_card_with_what_the_tooltip_says(self):
        source = (TRAY / "tip_card.rs").read_text(encoding="utf-8")
        self.assertIn('parts: icon.parts()', source)
        self.assertIn('&self.content.parts.joined()', source)



class HideOnHostTests(unittest.TestCase):
    def test_each_way_away_hides_it(self):
        source = (TRAY / "icon.rs").read_text(encoding="utf-8")
        self.assertIn('(true, 0x407) => Input::Hide(false)', source)
        self.assertIn('(true, 0x201 | 0x204) => Input::Hide(true)', source)

    def test_the_icons_end_destroys_it(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertRegex(source, '(?s)self.menu = None;\\s+self.native = None;\\s+self.tip = None;.*?self.icon = None;')



class FlagOnHostTests(unittest.TestCase):
    def test_windows_tooltip_is_left_out_only_while_the_card_can_be_shown(self):
        source = (TRAY / "icon.rs").read_text(encoding="utf-8")
        self.assertIn('v4 && !self.broken && !self.fallback', source)
        self.assertIn('!self.hover.custom(self.version4)', source)

    def test_version_4_drops_windows_tooltip_as_the_icon_is_added_and_after_explorer_restarts(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertRegex(source, '(?s)Input::Restart => \\{.*?icon.add\\(\\)')

    def test_a_refused_version_keeps_windows_tooltip(self):
        source = (TRAY / "icon.rs").read_text(encoding="utf-8")
        self.assertIn('notify(Change::Version, false)', source)



class FallbackOnHostTests(unittest.TestCase):
    def test_a_card_that_cannot_be_made_gives_windows_tooltip_back(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('_ => icon.tip_failed()', source)

    def test_a_card_that_cannot_be_shown_gives_windows_tooltip_back(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'self.tip = None;\\s+i.tip_failed\\(\\)')



class SilentShellOnHostTests(unittest.TestCase):
    def test_a_resting_pointer_brings_windows_tooltip_back_after_two_silent_visits(self):
        source = (TRAY / "icon.rs").read_text(encoding="utf-8")
        self.assertIn('self.fallback = self.silent >= 2', source)
        self.assertIn('self.tray.timer(PROBE, Some(2000))', source)

    def test_a_pointer_that_only_passed_by_is_not_a_silent_visit(self):
        source = (TRAY / "icon.rs").read_text(encoding="utf-8")
        self.assertIn('!over && now.duration_since(last).as_secs_f64() >= 1.', source)

    def test_a_slow_drift_before_the_word_switches_nothing_off_for_good(self):
        source = (TRAY / "icon.rs").read_text(encoding="utf-8")
        self.assertIn('self.last.replace(now).is_none()', source)
        self.assertIn('self.hover.probe(Instant::now(), over)', source)

    def test_the_word_after_a_fallback_turns_the_card_back_on_at_once(self):
        source = (TRAY / "icon.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'if self.hover.opened\\(\\) \\{\\s+self.modify\\(\\)')
        self.assertIn('std::mem::take(&mut self.fallback)', source)



class LiveCardOnHostTests(unittest.TestCase):
    def test_it_shows_without_the_foreground_and_lets_every_click_through(self):
        source = (CRATES / "car-platform/src/ui/tray/layer.rs").read_text(encoding="utf-8")
        self.assertIn('style |= WS_EX_NOACTIVATE', source)
        self.assertIn('style |= WS_EX_TRANSPARENT', source)
        self.assertIn('WM_NCHITTEST if s.kind == Kind::Tip', source)

    def test_as_the_pointer_leaves_it_fades_and_is_gone(self):
        source = (TRAY / "tip_card.rs").read_text(encoding="utf-8")
        self.assertIn('self.alpha.go(clock, 0., PRESS)', source)
        self.assertIn('if self.closing && alpha == 0', source)


if __name__ == "__main__":
    unittest.main()
