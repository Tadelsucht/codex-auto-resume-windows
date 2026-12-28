"""Native dialog lists occupy a growing slot inside their padded card.

Actual geometry at 100–200% is checked by timeline_layout_focus_columns_and_caption_only,
log_audit, picker_and_confirmation and the shared pending/history audit.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
WINDOW = ROOT / "src/rust/crates/car-window/src"


class SourceTests(unittest.TestCase):
    def test_each_list_is_seated_in_the_growing_body(self):
        for path in [WINDOW / "tools/table.rs", WINDOW / "timeline.rs",
                     ROOT / "src/advanced/rust/crates/car-adv-window/src/find.rs"]:
            with self.subTest(path=path.name):
                source = path.read_text(encoding="utf-8")
                self.assertRegex(source, r"set_style\(d.card, .*pad\(Edges::all\((?:px\()?8\.\)+\.grow\(1\)")
                self.assertRegex(source, r"(?:add\(&mut d.tree, |\.add\()d.body, Style::default\(\).grow\(1\), "
                                         r"(?:Some\(Box::new\()?list\)")
        for name in ["tools/log.rs", "versions.rs"]:
            self.assertIn("Table::add(", (WINDOW / name).read_text(encoding="utf-8"))

    def test_the_native_audits_check_both_the_list_and_its_card(self):
        for path, call in [
            ("tools/table.rs", "checks.list(d.tree.pixels(table.id), Some(d.tree.pixels(d.card)), &heads)"),
            ("tools/log.rs", "audit_list(&d, &p.table, &c)"),
            ("versions/tests.rs", "audit_list(&d, table, &h.input.clock)"),
            ("timeline/tests.rs", "seated(&q.tree, id, q.card, layout, skin)"),
            ("actions/tests.rs", "seated(&shell.tree, id, card, layout, skin)"),
        ]:
            with self.subTest(path=path):
                self.assertIn(call, (WINDOW / path).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
