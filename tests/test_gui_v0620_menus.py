"""Check native Pending and editor menu routing, their common palette, parent and submenu drawing and high contrast fallback."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_menus_use_the_shared_renderer_and_windows_in_contrast(self):
        source = (ROOT / "car-ui/src/menu/draw.rs").read_text(encoding="utf-8")
        paint = source.split("fn paint(", 1)[1]
        for token in ("Line", "Raised", "Secondary", "Ink", "Accent"):
            self.assertIn("Token::" + token, paint)
        self.assertNotRegex(paint, r"Colour::|\brgba?\(")
        self.assertIn("w.skin.card(p, r);", paint)
        self.assertRegex(paint, r"if self.uses_native\(hc\) \{\s*return;")
        field = (ROOT / "car-ui/src/menu/field.rs").read_text(encoding="utf-8")
        self.assertIn("if menu.uses_native(theme.is_contrast())", field)
        self.assertIn("menu.native(w, at, flow)", field)
        self.assertIn("menu.paint(", field)
        window = ROOT / "car-window/src"
        pending = (window / "pending.rs").read_text(encoding="utf-8")
        self.assertIn("Some(Hit::Menu(k)) => self.menu(", pending)
        self.assertIn("Popup::open(v, m, p, point.is_none())", pending)
        popup = (window / "pending/menu.rs").read_text(encoding="utf-8")
        self.assertIn(".filter(|_| v.theme.is_contrast())", popup)
        floating = (window / "app/floating.rs").read_text(encoding="utf-8")
        self.assertIn("menu.native(owner, point, surface.room.flow)", floating)
        self.assertIn("menu.paint(p, Rect::new(0., 0., rect.w, rect.h))", floating)
