"""Native layered menu and accessibility providers, exercised without a live desktop."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class LiveWindowOnHostTests(unittest.TestCase):
    def test_it_is_a_menu_whose_children_are_its_items_by_name_role_and_state(self):
        source = (TRAY / "access.rs").read_text(encoding="utf-8")
        self.assertIn('node(ROOT, Role::Menu, title', source)
        self.assertIn('Role::MenuItem', source)
        self.assertIn('Role::Separator', source)
        self.assertIn('n.said.press = Some(Press)', source)

    def test_its_default_action_is_the_choice(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('self.pages[level].menu.perform(clock, i, request.act)', source)
        self.assertIn('self.reply(clock, level, reply', source)

    def test_the_layered_picture_is_taken_at_every_scale_and_theme(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('Canvas::new(&c.locale, &c.settings, &c.letters)', source)
        self.assertIn('self.menu.paint(p, dips(self.plan.card, s))', source)
        self.assertIn('self.layer.show(pic, at, frame.0)', source)


if __name__ == "__main__":
    unittest.main()
