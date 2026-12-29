"""Check notification defaults against the schema and hold tool ordering, busy and sample restrictions, log refresh and watcher words on native pages."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_tool_rows_and_notification_schema(self):
        source = (ROOT / "car-window/src/diagnostics/health.rs").read_text(encoding="utf-8")
        from codex_auto_resume import settings

        self.assertLess(source.index('"diag.memory_peak"'), source.index('"diag.state_access"'))
        schema = {item["name"]: item for item in settings.describe()}
        defaults = settings.defaults()
        self.assertIs(defaults["notifications"], True)
        self.assertIs(defaults["notify_needs_you"], False)
        for name in ("notify_needs_you_invalid", "notify_needs_you_policy", "notify_needs_you_auth",
                     "notify_needs_you_failure", "stall_after", "needs_you_sound"):
            self.assertEqual(schema[name]["group"], "notifications")
            self.assertIn(name, defaults)
        window = ROOT / "car-window/src"
        for page in ("pending", "history"):
            body = (window / (page + ".rs")).read_text(encoding="utf-8")
            self.assertIn("action.offered(row,", body)
            self.assertIn("actions::real(", body)
        table = (window / "actions/table.rs").read_text(encoding="utf-8")
        self.assertRegex(table, r"if pending \{\s*rows.push\(row\)\s*\} else \{\s*rows.insert\(0, row\)")
