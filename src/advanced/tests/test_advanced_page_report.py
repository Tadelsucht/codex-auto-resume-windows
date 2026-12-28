from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pagecase import Bridge, PageCase, native_request

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_sending_needs_the_exact_word_and_an_armed_row(self):
        source = (WINDOW / "report.rs").read_text(encoding="utf-8")
        self.assertIn('self.fields.value("report.word") == "send"', source)
        self.assertIn('self.c.row().is_some_and(|m| get(m, "state") == "armed")', source)
        self.assertIn('self.checked().and_then(|m| m.get("writes")).cloned()', source)

    def test_lost_partial_and_web_replies_have_separate_views(self):
        source = (WINDOW / "report.rs").read_text(encoding="utf-8")
        self.assertIn('self.c.w("report.lost")', source)
        self.assertIn('self.w("report.partial")', source)
        self.assertIn('readonly(v, p, self, key, get(m, field))', source)
        self.assertIn('("report.web.3", "target")', source)


class BridgeTests(unittest.TestCase):
    def test_the_bridge_validates_the_native_requests_without_running_jobs(self):
        from codex_auto_resume_advanced import surfaces
        from codex_auto_resume_advanced.report.flow import Flow
        from pagecase import BUILT, CHECKED, REPORT
        with tempfile.TemporaryDirectory() as home, patch.object(Flow, "_start", return_value={"done": True}), \
                patch.object(Flow, "pause", return_value=None):
            bridge = Bridge(Path(home))
            try:
                PageCase.watched(bridge, REPORT, state="armed")
                for action in ("build", "save", "check", "send", "job"):
                    command = "advanced-report-" + action
                    with self.subTest(command=command):
                        args = native_request(bridge, action, REPORT, built=BUILT, checked=CHECKED,
                                              file=str(Path(home) / "report.json"))
                        self.assertEqual(set(args), set(surfaces.ARGUMENTS[command]))
                        if action == "send":
                            self.assertEqual(args["writes"], CHECKED["writes"])
                            self.assertEqual(args["word"], "send")
                        reply = bridge(command, args)
                        self.assertTrue(reply["ok"], reply)
                        self.assertNotEqual(reply["result"].get("refusal"), "invalid_request")
            finally:
                bridge.close()


if __name__ == "__main__":
    unittest.main()
