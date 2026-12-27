"""The menu opens the same popup as a click and uses command six locally."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class ItemOnHostTests(unittest.TestCase):
    def test_its_own_command_and_every_language_has_its_words(self):
        source = (TRAY / "menu.rs").read_text(encoding="utf-8")
        self.assertIn('item(6, word("menu.open_popup", "Open the popup"))', source)

    def test_the_drawn_menu_and_windows_menu_have_it_alike(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('MenuWindow::open(entries.clone(), c, at, false, &self.clock)', source)
        self.assertIn('menu_window::Native::open(&entries, at, None, &self.actions)', source)

    def test_its_letter_reaches_it_in_every_language(self):
        source = (CRATES / "car-ui/src/menu.rs").read_text(encoding="utf-8")
        self.assertIn('item.label.trim_start().chars().next()', source)
        self.assertIn('ch.to_lowercase().eq(c.to_lowercase())', source)



class OfferedOnHostTests(unittest.TestCase):
    def test_it_is_offered_where_a_left_click_opens_a_popup(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('menu::items(&view, &c.catalog, icon::now(), true, self.can_open())', source)

    def test_not_without_a_control_layer_or_after_the_popup_broke(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('self.factory.is_some() && !self.views.broken', source)



class OpensOnHostTests(unittest.TestCase):
    def test_choosing_it_opens_the_popup_the_left_click_opens(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('Input::Select(keyboard) => self.open(Open::Select { keyboard })', source)
        self.assertRegex(source, 'if id == 6 \\{\\s+self.open\\(Open::Show\\)')

    def test_made_by_the_click_it_is_shown_again_never_toggled_closed(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('self.views.open(why, icon.rect(), ||', source)
        self.assertIn('factory.popup(&icon.content, self.actions.clone())', source)

    def test_from_the_drawn_menu_and_from_windows_menu(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'if let Some\\(Outcome::Chosen\\(id\\)\\) = result \\{\\s+self.act\\(id\\)')
        self.assertRegex(source, 'if let Some\\(id\\) = chosen \\{\\s+self.act\\(id\\)')

    def test_what_the_icon_shows_is_seen_as_a_click_sees_it(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('self.presented = painted && p.visible()', source)
        self.assertIn('self.acknowledge(painted)', source)

    def test_a_popup_that_breaks_is_given_up_as_the_clicks_is(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'self.broken = true;\\s+self.popup = None;')

    def test_without_a_control_layer_nothing_is_made(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('if !self.can_open()', source)
        self.assertIn('let (Some(icon), Some(factory)) = (&mut self.icon, &self.factory)', source)


if __name__ == "__main__":
    unittest.main()
