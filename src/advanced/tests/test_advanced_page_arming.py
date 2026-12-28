from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pagecase import Bridge, IDS, MARKER_FREE, native_request
from codex_auto_resume_advanced import registry

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_accepted_confirmation_and_disarm_use_the_current_row(self):
        source = (WINDOW / "page.rs").read_text(encoding="utf-8")
        self.assertIn('self.act("advanced-arm", q.accepted(tick), out)', source)
        self.assertIn('self.act("advanced-disarm", self.c.capability(), out)', source)
        self.assertIn('self.act("advanced-disarm-all", Map::new(), out)', source)

    def test_the_question_names_the_requirements_and_each_warning(self):
        source = (WINDOW / "arm.rs").read_text(encoding="utf-8")
        self.assertIn('c.fill("confirm.requires", "names", c.names(&needs))', source)
        self.assertIn('c.append(&mut body, on, other, d);', source)
        self.assertIn('body.push_str(text(item, "text").unwrap_or_else(|| get(item, "warning")))', source)
        self.assertIn('"confirm.keep_failed_here"', source)
        self.assertIn('"confirm.keep_choice_off"', source)


class BridgeTests(unittest.TestCase):
    def home(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        bridge = Bridge(Path(folder.name))
        self.addCleanup(bridge.close)
        return bridge

    def test_the_bridge_accepts_the_warnings_and_choice_for_each_requirement(self):
        for key in (MARKER_FREE, "usage_wrap_up"):
            for tick in (True, False):
                with self.subTest(key=key, tick=tick):
                    bridge = self.home()
                    bridge.measured = {}
                    args = native_request(bridge, "arm", key, tick=tick)
                    self.assertEqual(args.get("keep_on", False), tick)
                    if not tick:
                        self.assertNotIn("keep_on", args)
                    done = bridge("advanced-arm", args)["result"]
                    self.assertTrue(done["done"], done)
                    rows = {r["id"]: r for r in bridge("advanced-list", {})["result"]["capabilities"]}
                    self.assertEqual(rows[key]["by"], "dashboard")
                    self.assertEqual(rows[key]["confirmed_warnings"], args["warnings"])
                    needs = [key] if key == MARKER_FREE else [key, "usage_meter"]
                    for item in needs:
                        self.assertEqual((rows[item]["state"], rows[item]["keep_on"]), ("armed", tick))

    def test_the_old_confirmation_is_stale_and_failed_here_cannot_be_kept_on(self):
        bridge = self.home()
        key = IDS[0]
        old = native_request(bridge, "arm", key, tick=True)
        compat = registry.REGISTRY.get(key).compat
        bridge.view["capabilities"][compat] = {"state": "FAILED_HERE", "reason": "local_check_failed_here"}
        self.assertEqual(bridge("advanced-arm", old)["result"]["refusal"], "stale_confirmation")
        fresh = native_request(bridge, "arm", key, tick=True)
        self.assertIn("failed_here", fresh["warnings"])
        self.assertNotIn("keep_on", fresh)
        self.assertTrue(bridge("advanced-arm", fresh)["result"]["done"])
        row = next(r for r in bridge("advanced-list", {})["result"]["capabilities"] if r["id"] == key)
        self.assertEqual((row["state"], row["keep_on"]), ("armed", False))

    def test_the_hourly_request_carries_the_generation_read(self):
        bridge = self.home()
        args = native_request(bridge, "hourly", IDS[0])
        self.assertTrue(bridge("advanced-ceiling", args)["result"]["done"])
        self.assertEqual(bridge("advanced-list", {})["result"]["global_hourly"], 5)


if __name__ == "__main__":
    unittest.main()
