"""car-window/src/overview/tests.rs exercises the native layout matrix."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_native_matrix_keeps_its_coverage(self):
        source = (ROOT / "src/rust/crates/car-window/src/overview/tests.rs").read_text(encoding="utf-8")
        self.assertIn('fn overview_audit_every_catalog_design_light_dpi_and_text_size()', source)
        self.assertIn('for text in [1., 1.5] {', source)
        self.assertIn('assert_eq!(total, l10n::LOCALES.len() * 90)', source)
