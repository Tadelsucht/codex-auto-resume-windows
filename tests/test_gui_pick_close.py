"""A running pick refuses close and keeps the actual worker result or an explanation of why it is incomplete."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_the_worker_supplies_the_finish_code_and_the_log(self):
        source = (ROOT / "car-installer/src/window.rs").read_text(encoding="utf-8")
        self.assertIn("if self.running && why != Close::Shutdown {", source)
        live = (ROOT / "car-installer/src/live.rs").read_text(encoding="utf-8")
        self.assertIn("code: s.window.code,", live)
        self.assertIn("log: s.window.log.clone()", live)
        versions = (ROOT / "car-window/src/versions.rs").read_text(encoding="utf-8")
        installed = versions.split("fn installed(", 1)[1].split("fn judge(", 1)[0]
        self.assertIn('word(&self.locale, "diag.update_running")', installed)
        self.assertIn("Some(_) => self.report(ended, d, out)", installed)
