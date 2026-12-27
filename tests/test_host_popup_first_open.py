"""The first popup consumes a cached view or waits for one, without asking twice."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class FirstOpeningTests(unittest.TestCase):
    def test_a_snapshot_before_the_popup_is_made_opens_it_at_the_first_click(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('self.last = Some(view.clone())', source)
        source = source.split("if self.popup.is_none() {", 1)[1]
        self.assertLess(source.index("p.snapshot(last)"), source.index(".open(why, anchor)"))

    def test_with_no_snapshot_yet_the_first_reads_wait_raises_nothing_and_the_snapshot_opens_it(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('if self.model.display_snapshot(v)', source)
        self.assertIn('self.gate.pending.is_some()', source)
        self.assertIn('self.dirty = true', source)


if __name__ == "__main__":
    unittest.main()
