from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_only_lifetime_totals_explain_how_the_route_was_chosen(self):
        source = (WINDOW / "analytics.rs").read_text(encoding="utf-8")
        self.assertIn('if get(m, "route") == "lifetime"', source)
        self.assertIn('c.w(if get(m, "route_by") == "check" {\n                    "analytics.lifetime_checked"\n                } else {\n                    "analytics.lifetime_only"', source)


if __name__ == "__main__":
    unittest.main()
