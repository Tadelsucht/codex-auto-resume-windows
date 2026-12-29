"""car-window/src/diagnostics/tests.rs exercises the native layout matrix."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_native_matrix_keeps_its_coverage(self):
        source = (ROOT / "src/rust/crates/car-window/src/diagnostics/tests.rs").read_text(encoding="utf-8")
        self.assertIn('fn diagnostics_audit_all_catalogs_lights_designs_scales_and_changes()', source)
        self.assertIn('matrix(|l, skin, _| {', source)
        self.assertIn('check(&s, l, skin);', source)
