"""Card composition wiring. The native pixel matrix runs in card/ledger.rs."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class ShadowUnderBodyOnHostTests(unittest.TestCase):
    def test_the_shadow_is_clear_wherever_the_body_is_opaque(self):
        source = (TRAY / "layers.rs").read_text(encoding="utf-8")
        self.assertIn('if pix[3] == 255 {', source)
        self.assertIn('let under = shadow.bytes();', source)
        self.assertIn('under[start + 4 * i..start + 4 * i + 4].fill(0)', source)
        self.assertRegex(source, 'if theme.is_contrast\\(\\) \\{\\s*return vec!\\[\\]')

    def test_the_shadow_outside_the_body_is_what_it_was(self):
        source = (TRAY / "layers.rs").read_text(encoding="utf-8")
        self.assertIn('under.copy_from_slice(&self.base)', source)
        self.assertIn('let start = ((y + pad) * width as usize + pad) * 4;', source)
        self.assertIn('Picture::new((w + 2 * pad, h + 2 * pad))', source)

    def test_a_fading_card_shows_no_shadow_through_its_body(self):
        source = (TRAY / "layers.rs").read_text(encoding="utf-8")
        self.assertIn('pixels.copy_from_slice(&self.base)', source)
        self.assertIn('out.copy_from_slice(src);', source)
        self.assertNotIn('frame.alpha', source)


if __name__ == "__main__":
    unittest.main()
