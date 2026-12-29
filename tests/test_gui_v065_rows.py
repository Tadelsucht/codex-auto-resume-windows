"""Native list rows, columns and empty pages."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SourceTests(unittest.TestCase):
    def test_flat_rows_end_in_a_hairline(self):
        source = (ROOT / "src/rust/crates/car-ui/src/list/view.rs").read_text(encoding="utf-8")
        self.assertIn('let step = px(34.)', source)
        self.assertIn('p.fill(area, ground);', source)
        self.assertIn('line(area);', source)
        self.assertIn('Rect::new(box_.x, box_.end_y() - hair, box_.w, hair),', source)
        self.assertIn('line(head);', source)

    def test_switches_follow_their_column_and_focus_is_visible(self):
        source = (ROOT / "src/rust/crates/car-ui/src/list/view.rs").read_text(encoding="utf-8")
        self.assertIn('if column.switch', source)
        self.assertIn('&& let Some(switch) = self.switches.get(&row.key)', source)
        self.assertIn('if hc { ink } else { colour(Token::Focus) },', source)

    def test_empty_pages_have_their_own_line(self):
        source = (ROOT / "src/rust/crates/car-window/src/pending.rs").read_text(encoding="utf-8")
        self.assertIn('"pending.empty"', source)
        source = (ROOT / "src/rust/crates/car-window/src/history.rs").read_text(encoding="utf-8")
        self.assertIn('"history.empty"', source)
        source = (ROOT / "src/rust/crates/car-ui/src/list/empty.rs").read_text(encoding="utf-8")
        self.assertIn('.draw_down(w, text, w.skin.colour(Token::Secondary))', source)
