"""Row menu commands and keyboard routes, exercised with both directions in menu_window/tests.rs."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class ParityOnHostTests(unittest.TestCase):
    def test_the_drawn_menu_is_handed_the_row_s_items_in_their_order_with_their_state(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('let rows = menu::numbered(list(&entries), &mut commands)', source)
        self.assertIn('MenuWindow::open(rows.clone(), &self.c, point, true, clock)', source)

    def test_every_leaf_is_numbered_depth_first_as_windows_menu_numbers_its_commands(self):
        source = (TRAY / "menu.rs").read_text(encoding="utf-8")
        self.assertIn('numbered(list(get(raw, "items")), actions)', source)
        self.assertIn('set(&mut entry, "id", actions.len() as u64)', source)

    def test_the_keyboard_opens_it_at_the_focused_row(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('Input::Context => self.context(None, icon, clock)', source)
        self.assertIn('self.display.focus.as_ref()', source)

    def test_a_choice_in_the_drawn_menu_runs_the_action_windows_menu_runs(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('commands.get(id as usize - 1)', source)
        self.assertIn('m.commands.get(id as usize - 1)', source)



class FallbackOnHostTests(unittest.TestCase):
    def test_the_icon_gives_its_popup_the_drawn_menu(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('self.display.menu = Some(RowMenu { window, commands })', source)

    def test_a_popup_with_nothing_to_draw_it_with_shows_windows_menu(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('if !self.menu_failed', source)
        self.assertIn('menu_window::Native::open(&rows, point, Some(shown.layout.plan.rtl), &self.actions)', source)

    def test_an_opening_refused_the_foreground_is_windows_menu_that_once(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('Ok(Err(e)) if e.step == "SetForegroundWindow" => {}', source)

    def test_a_drawn_menu_that_breaks_gives_way_to_windows_for_good_and_says_so_once(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('self.menu_failed = true', source)
        self.assertIn('tray popup menu drawn unavailable (RuntimeError)', source)



class PostponeWindowsMenuOnHostTests(unittest.TestCase):
    def test_the_menu_windows_draws_is_the_rows_and_its_choice_runs_bound_to_it(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('let entries = native(entries)', source)
        self.assertIn('owner.track(&entries, point, row_rtl.unwrap_or(false), row_rtl.is_some())', source)



class PopupFocusOnHostTests(unittest.TestCase):
    def test_the_popup_stays_open_while_its_own_menu_has_the_focus_and_closes_it_as_it_hides(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('Input::Lost { .. } if self.display.native.is_some() => return', source)
        self.assertIn('self.display = Display::default()', source)



class WindowsOnHostTests(unittest.TestCase):
    def test_the_row_menu_opens_in_the_drawn_menu_s_window(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('let root = shared.make(entries, [x, y, x, y], None, row, false, clock)?', source)

    def test_the_submenu_arrow_is_drawn_and_mirrored(self):
        source = (CRATES / "car-ui/src/menu/draw.rs").read_text(encoding="utf-8")
        self.assertIn('let dx = if w.flow == Flow::LeftToRight', source)
        self.assertIn('item', source)



class SubmenuOnHostTests(unittest.TestCase):
    def test_the_arrow_towards_it_opens_the_submenu_its_first_item_in_hand_and_enter_chooses_in_it(self):
        source = (CRATES / "car-ui/src/menu.rs").read_text(encoding="utf-8")
        self.assertIn('if (k == Key::Right) != (at.flow == Flow::LeftToRight)', source)
        self.assertIn('return Reply::Child(i)', source)

    def test_enter_opens_it_and_the_arrow_back_and_esc_close_it_one_level_at_a_time(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('if level > 0', source)
        self.assertIn('n == 0x1b', source)
        self.assertIn('self.truncate(level)', source)
        self.assertIn('parent.menu.child_closed()', source)

    def test_home_end_and_letters_reach_into_the_open_submenu(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('Input::Key(_) | Input::Letter(_)', source)
        self.assertIn('level = self.pages.len() - 1', source)

    def test_the_pointer_resting_on_it_opens_it_after_windows_delay_and_on_another_item_closes_it(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('self.pages[level].menu.rested(clock)', source)
        self.assertIn('Reply::Changed if self.pages[level].menu.child().is_none() => self.truncate(level + 1)', source)

    def test_one_submenu_at_a_time_and_a_click_on_its_item_opens_it_at_once(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'Reply::Child\\(i\\) => \\{\\s+self.truncate\\(level \\+ 1\\)')
        self.assertIn('self.pages.push(child)', source)

    def test_a_click_in_the_submenu_chooses_and_the_pointer_there_keeps_its_item_in_hand(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('self.pages[level].layer.take()', source)
        self.assertIn('Reply::Run(Action::Command(id)) => self.finish(clock, Outcome::Chosen(id), true)', source)

    def test_closing_the_menu_closes_its_submenu_and_a_click_away_tells_the_popup(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('self.truncate(1)', source)
        self.assertIn('Input::Hide => self.finish(clock, Outcome::Left, false)', source)

    def test_a_submenu_of_an_item_that_cannot_be_used_does_not_open(self):
        source = (CRATES / "car-ui/src/menu.rs").read_text(encoding="utf-8")
        self.assertIn('self.enabled && (self.action.is_some() || !self.children.is_empty())', source)

    def test_a_screen_reader_hears_an_item_that_opens_a_submenu(self):
        source = (TRAY / "access.rs").read_text(encoding="utf-8")
        self.assertIn('n.said.opened = Some(if open == Some(i)', source)
        self.assertIn('Opened::Open', source)
        self.assertIn('Opened::Closed', source)



class RightToLeftSubmenuOnHostTests(unittest.TestCase):
    def test_the_left_to_right_arrow_does_not_open_it(self):
        source = (TRAY / "menu.rs").read_text(encoding="utf-8")
        self.assertIn('if plan.rtl', source)
        self.assertIn('Flow::RightToLeft', source)
        self.assertIn('Flow::LeftToRight', source)


if __name__ == "__main__":
    unittest.main()
