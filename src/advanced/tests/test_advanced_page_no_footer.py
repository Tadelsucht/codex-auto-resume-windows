from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_only_settings_gets_the_save_bar(self):
        source = (ROOT / "src/rust/crates/car-window/src/header.rs").read_text(encoding="utf-8")
        self.assertIn('let footer = (data.page == "settings").then(|| {', source)


if __name__ == "__main__":
    unittest.main()
