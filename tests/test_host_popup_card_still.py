"""The live popup shades one canvas before filling the body. See card/ledger.rs."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class ShadowLayerOnHostTests(unittest.TestCase):
    def test_nothing_of_the_shadow_lies_under_the_card(self):
        source = (TRAY / "draw.rs").read_text(encoding="utf-8")
        self.assertLess(source.index("crate::layers::shade("), source.index("ground(p, card)"))

    def test_one_image_a_shadow_whatever_sizes_the_card_has_had(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('s.picture = Some((pix, halo))', source)
        self.assertIn('picture: Option<', source)



class RecipeOnHostTests(unittest.TestCase):
    def test_the_popup_floats_the_notification_card_s_shadows(self):
        source = (TRAY / "draw.rs").read_text(encoding="utf-8")
        self.assertIn('if !self.lone && plan.card[0] > 0', source)
        self.assertIn('&crate::layers::shadows(canvas)', source)


if __name__ == "__main__":
    unittest.main()
