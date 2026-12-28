"""Check both native message editors when screen bounds suppress only the clipped line finding and leave name checks active."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_track_limit_is_local_to_the_dialog(self):
        source = (ROOT / "car-ui/src/audit/page.rs").read_text(encoding="utf-8")
        self.assertIn("self.limited = window.w >= most.0 || window.h >= most.1;", source)
        audit = (ROOT / "car-ui/src/audit.rs").read_text(encoding="utf-8")
        self.assertIn("if audit_lines && thing.role() == Some(Role::Edit)", audit)
        self.assertIn("!self.limited,", audit)
