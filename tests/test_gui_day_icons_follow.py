"""Both icons follow the day. See car-ui days/tests.rs::both_icons_follow_the_date_once_and_restore."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_both_sizes_are_replaced_and_restored_together(self):
        source = (ROOT / "src/rust/crates/car-ui/src/chrome.rs").read_text(encoding="utf-8")
        self.assertIn('self.1.follow(day, |look| {', source)
        self.assertIn('Some(name) => Some((make(size, name)?, make(button.small_size()?, name)?)),', source)
        self.assertIn('None => None,', source)
        self.assertIn('button.dress(icons).then_some(())', source)

    def test_the_date_changes_only_after_the_icons_are_ready(self):
        source = (ROOT / "src/rust/crates/car-ui/src/days.rs").read_text(encoding="utf-8")
        self.assertIn('if day != self.0 {', source)
        self.assertIn('dress(day.map(|d| d.name()))?;\n            self.0 = day;', source)
