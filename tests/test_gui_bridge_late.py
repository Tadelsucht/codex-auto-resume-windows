"""The shipped bridge classifies every command and reads replies off the owner thread.

Timing, failed connections, shutdown, parsing and repeated reads run against
the Rust owner and transport in car-window/src/bridge/{tests,process,refresh}.rs.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
WINDOW = ROOT / "src/rust/crates/car-window/src"


class LateTests(unittest.TestCase):
    READS = {"status", "settings", "describe", "defaults", "pending", "pending-all", "strings", "history", "dashboard", "plugin-copy",
             "state-access", "power-action", "detection-check", "host-app", "home-suggestion", "own-report", "timeline", "statistics",
             "preview-continuation", "compatibility", "logs", "check-setting"}

    # Never on the helper's pipe (tests/test_gui_compat.py), so in neither list.
    ONE_SHOT = {"compat-refresh"}

    def test_a_blocked_read_never_borrows_the_callers_worker(self):
        process = (WINDOW / "bridge/process.rs").read_text(encoding="utf-8")
        reader = process.partition('worker("bridge output", move || {')[2].split("});", 1)[0]
        self.assertIn("for line in BufReader::new(output).lines()", reader)
        self.assertIn("lines.post(Ok(text))", reader)
        self.assertIn("lines.post(Err(Error::Lost))", reader)

    def test_every_command_of_the_bridge_is_a_read_or_an_action(self):
        core = (ROOT / "src/rust/crates/car-control/src/bridge/command.rs").read_text(encoding="utf-8")
        commands = []
        for name in ("plain", "argument"):
            listed = re.search(r"(?m)^    %s \{\r?$(.*?)^    \}" % name, core, re.S).group(1)
            commands += re.findall(r'=> "([a-z-]+)"', listed)
        self.assertGreater(len(commands), 40)
        bridge = (WINDOW / "bridge.rs").read_text(encoding="utf-8")
        actions = re.findall(r'"([a-z-]+)"', re.search(r"pub const ACTIONS: .*?= &\[(.*?)\];", bridge, re.S).group(1))
        self.assertEqual(sorted(actions + [*self.READS, *self.ONE_SHOT]), sorted(commands), "each command once, in one list")


if __name__ == "__main__":
    unittest.main()
