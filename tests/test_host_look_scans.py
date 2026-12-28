"""Native menu, day scene and shared popup vocabulary."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class MenuSourceOnHostTests(unittest.TestCase):
    def test_only_the_menu_leaves_the_lit_edge_out(self):
        menu = (CRATES / "car-ui/src/menu/draw.rs").read_text(encoding="utf-8")
        self.assertRegex(menu, r"if self.tray \{[^{}]*Body \{[^{}]*fill: c\(Token::Card\),[^{}]*depth: None,")
        popup = (TRAY / "draw.rs").read_text(encoding="utf-8")
        self.assertIn("s.inner_edge(b, card, Corner::Card, Recipe::Card)", popup)



class DayOnHostTests(unittest.TestCase):
    def test_the_card_s_host_gives_the_day_only_from_the_watcher_s_icon(self):
        source = (TRAY / "card.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'if c.skin.theme\\(\\).design\\(\\) != Design::Classic\\s*&& !c.skin.theme\\(\\).is_contrast\\(\\)\\s*&& let Some\\(day\\) = icon::day\\(\\)')
        self.assertIn('set(&mut shown, "scene", day)', source)



class KeyOnHostTests(unittest.TestCase):
    def test_the_icon_and_the_popup_read_the_one_key_a_plug_adds_under(self):
        from codex_auto_resume.domain.plug import EXTRA
        icon = (TRAY / "words.rs").read_text(encoding="utf-8")
        model = (CRATES / "car-surface/src/popup/model.rs").read_text(encoding="utf-8")
        self.assertIn('get(get(get(snapshot, "%s"), "meter"), "windows")' % EXTRA, icon)
        self.assertIn('pub const EXTRA: &str = "%s";' % EXTRA, model)


if __name__ == "__main__":
    unittest.main()
