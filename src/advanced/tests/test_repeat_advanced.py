"""Run the advanced window's own native page loop and check the per-round growth threshold."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests" / "repeatcheck"))

import repeatwindow  # noqa: E402


class AdvancedWindowTests(unittest.TestCase):
    def test_the_advanced_page_and_the_pages_keep_nothing(self):
        done = repeatwindow.native(advanced=True)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertIn("the_editions_pages_keep_nothing_over_their_rounds ... ok", done.stdout)

    def test_a_native_leak_of_683_bytes_per_round_of_waits_is_found(self):
        times, _, _ = repeatwindow.EDITION["waits"]
        reading = {"action": "waits", "times": times, "growth": {"heap": [0, times * 2 * 683], "heaps": [0, 0]},
                   "empty": {"heap": [0, 0], "heaps": [0, 0]},
                   "native": {"heap": [683] * (times * 2), "heaps": [0] * (times * 2)}}
        wrong = repeatwindow.native_growth(reading)
        self.assertTrue(any(line.startswith("heap grew by ") for line in wrong), wrong)
