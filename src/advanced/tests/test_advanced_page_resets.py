from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pagecase import Bridge, PageCase, native_request
import advancedcase as ac

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_credit_requires_a_full_window_and_held_rules_can_resume(self):
        source = (WINDOW / "resets.rs").read_text(encoding="utf-8")
        self.assertIn('yes(f, "open_full") && family_id(f) == target', source)
        self.assertIn('k.starts_with("rule.go.") && get(r, "state") == "held"', source)
        self.assertIn('!yes(r, "being_sent")', source)

    def test_longer_messages_explain_their_limit(self):
        source = (WINDOW / "frame.rs").read_text(encoding="utf-8")
        self.assertIn('"long_reset_message" => Some(c.fill("long_limits", "n", 2000))', source)


class PageTests(unittest.TestCase):
    @staticmethod
    def credit_rules(bridge):
        """Using a reset credit on, through the real bridge: a rule due that waits for a click (1), one held over a
        gap (2), the 5-hour window full now and the credits read - the same ids and generation in every home."""
        from codex_auto_resume_advanced.engine import resetwatch
        PageCase.watched(bridge, "reset_credit", state="armed")
        state = bridge.plug.runtime.state
        rules = []
        for ordinal in (1, 2):
            added = bridge("advanced-reset-add", {"kind": "credit", "bucket": "codex", "minutes": 300, "ordinal": ordinal,
                                                  "ask_first": True,
                                                  "generation": bridge("advanced-list", {})["result"]["generation"]})
            assert added["result"]["done"], added
            rules.append(added["result"]["rule"])
        state.change_rule(rules[0], state="ready", reason="ask_first", due_at=ac.NOW)
        state.change_rule(rules[1], state="held", reason="count_gap")
        state.save_windows([dict(resetwatch.blank("codex", 300), open_reset_at=int(ac.NOW) + 3600, open_full=True,
                                 seen_at=int(ac.NOW))])
        state.set_reading(read_at=int(ac.NOW), credits=3, expiry_known=1, nearest_expiry=int(ac.NOW) + 5 * 86400)
        return rules

    def setUp(self):
        from codex_auto_resume_advanced.control import sendnow
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.object(sendnow, "wake", return_value=True))
        self.bridge = Bridge(Path(folder.name))
        self.addCleanup(self.bridge.close)

    def take(self, action, command, key, **options):
        card = self.bridge("advanced-resets", {})["result"]
        args = native_request(self.bridge, action, key, card=card, **options)
        reply = self.bridge("advanced-" + command, args)["result"]
        self.assertTrue(reply["done"], reply)
        return reply

    def test_add_and_cancel_a_message(self):
        key = "reset_message"
        PageCase.watched(self.bridge, key, state="armed")
        added = self.take("reset", "reset-add", key, thread=ac.THREAD, words="Example message")
        self.take("cancel", "reset-cancel", key, rule=str(added["rule"]))

    def test_add_use_and_resume_credit_rules(self):
        _, held = self.credit_rules(self.bridge)
        key = "reset_credit"
        self.take("reset", "reset-add", key)
        self.take("now", "credit-now", key)
        self.take("resume", "reset-go-on", key, rule=str(held))


if __name__ == "__main__":
    unittest.main()
