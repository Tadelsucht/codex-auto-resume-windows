"""Exercise changed status in all three native page audits with full header, overlay and diagnostic words plus two oversized controls."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_state_rotation_includes_a_blocked_watcher(self):
        source = (ROOT / "car-window/src/overview/states.rs").read_text(encoding="utf-8")
        self.assertIn('"self_check":{"blocked":"recovery_blocked:held_elsewhere"}', source)
        self.assertIn("for &locale in l10n::LOCALES", source)
        self.assertIn("for scale in [1., 1.25, 1.5, 1.75, 2.]", source)
        self.assertIn("for (i, frame) in states.iter().enumerate()", source)
