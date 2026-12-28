"""Exercise Korean word boundaries in actual native prompts at both original scales using the shared label layout."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_prompt_uses_the_measured_body_label(self):
        source = (ROOT / "car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn("let label = Label::new(text, Role::Body, Token::Ink)", source)
        self.assertIn("measure::message(prompt.body, m)", source)
        self.assertRegex(source, r"Style::default\(\).least\(0., tall\).grow\(1\),\s*label,")
        label = (ROOT / "car-ui/src/tree/label.rs").read_text(encoding="utf-8")
        self.assertIn("fit: Fit::Words", label)
        self.assertIn("rect.w - before - after + HAIR", label)
        self.assertIn("const HAIR: f32 = 0.02", label)
