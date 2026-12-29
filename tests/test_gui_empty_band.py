"""A wrapping row must hug its children. Audit both tall and tight rows in
car-ui/src/audit/faults.rs::ledger_audit_wrap_and_held_line.
"""
from pathlib import Path
import unittest


class WalkTests(unittest.TestCase):
    def test_the_audit_measures_each_visible_wrapping_row_in_device_pixels(self):
        ui = Path(__file__).resolve().parents[1] / "src/rust/crates/car-ui/src"
        walk = (ui / "audit.rs").read_text(encoding="utf-8").split("tree.walk(|seen| {", 1)[1]
        self.assertIn("if matches!(style.kind, Kind::Wrap { .. }) && style.grow == 0", walk)
        self.assertIn(".shown_children(seen.id)", walk)
        self.assertIn("tree.pixels(child).bottom() - at.y", walk)
        self.assertIn("checks.flow(at.h, bottom + px(style.pad.bottom))", walk)
        self.assertIn("report.say(&thing, line)", walk)
        checks = (ui / "audit/page.rs").read_text(encoding="utf-8")
        self.assertIn('height <= needed + self.dpi.pixels(1.), "empty flow band"', checks)


if __name__ == "__main__":
    unittest.main()
