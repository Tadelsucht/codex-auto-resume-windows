"""Guard release of the native listing receiver and dialog-local wait on every close path before confirmation."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_the_picker_owns_the_wait_and_releases_it_exactly_once(self):
        source = (ROOT / "car-window/src/versions.rs").read_text(encoding="utf-8")
        turn = source.split("fn turn(", 1)[1].split("fn setup(", 1)[0]
        self.assertIn("if self.phase != Phase::Listing", turn)
        self.assertIn("if !std::mem::replace(&mut self.asked, true)", turn)
        self.assertLess(turn.index("p.wait(t, true)"), turn.index("self.runner.listing()"))
        self.assertRegex(turn, r"if output.is_some\(\) \{\s*self.rx = None\s*\}\s*self.choose\(t, output\)")
        self.assertEqual(source.count("p.wait(t, true)"), 1)
        self.assertEqual(source.count("self.wait(t, false)"), 1)
        self.assertNotIn("busy =", turn)
        finish = source.split("fn finish(", 1)[1]
        self.assertRegex(finish, r"^.*?\{\s*self.rx = None;\s*self.picker = None;\s*let phase = std::mem::replace\(&mut self.phase, Phase::Closed\);")
        self.assertLess(finish.index("Phase::Closed"), finish.index("Phase::Confirm"))
        bootstrap = (ROOT / "car-window/src/bootstrap.rs").read_text(encoding="utf-8")
        self.assertIn('Some("-Versions") => 430', bootstrap)
