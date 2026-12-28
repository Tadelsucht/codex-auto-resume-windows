from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advancedcase as ac
from pagecase import Bridge, PageCase, native_request
from codex_auto_resume_advanced.control import sendnow

THREAD = "00000001-0000-7000-8000-000000000001"

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_only_new_messages_while_enabled(self):
        source = (WINDOW / "editor.rs").read_text(encoding="utf-8")
        self.assertIn('steer: edit.is_none()', source)
        self.assertIn('get(m, "id") == "steer_send" && get(m, "state") == "armed"', source)
        self.assertIn('if !self.steer || self.id.is_some()', source)
        self.assertIn('return Some(("advanced-steer", a))', source)

    def test_warning_and_dedicated_button(self):
        source = (WINDOW / "compose.rs").read_text(encoding="utf-8")
        self.assertIn('c.w("editor.steer.warning")', source)
        self.assertIn('"editor.steer.send"', source)

    def test_history_includes_the_outcome_and_words(self):
        source = (WINDOW / "joined.rs").read_text(encoding="utf-8")
        self.assertIn('maps(&self.prompts, "steers")', source)
        self.assertIn('self.w(&format!("steer.reason.{why}"))', source)
        self.assertIn('self.w(&format!("steer.note.{state}"))', source)
        self.assertIn('self.w("steer.sent").replace("{words}", &words)', source)
        self.assertIn('c.w(&format!("steer.state.{state}"))', source)


class BridgeTests(unittest.TestCase):
    def test_only_the_running_turn_accepts_the_editors_three_fields(self):
        from codex_auto_resume_advanced.codex import inuse
        from codex_auto_resume_advanced.control import steer
        with tempfile.TemporaryDirectory() as folder, patch.object(inuse, "home", return_value=Path(folder)), \
                patch.object(sendnow, "wake", return_value=True) as wake:
            bridge = Bridge(Path(folder))
            try:
                PageCase.watched(bridge, "prompt_queue", state="armed")
                PageCase.watched(bridge, "steer_send", state="armed")
                words = "Check the parser again."
                card = bridge("advanced-prompts", {})["result"]
                args = native_request(bridge, "steer", "prompt_queue", thread=THREAD, words=words, now=ac.NOW,
                                      card=card)
                self.assertEqual(args, {"thread_id": THREAD, "words": words, "generation": card["generation"]})
                with patch.object(steer, "latest_status", return_value="completed"):
                    self.assertEqual(bridge("advanced-steer", args)["result"]["refusal"], "no_turn_running")
                wake.assert_not_called()
                with patch.object(steer, "latest_status", return_value="inProgress"):
                    made = bridge("advanced-steer", args)["result"]
                self.assertTrue(made["done"], made)
                self.assertEqual([(row["thread_id"], row["words"]) for row in made["steers"]], [(THREAD, words)])
                wake.assert_called_once_with(bridge.paths)
            finally:
                bridge.close()


if __name__ == "__main__":
    unittest.main()
