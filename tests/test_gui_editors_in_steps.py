"""Settings builds and updates a detached page before publishing its editors together."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_editors_are_built_and_filled_in_one_mount(self):
        source = (ROOT / "car-window/src/page.rs").read_text(encoding="utf-8")
        mount = source.split("pub fn mount(", 1)[1].split("let extra =", 1)[0]
        self.assertIn("let page = self.page(spec);", mount)
        self.assertEqual(mount.count("page.build(v);"), 1)
        self.assertEqual(mount.count("page.update(v);"), 1)
        self.assertLess(mount.index("page.build(v);"), mount.index("page.update(v);"))
