from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_every_card_uses_the_reading_direction(self):
        source = (WINDOW / "audit.rs").read_text(encoding="utf-8")
        self.assertIn('let flow = Flow::of(locale);', source)
        self.assertIn('if flow == Flow::RightToLeft', source)
        self.assertIn('tree.arrange(room, m);', source)
        self.assertIn('crate::frame::fit(&mut tree, &nodes, room, m);', source)


if __name__ == "__main__":
    unittest.main()
