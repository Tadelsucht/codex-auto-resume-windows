"""Both keyboard accessibility and pointer sorts reveal the new position, even on repeated clicks."""
from pathlib import Path
import unittest

WINDOW = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates" / "car-window" / "src"


class SortScrollTests(unittest.TestCase):
    def test_every_sort_reveals_the_selection_or_the_first_row_after_replacement(self):
        history = (WINDOW / "history.rs").read_text(encoding="utf-8")
        clicks = history.split("self.order.click(i);")
        self.assertEqual(len(clicks), 3)
        for click in clicks[1:]:
            self.assertRegex(click, r"^\s*self.reload = true;\s*self.reveal = true")
        self.assertIn("std::mem::take(&mut self.reveal)", history)
        table = (WINDOW / "actions" / "table.rs").read_text(encoding="utf-8")
        self.assertLess(table.index("l.replace(place, rows)"), table.index("if reveal {"))
        self.assertRegex(table, r"if reveal \{\s*if l.selected\(\).is_some\(\) \{\s*l.reveal_selection\(place\)"
                                r"\s*\} else \{\s*l.show\(place, 0\)")


if __name__ == "__main__":
    unittest.main()
