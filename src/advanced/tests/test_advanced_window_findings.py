"""The card and paste probes live in car-adv-window.

PageTests' two selection scenarios run in work_tests/checked_rows.rs,
the landing scenario in work_tests/opening.rs and the file-age scenario
in pictures_tests.rs. Keep the listing, wiring and language checks here.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import advancedcase as ac  # noqa: E402
from codex_auto_resume.domain.plug import Point  # noqa: E402
from codex_auto_resume_advanced import arming, registry  # noqa: E402
from codex_auto_resume_advanced.vocabulary import Actor, Refusal  # noqa: E402
ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"
# Those at no point that pays for a send of a record: each states so here, so a new capability is decided on purpose.
NO_CONTINUATION = {
    "account_switch", "codex_retry_settings", "crash_restart", "empty_response", "every_conversation", "fleet_view",
    "idle_update_check", "keep_going", "local_api", "open_to_send", "parallel_dispatch", "power_after_tasks", "push_notices",
    "reset_message", "start_with_codex", "status_feed", "steer_send", "stop_hook_continuation", "telegram_remote",
    "usage_analytics", "usage_meter", "usage_pause", "usage_wrap_up", "wake_for_reset", "window_anchor",
    # An action, and the one that is itself a resend.
    "python_choice", "compat_report", "local_api_actions", "local_api_lan", "long_reset_message", "open_codex_button", "telegram_continue",
    "once_more_when_unsure"}


class SendAgainOfferedTests(ac.AdvancedCase):
    """Also send again when unsure... is a button that can do something, or it is not there."""

    def test_every_capability_states_it_correctly(self):
        # Every one the module defines, those a measurement has not offered yet (registry.offered) too.
        every = [value for value in vars(registry).values() if isinstance(value, registry.CapabilityDef)]
        self.assertEqual({definition.id for definition in every if not arming.offers_send_again(definition)},
                         NO_CONTINUATION)

    def keep(self, runtime, capability, send_again):
        return runtime.arming.set_keep_on(capability, True, send_again=send_again, generation=runtime.state.meta()["generation"],
                                          confirmed=["keep_on", "send_again"] if send_again else ["keep_on"],
                                          actor=Actor.DASHBOARD)

    def quiet_runtime(self):
        quiet = ac.definition(id="test_look", points=frozenset({Point.TICK}), journal_prefix="tl")
        where = tempfile.TemporaryDirectory()
        self.addCleanup(where.cleanup)
        self.catalogs = ac.catalogs(where.name, ac.definition(), quiet)
        return self.runtime(ac.definition(), quiet)

    def test_set_keep_on_refuses_it_for_one_that_sends_no_continuation(self):
        runtime = self.quiet_runtime()
        self.assertTrue(self.arm(runtime, capability="test_look", state="armed")["done"])
        self.assertTrue(self.keep(runtime, "test_look", False)["done"])
        self.assertEqual(self.keep(runtime, "test_look", True)["refusal"], Refusal.INVALID_REQUEST)
        self.assertFalse(runtime.state.arming()["test_look"]["send_again"])

    def test_the_listing_says_which(self):
        runtime = self.quiet_runtime()
        said = {item["id"]: item["send_again_offered"] for item in runtime.arming.listing()["capabilities"]}
        self.assertEqual(said, {"test_wake": True, "test_look": False})

    def test_a_row_already_holding_it_keeps_working(self):
        runtime = self.quiet_runtime()
        self.assertTrue(self.arm(runtime, capability="test_look", state="armed")["done"])
        self.assertTrue(self.keep(runtime, "test_look", False)["done"])
        runtime.state.set_keep_on("test_look", True, send_again=True, actor=Actor.DASHBOARD,
                                  generation=runtime.state.meta()["generation"], at=ac.NOW)
        self.assertTrue(self.keep(runtime, "test_look", True)["done"], "the row as it is, confirmed again")
        self.assertTrue(runtime.state.arming()["test_look"]["send_again"])
        let_go = runtime.arming.set_keep_on("test_look", False, send_again=False, generation=None, actor=Actor.DASHBOARD)
        self.assertTrue(let_go["done"])
        self.assertFalse(runtime.state.arming()["test_look"]["send_again"])

    def test_the_window_asks_the_listing(self):
        source = (WINDOW / "keep_on.rs").read_text(encoding="utf-8")
        self.assertIn('kept(m) && !yes(m, "send_again") && yes(m, "send_again_offered")', source)


class PastedSweepTests(unittest.TestCase):
    def test_it_runs_when_the_editor_opens(self):
        source = (WINDOW / "editor.rs").read_text(encoding="utf-8")
        opening = source.split("impl Editor {", 1)[1].split("pub fn open(", 1)[1].split("\n    }", 1)[0]
        self.assertIn("if !cfg!(test) {", opening)
        self.assertLess(opening.index("ui.shelf.borrow().sweep();"), opening.index("out.push(ui.ask("))
        self.assertIn("const DAY: Duration = Duration::from_secs(24 * 60 * 60);",
                      (WINDOW / "pictures.rs").read_text(encoding="utf-8"))


class KoreanRegisterTests(unittest.TestCase):
    def test_the_two_accounts_help_lines_speak_to_the_person_alike(self):
        words = json.loads((ROOT / "src" / "advanced" / "src" / "codex_auto_resume_advanced" / "locales" / "ko.json")
                           .read_text(encoding="utf-8"))
        # The language review of v0.6.23 wrote both with \ubcf8\uc778\uc758 ("your own") where they had \ub2f9\uc2e0\uc758;
        # what is held is that they start alike.
        self.assertEqual(words["page.accounts.help"].split()[0], "\ubcf8\uc778\uc758")
        self.assertEqual(words["page.accounts.help_switch"].split()[0], words["page.accounts.help"].split()[0])


if __name__ == "__main__":
    unittest.main()
