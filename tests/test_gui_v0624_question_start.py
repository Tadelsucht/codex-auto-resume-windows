"""Check the accent independently of keyboard dismissal on all five destructive questions and the resume prompt."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_action_keeps_the_accent_while_dismissal_gets_initial_focus(self):
        source = (ROOT / "car-window/src/actions.rs").read_text(encoding="utf-8")
        source = (ROOT / "car-window/src/actions.rs").read_text(encoding="utf-8")
        for file in ("actions.rs", "settings/save.rs"):
            prompt = (ROOT / "car-window/src" / file).read_text(encoding="utf-8")
            self.assertRegex(prompt, r"weight: Weight::Primary,\s*start_on_cancel: true,")
        stop = (ROOT / "car-window/src/maintenance/dialogs.rs").read_text(encoding="utf-8")
        self.assertIn('"stop" => ("action.stop_watcher", "action.cancel", Weight::Primary)', stop)
        self.assertRegex(stop, r"weight,\s*start_on_cancel: true,")
        self.assertIn("cancel: if word.eq_ignore_ascii_case(&cancel)", source)
        dialog = (ROOT / "car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn("AnswerButton::new(yes, weight, true)", dialog)
        self.assertIn("AnswerButton::new(no, safe, false)", dialog)
        self.assertRegex(dialog, r"let safe = if careful \{\s*Weight::Primary\s*\} else \{\s*Weight::Plain")
        self.assertIn("default = if careful || start_on_cancel", dialog)
