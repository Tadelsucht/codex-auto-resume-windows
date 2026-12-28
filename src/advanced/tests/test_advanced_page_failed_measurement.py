from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_failed_and_unmeasured_account(self):
        source = (WINDOW / "account.rs").read_text(encoding="utf-8")
        self.assertIn('if yes(m, "measurement_failed")', source)
        self.assertIn('"account.guidance_failed"', source)
        self.assertIn('"account.guidance"', source)

    def test_failed_and_unmeasured_count(self):
        source = (WINDOW / "work.rs").read_text(encoding="utf-8")
        self.assertIn('if yes(m, "count_capped")', source)
        self.assertIn('if yes(m, "count_failed")', source)
        self.assertIn('"keep.capped_failed"', source)
        self.assertIn('"keep.capped"', source)

    def test_failed_and_unmeasured_credit(self):
        source = (WINDOW / "resets.rs").read_text(encoding="utf-8")
        self.assertIn('if yes(m, "count_failed")', source)
        self.assertIn('"resets.unproven_failed"', source)
        self.assertIn('if yes(m, "credit_failed")', source)
        self.assertIn('"resets.ask.note_failed"', source)


if __name__ == "__main__":
    unittest.main()
