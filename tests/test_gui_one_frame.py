"""Card reads light the header without disabling Save or Restore, and a held press waits for the reply."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_card_reads_and_actions_have_distinct_busy_states(self):
        source = (ROOT / "car-window/src/app.rs").read_text(encoding="utf-8")
        self.assertIn("busy_hold.follow(shell, clock, data.busy.waiting())", source)
        data = (ROOT / "car-window/src/data.rs").read_text(encoding="utf-8")
        self.assertIn("if matches!(r, Read::Power | Read::Homes)", data)
        page = (ROOT / "car-window/src/settings/mod.rs").read_text(encoding="utf-8")
        self.assertIn("self.power.held && !d.loading(Read::Power) && !self.power.reading", page)
        self.assertIn("self.power.held = false;", page)
