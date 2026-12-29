from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"
STANDARD = ROOT / "src/rust/crates"


class NativeWindowTests(unittest.TestCase):
    def test_chat_is_held_only_until_the_listing_arrives(self):
        source = (WINDOW / "lib.rs").read_text(encoding="utf-8")
        self.assertIn('if self.lists.shared.borrow().known {\n            &[]\n        } else {\n            &PAGES[1..]', source)
        self.assertIn('if chat::armed(&self.lists.shared.borrow().c) {\n            PAGES\n        } else {\n            &PAGES[..1]', source)

    def test_the_window_counts_the_held_tab(self):
        source = (STANDARD / "car-window/src/page/edition.rs").read_text(encoding="utf-8")
        self.assertIn('e.held = plug.held_tabs().iter().map(|p| p.name).collect();', source)


if __name__ == "__main__":
    unittest.main()
