from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_only_the_displayed_language_can_supply_the_preference(self):
        source = (WINDOW / "model.rs").read_text(encoding="utf-8")
        self.assertIn('.filter(|w| w.language.as_str() == Some(locale))', source)
        self.assertIn('.and_then(|s| string(&s.preference))', source)
        self.assertIn('let locale = self.preference.as_ref().unwrap_or(&self.locale);', source)


if __name__ == "__main__":
    unittest.main()
