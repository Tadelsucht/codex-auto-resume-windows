"""car-window/src/settings/audit.rs exercises the native layout matrix."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_native_matrix_keeps_its_coverage(self):
        source = (ROOT / "src/rust/crates/car-window/src/settings/audit.rs").read_text(encoding="utf-8")
        self.assertIn('fn all_sections_every_catalog_design_light_scale_and_text()', source)
        self.assertIn('for dpi in [1f32, 1.25, 1.5, 1.75, 2.] {', source)
        self.assertIn('for text in [1., 1.5] {', source)
        self.assertIn('self.check(name, shell.audit(self.skin, m));', source)
