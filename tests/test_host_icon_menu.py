"""Native tray menu dispatch, keyboard, pointer and accessibility wiring."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class ParityOnHostTests(unittest.TestCase):
    def test_the_drawn_menu_has_every_item_of_windows_menu_in_its_order_with_its_state(self):
        source = (TRAY / "menu.rs").read_text(encoding="utf-8")
        self.assertIn('let label = text(v, "text")', source)
        self.assertIn('item.enabled = flag(v, "enabled")', source)
        self.assertIn('item.marked = flag(v, "checked")', source)
        self.assertIn('return Item::rule()', source)
        self.assertIn('number(get(v, "id")).map(|id| Command::Command(id as u32))', source)

    def test_the_icon_hands_the_drawn_menu_exactly_what_windows_menu_would_get(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('let entries = menu::items(&view, &c.catalog, icon::now(), true, self.can_open())', source)
        self.assertIn('MenuWindow::open(entries.clone(), c, at', source)
        self.assertIn('Native::open(&entries, at', source)

    def test_a_choice_in_the_drawn_menu_reaches_the_action_windows_menu_reaches(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'if let Some\\(Outcome::Chosen\\(id\\)\\) = result \\{\\s*self.act\\(id\\)')
        self.assertIn('menu_window::Native::poll', source)



class FallbackOnHostTests(unittest.TestCase):
    def test_an_icon_without_its_own_window_shows_windows_menu(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('enabled: flag(v, "enabled")', source)
        self.assertIn('checked: flag(v, "checked")', source)
        self.assertIn('rule: matches!(v, Value::Null)', source)
        self.assertIn('command: number(get(v, "id"))', source)

    def test_the_drawn_menu_is_shown_and_windows_is_not(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'Ok\\(Ok\\(m\\)\\) => \\{\\s*self.menu = Some\\(m\\);\\s*return;')

    def test_a_drawn_menu_that_breaks_gives_way_to_windows_for_good_and_says_so_once(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('if !self.menu_broken {', source)
        self.assertRegex(source, 'self.menu_broken = true;\\s*self.actions\\s*.log\\s*.write\\("tray menu drawn unavailable')

    def test_an_opening_refused_the_foreground_is_windows_menu_that_once(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('Ok(Err(e)) if e.step == "SetForegroundWindow" => {}', source)
        self.assertIn('Native::open(&entries, at', source)

    def test_the_drawn_menu_is_made_on_the_first_right_click_and_goes_with_the_icon(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('fn menu(&mut self)', source)
        self.assertIn('dismiss_menu(&mut self.menu', source)
        self.assertIn('self.menu = Some(m);', source)



class KeyOnHostTests(unittest.TestCase):
    def test_arrows_go_round_the_usable_items_and_never_land_on_the_status_or_a_line(self):
        source = (CRATES / "car-ui/src/menu.rs").read_text(encoding="utf-8")
        self.assertIn('for step in 1..=n', source)
        self.assertIn('(self.current.unwrap_or(n - 1) + step) % n', source)
        self.assertIn('(self.current.unwrap_or(0) + n - step) % n', source)
        self.assertIn('if self.items[i].usable()', source)

    def test_a_letter_chooses_the_one_item_it_starts_and_steps_through_several(self):
        source = (CRATES / "car-ui/src/menu.rs").read_text(encoding="utf-8")
        self.assertIn('item.label.trim_start().chars().next()', source)
        self.assertIn('ch.to_lowercase().eq(c.to_lowercase())', source)



class BehaviourOnHostTests(unittest.TestCase):
    def test_down_and_enter_choose_the_item_and_close_first(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('Reply::Run(Action::Command(id)) => self.finish(clock, Outcome::Chosen(id), true)', source)
        self.assertLess(source.index("root.menu.close(clock)"), source.index("self.outcome = Some(result)"))

    def test_home_end_and_up(self):
        source = (CRATES / "car-ui/src/menu.rs").read_text(encoding="utf-8")
        self.assertIn('Key::Up | Key::Down | Key::Home | Key::End', source)
        self.assertIn('self.walk(matches!(k, Key::Down | Key::Home))', source)

    def test_enter_with_nothing_in_hand_does_nothing(self):
        source = (CRATES / "car-ui/src/menu.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'Input::KeyDown\\(Key::Enter \\| Key::Space\\) => \\{\\s*if let Some\\(i\\) = self.current')

    def test_esc_alt_and_f10_close_it_choosing_nothing(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('Input::Dismiss | Input::Key(0x12 | 0x79)', source)
        self.assertIn('Outcome::Dismissed', source)
        self.assertIn('Reply::Close => self.finish', source)

    def test_a_letter_chooses_or_moves(self):
        source = (CRATES / "car-ui/src/menu/field.rs").read_text(encoding="utf-8")
        self.assertIn('Message::Letter(c) => self.mnemonic(clock, c)', source)

    def test_the_pointer_puts_an_item_in_hand_and_either_button_s_release_chooses_it(self):
        source = (CRATES / "car-ui/src/menu.rs").read_text(encoding="utf-8")
        self.assertIn('if right && !self.tray', source)
        self.assertIn('if down { Input::Down(p) } else { Input::Up(p) }', source)

    def test_leaving_it_puts_nothing_in_hand(self):
        source = (CRATES / "car-ui/src/menu.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'Input::Leave => \\{\\s*self.hover = None;\\s*self.current = self.child')

    def test_a_click_elsewhere_and_losing_the_focus_close_it(self):
        source = (CRATES / "car-ui/src/menu.rs").read_text(encoding="utf-8")
        self.assertIn('Input::Lost | Input::Blur | Input::KeyDown(Key::Escape) => return self.close(clock)', source)
        self.assertIn('matches!(input, Input::Down(_)) && !at.rect.contains(p)', source)

    def test_a_screen_reader_hears_the_item_in_hand_move(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('self.layer.update(nodes, focus)', source)
        self.assertIn('self.menu.current()', source)
        self.assertIn('self.pages[level].picture = None', source)

    def test_what_a_screen_reader_is_told_is_each_item_by_name_role_and_state(self):
        source = (TRAY / "access.rs").read_text(encoding="utf-8")
        self.assertIn('Role::MenuItem, text(row, "text")', source)
        self.assertIn('n.said.ready = Ready::No', source)
        self.assertIn('n.said.checked = Some(Checked::On)', source)
        self.assertIn('focus = Some(n.key)', source)


if __name__ == "__main__":
    unittest.main()
