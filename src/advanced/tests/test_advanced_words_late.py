"""The pending buttons follow the catalog. See ledger_tests/window.rs."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]


class LateWordsTests(unittest.TestCase):
    def test_adopting_the_words_rewords_the_editions_pending_buttons(self):
        source = (ROOT / "src/advanced/rust/crates/car-adv-window/src/schedule.rs").read_text(encoding="utf-8")
        self.assertIn('("schedule.edit", "queue.edit")', source)
        self.assertIn('("schedule.go", "queue.go_on")', source)
        self.assertIn('("schedule.cancel", "resets.cancel")', source)
        self.assertIn('("schedule.add", "scheduled.add")', source)
        source = (ROOT / "src/advanced/rust/crates/car-adv-window/src/lib.rs").read_text(encoding="utf-8")
        self.assertIn('fn adopt_catalog(&self, locale: &str, words: &Map)', source)


if __name__ == "__main__":
    unittest.main()
