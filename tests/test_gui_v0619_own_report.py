"""Keep report routing, the read-only field and all catalog entries alongside exact native output and copy checks."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_the_last_tool_reads_and_copies_the_original_report(self):
        source = (ROOT / "car-window/src/tools/report.rs").read_text(encoding="utf-8")
        import json
        window = ROOT / "car-window/src"
        page = (window / "diagnostics.rs").read_text(encoding="utf-8")
        buttons = page.split("const BUTTONS:", 1)[1].split("\n];", 1)[0]
        self.assertTrue(buttons.endswith('"action.own_report",'))
        tools = (window / "tools/mod.rs").read_text(encoding="utf-8")
        self.assertIn('self.open("own-report", crate::own_report::open(&self.locale), out)', tools)
        self.assertIn("Field::new(Kind::Log, title)", source)
        self.assertIn("t.submit(self.spec.command, Call::read(self.spec.command), Work::Read)", source)
        self.assertIn("t.clip.put(s)", source)
        report = (window / "own_report.rs").read_text(encoding="utf-8")
        self.assertIn('command: "own-report"', report)
        self.assertIn('copy: m.and_then(|m| text(m, "text"))', report)
        catalog = ROOT.parents[1] / "codex_auto_resume/locales/en.json"
        english = json.loads(catalog.read_text(encoding="utf-8"))
        for name in ("title", "running", "unavailable", "refused", "refusal.no_state",
                     "refusal.no_engine_version", "current", "row", "too_many", "left_out",
                     "sha", "worked", "failed", "neither", "both", "note", "copy", "again"):
            self.assertTrue(english["ownreport." + name].strip(), name)
