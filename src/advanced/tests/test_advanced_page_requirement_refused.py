from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pagecase import Bridge, PageCase

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_specific_refusal_after_the_last_round(self):
        source = (WINDOW / "model.rs").read_text(encoding="utf-8")
        self.assertIn('"requirement_refused" => "refused.requirement"', source)


class RequirementRefusedTests(unittest.TestCase):
    def test_the_bridge_refuses_a_request_missing_its_requirement(self):
        with tempfile.TemporaryDirectory() as home:
            bridge = Bridge(Path(home))
            try:
                self.check_requirement(bridge)
            finally:
                bridge.close()

    def check_requirement(self, bridge):
        bridge.measured = {}
        script = PageCase.opening(bridge, "en")
        wrap = script["advanced-statement usage_wrap_up"][0]["result"]
        refused = bridge("advanced-arm", {"capability": "usage_wrap_up", "state": "armed", "revision": wrap["revision"],
                                          "generation": script["advanced-list"][0]["result"]["generation"],
                                          "engine_version": wrap["engine_version"],
                                          "warnings": [item["warning"] for item in wrap["warnings"]["items"]]})
        self.assertEqual(refused["result"]["refusal"], "requirement_refused")
        words = script["advanced-words"][0]["result"]["words"]
        self.assertNotEqual(words["page.refused.requirement"], words["page.refused.other"])


if __name__ == "__main__":
    unittest.main()
