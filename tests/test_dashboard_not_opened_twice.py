"""Native startup policy is exercised in car-installer dashboard.rs and car-platform ui/peer."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NotOpenedTwiceSourceTests(unittest.TestCase):
    def test_it_asks_and_looks_before_it_starts_one(self):
        runner = (CRATES / "car-window/src/versions/runner.rs").read_text(encoding="utf-8")
        self.assertIn("car_installer::dashboard::open(&self.0, page)", runner)
        code = (CRATES / "car-installer/src/dashboard.rs").read_text(encoding="utf-8")
        self.assertIn("there && (hand() || starting() || launch())", code)
        self.assertRegex(code, r"peer::to_an_open_one\(name, None, None\),\s*peer::runs_already,"
                               r"\s*\|start\| SystemStarter.launch\(start\)")
        self.assertIn("|| hand(name),", code)
        self.assertIn("|| running(name),", code)

    def test_it_looks_for_that_very_program_in_other_processes(self):
        peer = (CRATES / "car-platform/src/ui/peer.rs").read_text(encoding="utf-8")
        self.assertIn("let wanted = handover::spelled(exe);", peer)
        self.assertIn(".filter(|(process, _)| *process != std::process::id())", peer)
        self.assertIn(".any(|path| handover::spelled(&path) == wanted)", peer)


if __name__ == "__main__":
    unittest.main()
