from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_only_when_armed_and_only_once_and_no_error_on_the_answer(self):
        source = (WINDOW / "page.rs").read_text(encoding="utf-8")
        self.assertIn('get(m, "id") == "status_feed" && get(m, "state") == "armed"', source)
        self.assertIn('&& !self.feed.replace(true)', source)
        self.assertIn('out.push(call("advanced-feed-refresh", Map::new(), false))', source)
        self.assertIn('if cmd == "advanced-feed-refresh" {\n            return;', source)


class CallTests(unittest.TestCase):
    def test_the_listing_is_the_only_caller(self):
        files = list(WINDOW.rglob("*.rs")) + list((ROOT / "src/rust/crates/car-window/src").rglob("*.rs"))
        self.assertEqual(sum(f.read_text(encoding="utf-8").count('call("advanced-feed-refresh"') for f in files), 1)


if __name__ == "__main__":
    unittest.main()
