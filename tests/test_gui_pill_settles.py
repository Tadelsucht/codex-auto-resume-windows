"""car-ui/tests/pill_settles.rs exercises 200 phases at three scales."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_the_hold_ends_at_the_next_rest(self):
        source = (ROOT / "src/rust/crates/car-ui/src/controls/pill.rs").read_text(encoding="utf-8")
        self.assertIn('_ if clock.motion() == Motion::OnceOnly => Hint {', source)
        self.assertIn('rest: rest_after(ran),', source)
        self.assertIn('ran.min(holds.rest)', source)
