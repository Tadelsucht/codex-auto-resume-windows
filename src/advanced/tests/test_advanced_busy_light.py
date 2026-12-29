from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"
STANDARD = ROOT / "src/rust/crates"


class NativeWindowTests(unittest.TestCase):
    def test_a_running_watcher_shows_work_only_while_busy(self):
        source = (STANDARD / "car-window/src/hero.rs").read_text(encoding="utf-8")
        self.assertIn('if data.busy.waiting() || data.busy.reading_card()', source)
        self.assertIn('hero.light = working(hero.light);', source)
        self.assertIn('State::Idle | State::Attention => light', source)
        self.assertIn('_ => State::Checking', source)

    def test_the_action_gives_the_light_back(self):
        source = (STANDARD / "car-window/src/data.rs").read_text(encoding="utf-8")
        self.assertIn('self.busy.change(true, true)', source)
        self.assertIn('self.busy.change(true, false)', source)


if __name__ == "__main__":
    unittest.main()
