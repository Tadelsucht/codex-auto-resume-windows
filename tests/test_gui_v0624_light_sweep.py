"""Check native opening and off-to-watching motion only on visible interactive windows, including quiet and reopened sessions."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_only_the_interactive_loop_starts_the_automatic_sweep(self):
        source = (ROOT / "car-window/src/app.rs").read_text(encoding="utf-8")
        self.assertIn("arrival::Arrival::new(request.generation)", source)
        self.assertRegex(source, r"let visible = first \|\| window.seen\(\);\s*"
                                 r"let arrival_wait = arrival.update\(&mut s, &surface, &data, visible\);")
        for path in (ROOT / "car-window/src").rglob("*.rs"):
            if "render" in path.stem or "audit" in path.stem:
                self.assertNotIn("Arrival::new(", path.read_text(encoding="utf-8"), path)
