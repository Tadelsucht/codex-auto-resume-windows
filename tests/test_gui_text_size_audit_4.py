"""car-window/src/settings/audit.rs exercises the native layout matrix."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_native_matrix_keeps_its_coverage(self):
        source = (ROOT / "src/rust/crates/car-window/src/settings/audit.rs").read_text(encoding="utf-8")
        self.assertIn('fn dialogs_every_catalog_design_light_scale_and_text()', source)
        self.assertIn('fn twenty_power_states_every_catalog_design_light_scale_and_text()', source)
        self.assertIn('for width in [1000., 784.] {', source)
        self.assertIn('self.check(action, audit::audit(phase, &tree, self.skin, m, room.flow));', source)
