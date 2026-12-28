"""The production message pump must flush the same log it handed to the UI.

pump/tests.rs exercises all 200 accepted lines, refusal and a stalled writer.
"""
from pathlib import Path
import unittest


class ShutdownTests(unittest.TestCase):
    def test_main_flushes_the_log_after_the_loop_and_before_it_returns(self):
        path = Path(__file__).resolve().parents[1] / "src/rust/crates/car-tray/src/pump.rs"
        source = path.read_text(encoding="utf-8")
        run = source.split("pub fn run(", 1)[1].split("\n}", 1)[0]
        steps = [
            "let log = host_log(core.clone(), home);",
            "drive(core.clone(), image, home, &log, make)",
            "log.flush(Duration::from_secs(5));",
            "code.unwrap_or(1)",
        ]
        positions = [run.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn("return ", run[:positions[-2]])
        drive = source.split("fn drive(", 1)[1].split("\n}", 1)[0]
        self.assertLess(drive.index("log: log.clone()"), drive.index("make(actions.clone())"))


if __name__ == "__main__":
    unittest.main()
