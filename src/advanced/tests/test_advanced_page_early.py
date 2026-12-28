from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"
STANDARD = ROOT / "src/rust/crates"


class NativeWindowTests(unittest.TestCase):
    def test_one_read_without_a_row_when_enabled(self):
        source = (WINDOW / "lib.rs").read_text(encoding="utf-8")
        self.assertIn('self.asked.set(self.early.borrow().is_some())', source)
        self.assertIn('self.asked.replace(false).then(|| car_window::bridge::Call {', source)
        self.assertIn('command: "advanced-early-check".into(),', source)
        self.assertIn('argument: "{}".into(),', source)
        self.assertIn('note.push_str(&self.words.borrow().early_text(m))', source)

    def test_explain_waiting_for_usage(self):
        source = (STANDARD / "car-window/src/pending/explain.rs").read_text(encoding="utf-8")
        self.assertIn('if text(r, "category") == Some("usage_limit")', source)
        self.assertIn('v.plug.usage_note(&mut extra);', source)

    def test_last_reading_is_explained(self):
        source = (WINDOW / "status.rs").read_text(encoding="utf-8")
        self.assertIn('"still_limited" => "early.limited"', source)
        self.assertIn('"available" if yes(m, "lifted") => "early.lifted"', source)
        self.assertIn('"early.available_first"', source)
        self.assertIn('"unknown" => "early.unknown"', source)
        self.assertIn('_ => "early.not_read"', source)


if __name__ == "__main__":
    unittest.main()
