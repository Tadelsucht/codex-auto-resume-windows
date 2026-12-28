"""Native window checks and the corresponding desktop observations."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SourceTests(unittest.TestCase):
    def test_windows_handles_a_disabled_hit_before_the_busy_pointer(self):
        source = (ROOT / "src/rust/crates/car-platform/src/ui/window/input.rs").read_text(encoding="utf-8")
        self.assertIn('if Hit::resizes(over) || (!busy && over != Hit::Client.code()) {', source)
        self.assertIn('if over == NO_INPUT {\n            default(window, message, w, l);', source)

    def test_title_ink_is_cached(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog/measure.rs").read_text(encoding="utf-8")
        self.assertIn('if let Some(Measurement(old, value)) = &*self.ink_cache.saved.borrow()', source)
        self.assertIn('self.ink_cache.saved.replace(Some(Measurement(key, result)));', source)

    def test_the_veil_follows_the_fade_and_clips_the_corner(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn('(full * f64::from(alpha) / 255.).round_ties_even() as u8,', source)
        self.assertIn('let rim = (corner == Corner::Squircle)', source)

    def test_live_observations_are_preserved(self):
        import json
        data = json.loads((ROOT / "tests/data/window_screen_cases.json").read_text(encoding="utf-8"))
        cases = [r["case"] for r in data["cases"] if r["source"] == "tests/test_gui_v0626_window_fixes.py" and r["observe"].strip()]
        self.assertEqual(cases, [
            'WindowTests.test_a_waiting_window_keeps_windows_size_arrows_and_waits_elsewhere',
            'WindowTests.test_a_wait_that_ended_gives_the_cursor_back_at_once',
        ])
