"""The current tab wins immediately even if the settings read is still outstanding."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_both_mount_and_transition_use_the_requested_page(self):
        source = (ROOT / "car-window/src/header.rs").read_text(encoding="utf-8")
        self.assertIn("tab.set_chosen(self.clock, spec.name == data.page)", source)
        self.assertIn("pages.iter().find(|p| p.name == data.page)", source)
        scene = (ROOT / "car-window/src/app/scene.rs").read_text(encoding="utf-8")
        self.assertIn("let mut next = self.build(data,", scene)
        self.assertIn(".mount(data,", scene)
        self.assertIn("tab.0.continue_selection(&s.clock, &old.0)", scene)
        tab = (ROOT / "car-ui/src/controls/tab.rs").read_text(encoding="utf-8")
        selection = tab.split("fn continue_selection", 1)[1].split("pub fn", 1)[0]
        self.assertIn("let chosen = self.chosen;", selection)
        self.assertIn("self.set_chosen(clock, chosen)", selection)
