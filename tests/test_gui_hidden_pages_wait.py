"""Only the mounted page and its extension receive refreshes before the next switch."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_hidden_lists_are_outside_the_refresh(self):
        source = (ROOT / "car-window/src/page.rs").read_text(encoding="utf-8")
        update = source.split("pub fn update(&mut self, v:", 1)[1].split("pub fn render", 1)[0]
        self.assertIn("self.current.and_then(|name| self.pages.get_mut(name))", update)
        self.assertEqual(update.count("p.update(v)"), 1)
        self.assertNotIn("values_mut()", update)
        self.assertIn("if let Some((key, host)) = self.extension", update)
        self.assertIn("self.update_extension(key, v)", update)
