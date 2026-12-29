"""The native picker budget and the corresponding live compositor checks."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]


class EditorOpensTests(unittest.TestCase):
    def test_the_cold_open_counts_in_the_four_press_budget(self):
        source = (ROOT / "src/advanced/rust/crates/car-adv-window/src/compose_tests.rs").read_text(encoding="utf-8")
        case = source.split("fn large_conversation_picker_is_laid_out_within_the_opening_budget()", 1)[1]
        self.assertIn("let mut elapsed = [Duration::ZERO; 4]", case)
        self.assertIn("assert_eq!(draft.borrow().names.len(), 67)", case)
        self.assertLess(case.index("dialog.tree.paint("), case.index("*time = start.elapsed()"))
        self.assertIn("(elapsed[1] + elapsed[2]) / 2 <= Duration::from_millis(2200)", case)

    def test_live_observations_are_preserved(self):
        import json
        data = json.loads((ROOT / "tests/data/window_screen_cases.json").read_text(encoding="utf-8"))
        cases = [r["case"] for r in data["cases"] if r["source"] == "src/advanced/tests/test_advanced_editor_opens.py" and r["observe"].strip()]
        self.assertEqual(cases, [
            'EditorOpensTests.test_print_the_opening_times',
            'EditorOpensTests.test_it_is_on_the_screen_within_its_budget_of_the_press',
            'EditorOpensTests.test_the_press_shows_at_once_that_it_was_taken',
        ])
