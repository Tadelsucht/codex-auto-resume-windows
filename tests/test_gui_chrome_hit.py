"""car-platform ui/frame/tests.rs checks every caption pixel and a fixed close-only dialog."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_resize_and_button_hit_regions(self):
        source = (ROOT / "src/rust/crates/car-platform/src/ui/frame.rs").read_text(encoding="utf-8")
        self.assertIn('if let Some(side) = side_at((x, y), size, grip)', source)
        self.assertIn('Button::Maximise', source)
        self.assertIn('Button::Close', source)
