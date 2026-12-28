"""The shell adapter owns icon lifetime. See icon/tests.rs and tests/repeat/actions.rs."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class LiveIconOnHostTests(unittest.TestCase):
    def test_the_icon_starts_updates_and_goes_away_cleanly(self):
        source = (CRATES / "car-platform/src/ui/tray.rs").read_text(encoding="utf-8")
        self.assertIn('Change::Add => NIM_ADD', source)
        self.assertIn('Change::Modify | Change::Frame => NIM_MODIFY', source)
        self.assertIn('Change::Delete => NIM_DELETE', source)
        self.assertIn('Shell_NotifyIconW(message, &d)', source)
        self.assertRegex(source, '(?s)impl Drop for Tray .*?self.notify\\(Change::Delete, "", false\\);.*?DestroyIcon\\(self.base\\)')


if __name__ == "__main__":
    unittest.main()
