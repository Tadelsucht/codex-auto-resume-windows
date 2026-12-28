from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_confirm_stop_for_the_selected_active_run(self):
        source = (WINDOW / "runs.rs").read_text(encoding="utf-8")
        self.assertIn('get(m, "interruption_id") == id && !yes(m, "stopping")', source)
        self.assertIn('c.w("confirm.run_stop")', source)
        self.assertIn('"advanced-headless-stop"', source)

    def test_each_hint_belongs_to_its_list(self):
        source = (WINDOW / "runs.rs").read_text(encoding="utf-8")
        self.assertIn('("compacting", "compact", pending)', source)
        self.assertIn('("model_not_restored", "model_not_restored", true)', source)
        self.assertIn('("silent", "silent", !pending)', source)


if __name__ == "__main__":
    unittest.main()
