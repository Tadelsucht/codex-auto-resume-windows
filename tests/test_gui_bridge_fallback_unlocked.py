"""The live transport behind bridge/tests.rs::a_slow_one_shot_answer_holds_no_other_read."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_the_owner_hands_the_slow_read_to_a_worker(self):
        source = (ROOT / "src/rust/crates/car-window/src/bridge/process.rs").read_text(encoding="utf-8")
        self.assertIn('if worker("bridge once", move || {', source)
        source = (ROOT / "src/rust/crates/car-window/src/bridge.rs").read_text(encoding="utf-8")
        self.assertIn('self.io.once(', source)
        self.assertIn('self.once(w, 60)', source)
