from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_one_read_at_a_time_and_a_missed_answer_keeps_the_view(self):
        source = (WINDOW / "chat.rs").read_text(encoding="utf-8")
        self.assertIn('if self.reading.is_none()', source)
        self.assertIn('due(d.now, self.next, 2.)', source)
        self.assertIn('self.missed = r.is_empty() || get(&r, "refusal") == "state_unavailable"', source)
        self.assertIn('if !self.missed || self.view.is_none()', source)
        self.assertIn('let next = yes(&r, "done").then_some(r)', source)
        self.assertIn('self.view = next;', source)

    def test_only_the_submitted_draft_is_cleared_on_success(self):
        source = (WINDOW / "chat.rs").read_text(encoding="utf-8")
        self.assertIn('if yes(&r, "done") {\n                    if cmd == SEND {\n                        self.warm.fields.clear_submitted("chat.words")', source)


if __name__ == "__main__":
    unittest.main()
