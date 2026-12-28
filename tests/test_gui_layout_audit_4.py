"""car-window/src/compat/tests.rs exercises the native layout matrix."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_native_matrix_keeps_its_coverage(self):
        source = (ROOT / "src/rust/crates/car-window/src/compat/tests.rs").read_text(encoding="utf-8")
        self.assertIn('fn compatibility_audit_all_catalogs_lights_designs_scales_and_longest_notices()', source)
        self.assertIn('matrix(|l, skin, _| {', source)
        self.assertIn('d.results.insert(Read::Compatibility, answer.clone());', source)
