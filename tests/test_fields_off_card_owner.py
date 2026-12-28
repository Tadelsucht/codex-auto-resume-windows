"""The period and search controls stay outside the scrolling list."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
WINDOW = ROOT / "src/rust/crates/car-window/src"


class FieldOwnerTests(unittest.TestCase):
    def test_the_period_row_is_on_the_page_ground(self):
        page = (WINDOW / "statistics.rs").read_text(encoding="utf-8")
        self.assertIn("let root = rows::page(v);", page)
        self.assertIn("self.period.build(v, root);", page)
        source = (WINDOW / "statistics/period.rs").read_text(encoding="utf-8")
        build = source.split("pub fn build(", 1)[1].split("pub fn overlay(", 1)[0]
        self.assertRegex(build, r"let top = rows::group\(\s*v,\s*parent,")
        self.assertNotIn("Card", build)

    def test_log_search_is_above_the_list_in_the_dialog_body(self):
        log = (WINDOW / "tools/log.rs").read_text(encoding="utf-8")
        self.assertRegex(log, r"let top = d\s*.tree\s*.add\(\s*d.body,\s*row\(")
        self.assertIn("let query = add(&mut d.tree, top, Style::default().grow(1), edit)", log)
        self.assertLess(log.index("let search = button("), log.index("let table = Table::add("))

    def test_find_uses_a_separate_heading_for_search_and_status(self):
        find = (ROOT / "src/advanced/rust/crates/car-adv-window/src/find.rs").read_text(encoding="utf-8")
        self.assertIn("let head = d.tree.add(d.card, head, None)", find)
        self.assertRegex(find, r"ids.note = d.tree.add\(\s*head,")
        self.assertIn("d.body = d.tree.add(d.card, column(0.).grow(1), None)", find)
        self.assertRegex(find, r"ids.list = d\s*.tree\s*.add\(d.body,")
        self.assertLess(find.index("ids.search ="), find.index("ids.note ="))


if __name__ == "__main__":
    unittest.main()
