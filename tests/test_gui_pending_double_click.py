"""Pointer and keyboard requests open the row menu through the same list without turning a double press into a toggle."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_context_routes_use_the_list_target(self):
        source = (ROOT / "car-window/src/actions/table.rs").read_text(encoding="utf-8")
        self.assertIn("l.context(at, Context::Double(p))", source)
        self.assertIn("l.context(at, p.map_or(Context::Menu, Context::Right))", source)
        self.assertIn("l.secondary_down(at, p)", source)
        self.assertIn("Context::ShiftF10", source)
