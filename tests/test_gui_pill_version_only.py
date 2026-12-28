"""The edition changes the spoken name and ink while the card edge and centred visible number stay the same."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_the_edition_uses_the_named_ink_except_in_high_contrast(self):
        source = (ROOT / "car-ui/src/controls/pill.rs").read_text(encoding="utf-8")
        import sys
        sys.path.insert(0, str(ROOT.parents[1]))
        from codex_auto_resume.brand import tokens

        self.assertEqual(tokens.EDITION_INK, {"light": "#3F68B0", "dark": "#9AB8EE"})
        self.assertIn("const FACE: Token = Token::Card;", source)
        self.assertIn("if !self.advanced || theme.is_contrast()", source)
        self.assertIn("return theme.colour(Token::Secondary);", source)
        self.assertIn("read(EDITION_INK.at(shade).s())", source)
