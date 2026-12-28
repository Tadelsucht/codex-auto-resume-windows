"""The panel and watcher use the same waits, warning thresholds and attempt counts as the native window."""

import json
import unittest

from codex_auto_resume import ladder, settings
from test_mcpui_v064 import ENGLISH, NODE, THREAD, run_page, say, snapshot

CUSTOM = ["m2", "m30", "h1", "h3", "h6"]
LIMITS = {"defaults": {"max_recovery_attempts": 4, "max_no_progress": 3, "max_chain_continuations": 6},
          "at_high": {"max_recovery_attempts": 8, "max_no_progress": 5, "max_chain_continuations": 8},
          "attempts_high": {"max_recovery_attempts": 9, "max_no_progress": 3, "max_chain_continuations": 6},
          "chain_high": {"max_recovery_attempts": 4, "max_no_progress": 3, "max_chain_continuations": 9}}


class WaitsTests(unittest.TestCase):
    """Keep Python aligned with car-window/src/settings/held_tests.rs."""

    def test_the_preview_is_ladders_for_every_preset_and_for_a_custom_pick(self):
        expected = {
            "conservative": [15, 915, 915, 915, 915],
            "normal": [5, 905, 905, 905, 905],
            "aggressive": [3, 903, 903, 903, 903],
        }
        self.assertEqual(set(settings.RETRY_TIMING), set(expected))
        for timing, waits in expected.items():
            self.assertEqual(ladder.preview({"retry_timing": timing}), waits)
        custom = dict(settings.defaults(), retry_timing="custom",
                      **{field: wait for field, wait in zip(ladder.STEP_FIELDS, CUSTOM)})
        self.assertEqual(ladder.preview(custom), [120, 1800, 3600, 10800, 21600])

    def test_the_notice_shows_only_above_a_high(self):
        self.assertEqual({name: bool(settings.high_limits(values)) for name, values in LIMITS.items()},
                         {"defaults": False, "at_high": False, "attempts_high": True, "chain_high": True})


def spoken(seconds) -> str:
    """A wait as the page writes it in English, from the catalog's own words."""
    total = int(round(seconds))
    if total < 60:
        return ENGLISH["time.seconds"].replace("{n}", str(total))
    if total < 3600:
        rest = (" " + ENGLISH["time.seconds"].replace("{n}", str(total % 60))) if total % 60 else ""
        return ENGLISH["time.minutes"].replace("{n}", str(total // 60)) + rest
    rest = (" " + ENGLISH["time.minutes"].replace("{n}", str(total % 3600 // 60))) if total % 3600 >= 60 else ""
    return ENGLISH["time.hours"].replace("{n}", str(total // 3600)) + rest


SHOWN = """(function () {
  var waits = ROOT_NODE.all(function (n) { return n.tagName === 'p' && n.textContent.indexOf(%s) === 0; });
  var high = ROOT_NODE.all(function (n) { return n.className === 'callout' && n.textContent === %s; });
  var meta = ROOT_NODE.all(function (n) { return n.className === 'prow-meta'; });
  return {waits: waits.map(function (n) { return n.textContent; }),
          high: high.map(function (n) { return !n.hidden; }),
          meta: meta.map(function (n) { return n.textContent; })};
})()""" % (json.dumps(ENGLISH["retry.preview"].split("{waits}")[0]), json.dumps(ENGLISH["warn.high_limits"]))


@unittest.skipUnless(NODE, "needs Node to run the panel's own code")
class PanelTests(unittest.TestCase):
    def shown(self, data):
        return run_page(say(SHOWN), data=data)

    def line(self, values, jitter=False):
        line = ENGLISH["retry.preview"].replace("{waits}", " · ".join(map(spoken, ladder.preview(values))))
        return line + (" " + ENGLISH["retry.preview_jitter"] if jitter else "")

    def test_the_waits_line_says_what_ladder_says(self):
        for timing in settings.RETRY_TIMING:
            with self.subTest(timing):
                self.assertEqual(self.shown(snapshot(retry_timing=timing))["waits"],
                                 [self.line({"retry_timing": timing})])
        custom = dict(retry_timing="custom", retry_jitter=True,
                      **{field: wait for field, wait in zip(ladder.STEP_FIELDS, CUSTOM)})
        self.assertEqual(self.shown(snapshot(**custom))["waits"], [self.line(custom, jitter=True)])

    def test_the_high_notice_shows_only_above_a_high(self):
        self.assertEqual(self.shown(snapshot())["high"], [False])
        self.assertEqual(self.shown(snapshot(max_recovery_attempts=9))["high"], [True])
        self.assertEqual(self.shown(snapshot(max_chain_continuations=8))["high"], [False])

    def test_a_pending_row_keeps_the_count_beside_the_limit_and_the_tokens(self):
        data = snapshot()
        data["pending"] = [{"thread_id": THREAD, "interruption_id": "a" * 64, "code": "scheduled",
                            "category": "server_5xx", "thread_enabled": True, "overlays": [],
                            "name": "example-project", "eligible_at": None, "recovery_attempts": 19,
                            "attempt_limit": 6, "context_tokens": 182000}]
        meta = self.shown(data)["meta"]
        self.assertEqual(len(meta), 1)
        self.assertIn(ENGLISH["panel.col_attempts"] + " 19/6", meta[0])
        self.assertIn(ENGLISH["pending.tokens"].replace("{n}", "182,000"), meta[0])


if __name__ == "__main__":
    unittest.main()
