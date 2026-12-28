"""Check native lists and safety checks on equal snapshots before and after one changed record."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_unchanged_lists_and_checks_skip_replacement(self):
        source = (ROOT / "car-window/src/pending.rs").read_text(encoding="utf-8")
        self.assertRegex(source, r"if g.checks == checks \{\s*return None;\s*\}\s*g.checks = checks;")
        table = (ROOT / "car-window/src/actions/table.rs").read_text(encoding="utf-8")
        self.assertIn("a.key == b.key && a.cells == b.cells", table)
        self.assertRegex(table, r"if !same \{[^{}]*l.replace\(place, rows\)")
