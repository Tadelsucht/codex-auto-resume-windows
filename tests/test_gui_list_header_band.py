"""One list paint draws both headings and rows without a separate native header or its paint trace."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_the_list_draws_its_own_headings_before_clipping_rows(self):
        source = (ROOT / "car-ui/src/list/view.rs").read_text(encoding="utf-8")
        draw = source.split("fn draw(", 1)[1]
        self.assertIn("self.columns.iter().zip(&v.heads)", draw)
        self.assertLess(draw.index("line(head);"), draw.index("text(&column.title"))
        self.assertLess(draw.index("text(&column.title"), draw.index("p.clipped(v.body"))
        self.assertNotIn("CODEX_AR_HEADER_TRACE", draw)
