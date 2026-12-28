"""Use constant Windows alpha without an owner bitmap for plain veils and preserve partial corner coverage on shaped owners."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_plain_layer_precedes_any_owner_picture_and_releases_on_hide(self):
        source = (ROOT / "car-ui/src/dialog.rs").read_text(encoding="utf-8")
        cover = source.split("pub fn cover<", 1)[1].split("pub(crate) fn shade", 1)[0]
        self.assertRegex(cover, r"Stance::Maximised \{\s*Corner::Square")
        self.assertIn("corner != Corner::Squircle", cover)
        self.assertLess(cover.index("Veil::flat("), cover.index("return Ok(Some(flat));"))
        self.assertLess(cover.index("return Ok(Some(flat));"), cover.index("Veil::new("))
        modal = ROOT / "car-platform/src/ui/window"
        flat = (modal / "modal/veil.rs").read_text(encoding="utf-8")
        self.assertIn("GetWindowRgn(owner.handle(), region)", flat)
        self.assertIn("if region.is_none() && round", flat)
        self.assertIn("SetWindowRgn(window.handle(), Some(region), false)", flat)
        self.assertNotIn("Picture::new", flat)
        self.assertIn("picture: None,", flat)
        self.assertRegex(flat, r"plain_alpha\(self.full, alpha\),\s*LWA_ALPHA,")
        self.assertIn("return self.window.lay(pic, self.at, alpha);", flat)
        owner = (modal / "modal.rs").read_text(encoding="utf-8")
        self.assertRegex(owner, r"if let Some\(v\) = self.veil.take\(\) \{\s*v.window.show\(Show::Hidden\);")
