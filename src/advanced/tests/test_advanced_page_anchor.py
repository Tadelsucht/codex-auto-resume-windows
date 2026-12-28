from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_off_and_the_whole_day_are_available(self):
        source = (WINDOW / "options.rs").read_text(encoding="utf-8")
        self.assertIn('key.starts_with("anchor_at_")', source)
        self.assertIn('if (2..=1441).contains(&n)', source)
        self.assertIn('format!("{:02}:{:02}", (n - 2) / 60, (n - 2) % 60)', source)
        self.assertIn('self.w("option.off")', source)
        self.assertIn('"anchor_after_reset"', source)

    def test_the_card_says_what_the_watcher_did(self):
        source = (WINDOW / "status.rs").read_text(encoding="utf-8")
        self.assertIn('self.w("crash.unsupervised")', source)
        self.assertIn('self.fill("anchor.fixed"', source)
        self.assertIn('self.fill("anchor.retrying"', source)
        self.assertIn('self.w("anchor.stopped")', source)


class TimeTests(unittest.TestCase):
    def test_every_half_hour_and_off_are_choices(self):
        from codex_auto_resume_advanced.engine import anchor
        self.assertEqual(tuple(anchor.TIME_CHOICES), (1, *range(2, 1442, 30)))
        self.assertEqual([key.value for key in anchor.TIME_OPTIONS], ["anchor_at_1", "anchor_at_2", "anchor_at_3"])


if __name__ == "__main__":
    unittest.main()
