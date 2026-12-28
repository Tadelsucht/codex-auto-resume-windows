from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pagecase import Bridge, PageCase, native_request

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_confirm_only_the_current_waiting_row(self):
        source = (WINDOW / "keep_on.rs").read_text(encoding="utf-8")
        self.assertIn('waiting(d).find(|r| get(r, "interruption_id") == id)', source)
        self.assertIn('c.fill("confirm.send_now", "name", conversation(row))', source)
        self.assertIn('"let.go" if kept(m) => self.act("advanced-keep-on", c.keep_args(false), out)', source)

    def test_a_bad_code_is_refused_before_sending(self):
        source = (WINDOW / "rules.rs").read_text(encoding="utf-8")
        self.assertIn('return Err("refused.rule_shape");', source)
        self.assertIn('.ok_or("refused.rule_range")', source)


class BridgeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.bridge = Bridge(Path(folder.name))
        self.addCleanup(self.bridge.close)

    def test_choice_and_keep_are_accepted(self):
        bridge = self.bridge
        key = "capacity_retry"
        choice = native_request(bridge, "option", key)
        self.assertTrue(bridge("advanced-option", choice)["result"]["done"])
        PageCase.watched(bridge, key)
        args = native_request(bridge, "arm", key, keep=True)
        self.assertTrue(bridge("advanced-arm", args)["result"]["done"])
        item = next(row for row in bridge("advanced-list", {})["result"]["capabilities"] if row["id"] == key)
        self.assertEqual(item["options"][0]["value"], 4)
        self.assertEqual((item["state"], item["keep_on"], item["send_again"]), ("armed", True, False))

    def test_watch_log_names_one_capability(self):
        args = native_request(self.bridge, "watch", "early_reset")
        self.assertEqual(args, {"capability": "early_reset"})
        self.assertTrue(self.bridge("advanced-watch-log", args)["result"]["done"])

    def test_send_now_names_the_waiting_record_and_wakes_once(self):
        from codex_auto_resume_advanced.control import sendnow
        PageCase.watched(self.bridge, "send_now", state="armed")
        key = "b" * 64
        snapshot = dict(ok=True, status={}, pending=[dict(interruption_id=key, code="waiting_reset")],
                        history=[], week={})
        args = native_request(self.bridge, "wake", "send_now", target=key, snapshot=snapshot)
        self.assertEqual(args, {"interruption_id": key})
        with patch.object(sendnow, "wake", return_value=True) as woken:
            self.assertTrue(self.bridge("advanced-send-now", args)["result"]["done"])
            woken.assert_called_once()

    def test_add_remove_stale_generation_and_refused_decision(self):
        bridge = self.bridge
        key = "structured_rules"
        added = bridge("advanced-rule-add", {"tag": "brandNewVariant", "status_from": 500, "status_to": 599,
                                             "category": "server_5xx", "generation": 0})["result"]
        self.assertTrue(added["done"])
        card = bridge("advanced-rules", {})["result"]
        add = native_request(bridge, "rule", key, tag="seenOnlyHere", range=True)
        self.assertEqual((add["status_from"], add["status_to"], add["category"]), (502, 504, "timeout"))
        remove = native_request(bridge, "remove", key, card=card)
        self.assertTrue(bridge("advanced-rule-add", add)["result"]["done"])
        stale = bridge("advanced-rule-remove", remove)["result"]
        self.assertEqual(stale["refusal"], "stale_generation")
        self.assertTrue(bridge("advanced-rule-remove", dict(remove, generation=stale["generation"]))["result"]["done"])
        refused = native_request(bridge, "rule", key, tag="policyRefused")
        self.assertEqual(bridge("advanced-rule-add", refused)["result"]["refusal"], "rule_decision")
        self.assertEqual([r["tag"] for r in bridge("advanced-rules", {})["result"]["rules"]], ["seenOnlyHere"])


if __name__ == "__main__":
    unittest.main()
