"""The two watcher controls must read the same status and dispatch opposite actions.

The mounted button's English and Korean labels, disabled state and header
light transitions run in car-window/src/diagnostics/tests.rs.
"""
from pathlib import Path
import unittest


WINDOW = Path(__file__).resolve().parents[1] / "src/rust/crates/car-window/src"


class SourceTests(unittest.TestCase):
    def test_the_two_controls_require_an_explicit_stopped_status_to_offer_start(self):
        for file in ("diagnostics/health.rs", "overview/model.rs"):
            with self.subTest(file=file):
                source = (WINDOW / file).read_text(encoding="utf-8")
                self.assertIn('s.as_map().get("watcher_running") == Some(&Value::Bool(false))', source)
        overview = (WINDOW / "overview/cards.rs").read_text(encoding="utf-8")
        self.assertIn("v.tree.show(self.start, m.stopped)", overview)
        self.assertIn("v.tree.show(self.toggle, !m.stopped)", overview)
        self.assertIn("v.enable(self.start, m.stopped && !v.data.busy.starting)", overview)

    def test_the_button_starts_when_stopped_and_otherwise_asks_before_stopping(self):
        page = (WINDOW / "diagnostics.rs").read_text(encoding="utf-8")
        self.assertRegex(page, r'Message::Press\("action.stop_watcher"\) if stopped\(d\) => \{\s*'
                               r'prompts::watcher\(&self.locale, &Message::Press\("start"\), d, out\)')
        self.assertIn("_ => self.maintenance.receive(", page)
        maintenance = (WINDOW / "maintenance.rs").read_text(encoding="utf-8")
        self.assertRegex(maintenance, r'Message::Press\("action.stop_watcher"\) if !w.data.busy.starting => \{\s*'
                                      r'self.ask\("stop", w.s\("confirm.stop_watcher"\), w, out\)')


if __name__ == "__main__":
    unittest.main()
