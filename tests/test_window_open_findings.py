"""Window startup binds the fault handling tested in car-window/src/faults.rs.

The slow-script cases run in car-installer/src/install/stand_in.rs and carrier/tests.rs.
car-window/src/app/tests.rs checks the spoken state after each change and rebuild.
"""
from pathlib import Path
import unittest

WINDOW = Path(__file__).resolve().parents[1] / "src/rust/crates/car-window/src"


class UiFaultTests(unittest.TestCase):
    def test_the_handler_is_on_before_anything_runs(self):
        opening = (WINDOW / "app/opening.rs").read_text(encoding="utf-8")
        main = opening.split("pub fn run(", 1)[1].split("\\n}", 1)[0]
        self.assertLess(main.index("faults::watch();"), main.index("faults::guard(|| begin(args, plug))"))
        self.assertLess(opening.index("faults::follow(root);"), opening.index("start::first("))

    def test_it_writes_and_keeps_the_window_until_they_keep_coming(self):
        pump = (WINDOW / "app.rs").read_text(encoding="utf-8")
        self.assertIn("Event::Fault(_) => faults::heard(&event)", pump)
        self.assertIn("faults::turns(turn,", pump)
        bridge = (WINDOW / "bridge.rs").read_text(encoding="utf-8")
        self.assertIn("self.tx.send(Event::Stop)", bridge.split("impl Drop for Client", 1)[1])
        self.assertNotIn("MessageBox", (WINDOW / "faults.rs").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
