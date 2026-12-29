"""Pending keeps the editor on the shared small dialog with separate read, preview and save requests."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_help_preview_count_refusal_and_save_use_the_dialog(self):
        source = (ROOT / "car-window/src/tools/message.rs").read_text(encoding="utf-8")
        production = source.split("#[cfg(test)]", 1)[0]
        for word in ("once.help", "custom.placeholders", "preview.title", "action.cancel", "action.save"):
            self.assertIn('"' + word + '"', production)
        self.assertRegex(production, r"Frame::new\(\s*setter,\s*m,\s*room,\s*skin,\s*\(&title, None\)")
        self.assertIn("Counter::custom(text)", production)
        self.assertIn("refusal(&w, m)", production)
        self.assertIn('("once_words", payload)', production)
        self.assertNotIn("WakeEvent", production)
        self.assertNotIn('"text"', production.split("pub fn read(", 1)[1].split("pub fn save(", 1)[0])
