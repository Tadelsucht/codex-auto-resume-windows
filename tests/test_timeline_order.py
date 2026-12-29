"""The original four ordering cases run through Journal in car-window/src/timeline/tests.rs."""
from pathlib import Path
import unittest


class SourceTests(unittest.TestCase):
    def test_the_dialog_adds_its_lines_in_time_order(self):
        timeline = Path(__file__).resolve().parents[1] / "src/rust/crates/car-window/src/timeline.rs"
        body = timeline.read_text(encoding="utf-8")
        self.assertIn('for k in ["events", "receipts"]', body)
        self.assertIn('let stamp = number(m, "at");', body)
        self.assertIn("if stamp > 0. {", body)
        self.assertIn("time: prev,", body)
        self.assertLess(body.index("lines.push(Line"), body.index("lines.sort_by(|a, b| a.time.total_cmp(&b.time))"))


if __name__ == "__main__":
    unittest.main()
