"""Run the native pending page's recorded requests through the control and engine.

car-window/src/actions/tests.rs checks both calls against these same bridge cases.
actions/usage.rs drives the clicks and pending/gaps.rs checks the explanation.
"""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from test_engine import T1, T2, TURN_A, TURN_B, Harness  # noqa: E402
from codex_auto_resume import config, control, controlcli, l10n  # noqa: E402
from codex_auto_resume.control import actions as control_actions  # noqa: E402
from codex_auto_resume.store.actions import RECHECKED  # noqa: E402


def recorded(command):
    path = Path(__file__).parent / "golden" / "bridge" / (command + ".json")
    return json.loads(path.read_text(encoding="utf-8"))


class Scene:
    """One usage-limited conversation waiting for a reset an hour ahead, on test_engine's harness, in a home of its own."""

    def __init__(self, folder: Path, threads=((T1, TURN_A),)):
        self.paths = config.Paths(folder / "home")
        self.paths.ensure()
        self.h = Harness(self.paths.state_dir)
        self.h.enable()
        self.reads = 0
        usage = self.h.backend.usage

        def counted():
            self.reads += 1
            return usage()
        self.h.backend.usage = counted
        for thread, turn in threads:
            self.h.home.fail_usage(thread, turn)
            self.h.backend.loaded_map[thread] = "loaded"
        self.h.tick()
        self.threads = [thread for thread, _turn in threads]
        self.key = self.h.record()["interruption_id"]
        for thread in self.threads:
            assert self.h.record(thread)["state"] == "waiting_reset" and self.h.record(thread)["reset_at"] > self.h.now

    def control(self):
        return control.Control(self.paths)

    def ask(self, command, payload):
        """The bridge's own dispatch, as the window's call reaches it, on the harness's clock with a watcher to wake."""
        with mock.patch.object(control_actions.WakeEvent, "signal", lambda _self: True), \
                mock.patch("time.time", lambda: self.h.now), \
                mock.patch("codex_auto_resume.rescan.judge_for", lambda _control: lambda _row, _kin: (RECHECKED, None)):
            # The rescan's judge stands in for the one that reads a Codex home: nothing here reads this machine's Codex.
            return controlcli.dispatch(self.control(), command, payload)

    def row(self):
        with mock.patch("time.time", lambda: self.h.now):
            (row,) = [row for row in self.control().list_pending() if row["thread_id"] == T1]
        return row

    def close(self):
        self.h.close()


def _cases(folder: Path) -> dict:
    """name -> (scene, the row as the control lists it, what a Dashboard Retry now answers for usage)."""
    found = {}
    for name in ("plain", "paused", "off", "held", "postponed", "observe"):
        scene = Scene(folder / name)
        store = scene.h.store
        if name == "paused":
            store.set_enabled(False, scene.h.now)
        elif name == "off":
            store.set_thread_enabled(T1, False, actor="gui")
        elif name == "held":
            store.hold_waiting([scene.key], "ask", scene.h.now)
        elif name == "postponed":
            store.postpone(scene.key, T1, scene.h.now + 7200, scene.h.now)
        elif name == "observe":
            store.set_observe_only(True)
        row = scene.row()
        answer = scene.ask("retry-now", {"interruption_id": scene.key})
        found[name] = (scene, row, answer)
    return found


class CheckOneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        work = Path(cls.folder.name)
        cls.cases = _cases(work / "cases")
        # The click's scene: a fresh one, untouched by a Retry now.
        cls.scene = Scene(work / "click")
        cls.rescan_scene = Scene(work / "rescan", ((T1, TURN_A), (T2, TURN_B)))

    @classmethod
    def tearDownClass(cls):
        for scene, _row, _answer in cls.cases.values():
            scene.close()
        cls.scene.close()
        cls.rescan_scene.close()
        cls.folder.cleanup()

    def test_it_is_offered_on_a_usage_reset_ahead_and_the_click_asks_for_a_reading(self):
        """Fails with CanRetryNow's old rule: every reset ahead greyed the button beta.2's reading is behind."""
        self.assertEqual(self.cases["plain"][2]["result"]["usage_check"], "asked")

    def test_it_is_not_offered_where_the_reason_is_in_view_and_the_control_asks_nothing_there(self):
        for name, expected in (("paused", "paused"), ("off", "conversation_off"), ("held", None), ("postponed", None)):
            with self.subTest(name):
                self.assertEqual(self.cases[name][2]["result"]["usage_check"], expected)
                self.assertEqual(self.cases[name][0].h.store.usage_checks_asked(self.cases[name][0].h.now), {})

    def test_under_observe_only_it_is_offered_and_the_answer_says_why_nothing_was_read(self):
        self.assertEqual(self.cases["observe"][2]["result"]["usage_check"], "observe_only")

    def test_the_windows_own_click_reaches_the_engines_usage_read(self):
        call = recorded("retry-now")
        self.assertEqual(set(call["cases"][0]["argument"]), {"interruption_id"})
        reply = self.scene.ask(call["command"], {"interruption_id": self.scene.key})
        self.assertEqual(reply["result"]["usage_check"], "asked")
        before = self.scene.reads
        self.scene.h.tick(advance=1)
        self.assertEqual(self.scene.reads - before, 1, "read once, at the look the click asked for")
        self.assertEqual(len(self.scene.h.backend.send_calls), 1, "Codex said the limit lifted: it went on")

    def test_rescan_is_offered_asks_first_and_says_it_reads_usage_once(self):
        english = l10n.catalog("en")
        self.assertEqual(english["action.rescan"], "Rescan")
        self.assertIn("read Codex's usage once", english["confirm.rescan"])
        self.assertIn("{n}", english["rescan.usage_asked"])

    def test_rescan_says_why_no_usage_was_read_under_a_pause(self):
        paused = self.cases["paused"][0].ask("rescan", {})
        self.assertEqual(paused["result"]["usage_check"], "paused")
        self.assertTrue(l10n.catalog("en")["retry.not_checked.paused"])

    def test_the_windows_rescan_reaches_one_usage_read_for_every_waiting_recovery(self):
        call = recorded("rescan")
        self.assertIsNone(call["cases"][0]["argument"])
        reply = self.rescan_scene.ask(call["command"], {})
        self.assertEqual((reply["result"]["usage_check"], reply["result"]["usage_asked"]), ("asked", 2))
        before = self.rescan_scene.reads
        self.rescan_scene.h.tick(advance=1)
        self.assertEqual(self.rescan_scene.reads - before, 1, "one reading for both")
        for thread in self.rescan_scene.threads:
            self.assertLess(self.rescan_scene.h.record(thread)["reset_at"], self.rescan_scene.h.now + 1)

if __name__ == "__main__":
    unittest.main()
