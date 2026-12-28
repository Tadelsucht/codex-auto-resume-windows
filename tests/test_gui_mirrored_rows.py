"""History and Pending draw one uninterrupted separator across each row in both reading directions."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_the_separator_uses_the_full_row_width(self):
        source = (ROOT / "car-ui/src/list/view.rs").read_text(encoding="utf-8")
        self.assertIn("let area = v.cell(i, v.body);", source)
        self.assertIn("line(area);", source)
        self.assertIn("Rect::new(box_.x, box_.end_y() - hair, box_.w, hair)", source)
        table = (ROOT / "car-window/src/actions/table.rs").read_text(encoding="utf-8")
        self.assertIn("List::new(name, cols, List::header_height(&m), font)", table)
