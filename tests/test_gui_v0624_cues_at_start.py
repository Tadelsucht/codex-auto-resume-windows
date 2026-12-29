"""Start ordinary windows and dialogs with quiet focus even after keyboard navigation in another window."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_startup_has_no_inherited_keyboard_cues(self):
        source = (ROOT / "car-window/src/app/scene.rs").read_text(encoding="utf-8")
        self.assertIn("if delayed { &data.page } else { target }, By::Pointer", source)
        shell = (ROOT / "car-window/src/app.rs").read_text(encoding="utf-8")
        self.assertLess(shell.index("initial.open_focus("), shell.index("show(&window, &request, behind);"))
        keys = (ROOT / "car-ui/src/dialog/keys.rs").read_text(encoding="utf-8")
        self.assertIn("self.focus(clock, id, By::Pointer)", keys.split("pub fn activation(", 1)[1].split("fn repair(", 1)[0])
