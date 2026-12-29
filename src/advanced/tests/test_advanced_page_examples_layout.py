from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_examples_stack_when_the_panes_would_be_too_narrow(self):
        source = (WINDOW / "examples.rs").read_text(encoding="utf-8")
        self.assertIn('let beside = (width - 49.) / 2. - 8. >= 320.;', source)
        self.assertIn('let style = if beside', source)
        self.assertIn('let min = (240. * room.scale) as i32;', source)
        self.assertIn('(room.height - (48. * room.scale) as i32).max(min)', source)


if __name__ == "__main__":
    unittest.main()
