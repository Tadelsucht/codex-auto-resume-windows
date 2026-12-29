from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_each_query_names_its_own_feature(self):
        source = (WINDOW / "status.rs").read_text(encoding="utf-8")
        self.assertIn('"window_anchor" => Some("window anchor")', source)
        self.assertIn('"power_after_tasks" => Some("power action")', source)
        self.assertIn('"idle_update_check" => Some("weekly update check")', source)

    def test_last_start_has_tokens_only_when_reported(self):
        source = (WINDOW / "status.rs").read_text(encoding="utf-8")
        self.assertIn('object(a, "window_anchor_last")', source)
        self.assertIn('if result != "started" && input > 0 && output > 0', source)
        self.assertIn('"anchor.last.tokens"', source)

    def test_shared_record_has_its_own_outcome(self):
        source = (WINDOW / "power_tasks.rs").read_text(encoding="utf-8")
        self.assertIn('"not_met" => return c.fill("powertasks.last.not_met", "time", time)', source)
        self.assertIn('"done" => format!("power.last.done.{}", action(m))', source)
        self.assertIn('line(v, panel, last, Token::Secondary)', source)


if __name__ == "__main__":
    unittest.main()
