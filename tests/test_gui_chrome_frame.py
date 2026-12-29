"""Client sizes are exercised in car-window/tests/window_contracts.rs and car-platform ui/frame/tests.rs."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_maximised_top_and_windows_command_labels(self):
        source = (ROOT / "src/rust/crates/car-platform/src/ui/frame.rs").read_text(encoding="utf-8")
        self.assertIn('let overhang = if maximised {', source)
        self.assertIn('let top = whole.y + overhang;', source)
        source = (ROOT / "src/rust/crates/car-platform/src/ui/window.rs").read_text(encoding="utf-8")
        self.assertIn('GetSystemMenu(self.handle(), false)', source)
        self.assertIn('GetMenuStringW(menu, command, Some(&mut text), MF_BYCOMMAND)', source)
        self.assertIn('answer::command_name(&text)', source)
