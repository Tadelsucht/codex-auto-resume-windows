from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import advancedcase as ac  # noqa: E402
import tempfile
from pagecase import Bridge, PageCase
from codex_auto_resume_advanced.control import follow  # noqa: E402
from test_advanced_prompt_follow import RECOVERY, TURN, cut, marked  # noqa: E402

RECORD = "ab" * 32

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_only_exact_link_claims_delivery_started_the_turn(self):
        source = (WINDOW / "follow.rs").read_text(encoding="utf-8")
        self.assertIn('k @ ("exact" | "time") => k', source)
        self.assertIn('self.w(&format!("follow.link.{link}"))', source)
        self.assertIn('self.w(if link == "exact"', source)
        self.assertIn('"follow.delivered_turn"', source)
        self.assertIn('"follow.delivered"', source)
        self.assertIn('self.w("follow.cut")', source)
        self.assertIn('self.w("follow.reset")', source)
        self.assertIn('self.w("follow.recovery")', source)
        self.assertIn('add(0., self.w(&format!("follow.end.{end}")))', source)


class FollowTests(unittest.TestCase):
    def test_the_bridge_links_both_recoveries_and_distinguishes_a_link_by_time(self):
        for linked in ("exact", "time"):
            with self.subTest(linked=linked), tempfile.TemporaryDirectory() as home:
                bridge = Bridge(Path(home))
                try:
                    answer = self.made(bridge, linked)
                    self.assertEqual(answer["link"], linked)
                    if linked == "exact":
                        self.assertEqual([step["turn_id"] for step in answer["steps"]], [TURN, RECOVERY])
                        self.assertEqual(answer["end"], "waiting")
                finally:
                    bridge.close()

    @staticmethod
    def made(bridge, linked):
        PageCase.watched(bridge, "prompt_queue", state="armed")
        thread = ac.THREAD
        added = bridge("advanced-prompt-add", {"thread_id": thread, "words": "already delivered", "trigger": "at_time",
                                               "at": ac.NOW + 7200, "while_running": "wait",
                                               "generation": bridge("advanced-list", {})["result"]["generation"]})
        prompt = added["result"]["prompt"]
        state = bridge.plug.runtime.state
        state.change_prompt(prompt, state="done", reason="delivered", record_id=RECORD, sent_at=ac.NOW - 120,
                            finished_at=ac.NOW - 60)
        first = cut(TURN, "recovered", thread=thread, started=ac.NOW - 119, detected=ac.NOW + 600, recovery=RECOVERY,
                    outcome=ac.NOW + 4800)
        second = cut(RECOVERY, "waiting_reset", thread=thread, started=ac.NOW + 4500, detected=ac.NOW + 5000,
                     parent=first["interruption_id"], limit="10080m")
        found = [marked(TURN, "failed")] if linked == "exact" else None
        with patch.object(follow, "_records", lambda runtime, wanted: [first, second] if wanted == thread else []):
            return follow.view(bridge.plug.runtime, prompt, reader=lambda wanted, record: found)


if __name__ == "__main__":
    unittest.main()
