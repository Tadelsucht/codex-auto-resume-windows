"""Windows validates actual stacking and foreground ownership in window_screen_cases.json."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_denied_foreground_raises_without_activation_or_permanent_topmost(self):
        source = (ROOT / "src/rust/crates/car-platform/src/ui/peer.rs").read_text(encoding="utf-8")
        self.assertIn('|| raise(window),', source)
        self.assertIn('for order in [HWND_TOPMOST, HWND_NOTOPMOST]', source)
        self.assertIn('SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE,', source)

    def test_live_observations_are_preserved(self):
        import json
        data = json.loads((ROOT / "tests/data/window_screen_cases.json").read_text(encoding="utf-8"))
        cases = [r["case"] for r in data["cases"] if r["source"] == "tests/test_gui_raise_without_focus.py" and r["observe"].strip()]
        self.assertEqual(cases, [
            'RaiseWithoutFocusTests.test_it_stands_above_the_window_it_was_under',
            'RaiseWithoutFocusTests.test_the_foreground_stays_where_it_was_and_it_does_not_stay_topmost',
        ])
