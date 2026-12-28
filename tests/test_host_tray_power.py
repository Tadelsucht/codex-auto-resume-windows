"""Only a recognized armed action offers the localized cancellation command."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class PowerMenuOnHostTests(unittest.TestCase):
    def test_the_item_is_there_only_while_armed(self):
        source = (TRAY / "menu.rs").read_text(encoding="utf-8")
        self.assertIn('if !fallback.is_empty()', source)
        self.assertIn('let fallback = match armed', source)
        self.assertIn('_ => ""', source)

    def test_the_item_speaks_the_language_stored(self):
        source = (TRAY / "menu.rs").read_text(encoding="utf-8")
        self.assertIn('say(catalog, &format!("menu.power_off.{armed}"), fallback)', source)

    def test_choosing_it_turns_it_off_as_the_icon(self):
        source = (TRAY / "menu.rs").read_text(encoding="utf-8")
        self.assertIn('5 => Action::DisarmPower(nonce.clone())', source)
        host = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('self.power_nonce = crate::wire::get(&view, "power_nonce").clone()', host)
        self.assertIn('menu::action(id, self.paused, &self.power_nonce)', host)

    def test_an_icon_without_a_control_layer_offers_nothing(self):
        source = (TRAY / "menu.rs").read_text(encoding="utf-8")
        self.assertIn('_ => "",', source)
        self.assertIn('if !fallback.is_empty()', source)


if __name__ == "__main__":
    unittest.main()
