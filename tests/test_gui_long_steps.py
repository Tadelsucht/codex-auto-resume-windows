"""A single layout places the mounted page with all its rows before display."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_page_is_assembled_before_layout(self):
        source = (ROOT / "car-window/src/header.rs").read_text(encoding="utf-8")
        mount = source.split("pub fn mount(", 1)[1].split("let mut shell", 1)[0]
        self.assertLess(mount.index("book.mount("), mount.index("tree.arrange_slots("))
        self.assertEqual(mount.count("tree.arrange_slots("), 1)
        self.assertNotIn("CreateWindow", mount)
