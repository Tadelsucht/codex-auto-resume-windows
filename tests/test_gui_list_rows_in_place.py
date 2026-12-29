"""Both editions use the same five History columns aligned to the list after a sideways scroll."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_history_uses_the_shared_columns_even_with_an_extension(self):
        source = (ROOT / "car-window/src/actions/table.rs").read_text(encoding="utf-8")
        self.assertLess(source.index("ext.cells(&row, &mut cells)"),
                        source.index("cells.resize(if pending { 6 } else { 5 }"))
        history = (ROOT / "car-window/src/history.rs").read_text(encoding="utf-8")
        self.assertIn("self.list.build(v, root, false);", history)
        view = (ROOT / "car-ui/src/list/view.rs").read_text(encoding="utf-8")
        self.assertIn("v.cell(i, head)", view)
        self.assertIn("flow.place(", view)
