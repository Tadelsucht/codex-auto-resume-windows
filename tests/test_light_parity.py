"""The popup, panel and native window share light_states.json and light_causes.json.

car-window/src/hero.rs exercises every vector and locale, including the two
facts compared to the panel here in English and Korean.
"""
from __future__ import annotations

from functools import lru_cache
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from test_mcpui_v063 import NODE, run_javascript  # noqa: E402

from codex_auto_resume import brand, l10n, machine, runtime  # noqa: E402
from codex_auto_resume.mcp import panel as mcpui  # noqa: E402
from codex_auto_resume.ui import popup  # noqa: E402
from codex_auto_resume.ui.popup import model as popup_model  # noqa: E402

TABLE_PATH = ROOT / "tests" / "data" / "light_states.json"
TABLE = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
VECTORS = TABLE["vectors"]
NOW = TABLE["now"]
FACT_LANGUAGES = ("en", "ko")
SEPARATOR = "\x1f"


@lru_cache(maxsize=None)
def panel_answers():
    """Each vector through the panel's own code, at the table's `now` and read at it, with the page's own watcher
    pass: [word, light, {language: facts}]. Facts only where there is a status, as the panel is always handed one."""
    cases = [[vector["status"], vector["rows"]] for vector in VECTORS]
    catalogs = {language: l10n.catalog(language) for language in FACT_LANGUAGES}
    hold = re.search(r"^var CHECKING_HOLD = \d+;$", mcpui._SCRIPT, re.M).group(0)
    return run_javascript(["t", "fill", "activity", "due", "checkingRow", "attentionCause", "lightFor", "clockTime",
                           "stoppedFact", "heroFacts"], """
      var catalogs = %s;
      var now = %s;
      var out = %s.map(function (c) {
        var word = activity(c[0], c[1], now, now);
        var facts = {};
        if (c[0] !== null) {
          Object.keys(catalogs).forEach(function (language) {
            S = catalogs[language];
            facts[language] = heroFacts(c[0], word, c[1]);
          });
        }
        return [word, lightFor(c[0], word, c[1]), facts];
      });
      process.stdout.write(JSON.stringify(out));
    """ % (json.dumps(catalogs, ensure_ascii=False), json.dumps(NOW), json.dumps(cases)), prelude=hold)


# ------------------------------------------------------------------------------------------ the table
class TableTests(unittest.TestCase):
    """The table is the rule, so it is held to the product's own vocabularies first."""

    def test_every_vector_is_named_once_and_says_a_word_and_a_light(self):
        names = [vector["name"] for vector in VECTORS]
        self.assertEqual(len(names), len(set(names)))
        for vector in VECTORS:
            with self.subTest(vector["name"]):
                self.assertIn(vector["word"], popup.STATES)
                self.assertIn(vector["light"], brand.STATUS_FILL)
                self.assertNotEqual(vector["light"], "failed", "red is the icon's, never a header's (J14)")

    def test_the_light_is_the_word_except_for_a_watcher_not_known_to_run(self):
        """Not known to run: the status does not say it runs, or a row is held for a watcher that is not - the list
        and the status read a moment apart, and a light that moves beside "Watcher not running" would claim both."""
        held = []
        for vector in VECTORS:
            with self.subTest(vector["name"]):
                stopped = any("engine_unavailable" in row["overlays"] for row in vector["rows"] or ())
                said = (vector["status"] or {}).get("watcher_running") is True
                running = said and not stopped
                self.assertEqual(vector["light"], vector["word"] if running else "idle")
                if not running:
                    self.assertEqual(vector["word"], "attention")
                if said and stopped:
                    held.append(vector["name"])
        self.assertTrue(held, "the table holds a status that says the watcher runs beside a row held for it stopped")

    def test_every_word_and_light_the_rule_can_give_is_in_the_table(self):
        self.assertEqual({vector["word"] for vector in VECTORS}, set(popup.STATES))
        self.assertEqual({vector["light"] for vector in VECTORS}, set(popup.STATES) | {"idle"})

    def test_every_word_is_in_every_language(self):
        for locale in l10n.LOCALES:
            catalog = l10n._read(locale)
            for word in popup.STATES:
                with self.subTest(locale=locale, word=word):
                    self.assertTrue(catalog.get("activity." + word, "").strip())

    def test_the_rows_are_what_the_control_layer_describes(self):
        """Each row's code is the public code of its state (machine.public_code), its overlays are overlays the
        control layer writes, and a row waits exactly when its code is not one of `moving`."""
        moving = set(TABLE["moving"])
        self.assertEqual(moving, set(popup_model.MOVING_CODES))
        self.assertEqual(moving & set(machine.WAITING_CODES), set())
        for vector in VECTORS:
            for row in vector["rows"] or ():
                with self.subTest(vector=vector["name"], state=row["state"]):
                    codes = {machine.public_code(dict(row, last_error=error, queue_id=queue))
                             for error in (None, "queue_process_not_started") for queue in (None, "queue-entry")}
                    self.assertIn(row["code"], codes)
                    self.assertNotIn(row["state"], machine.TERMINAL)
                    self.assertEqual(row["code"] in moving, row["state"] not in machine.WAITING)
                    self.assertLessEqual(set(row["overlays"]), set(machine.OVERLAYS))

    def test_the_panel_parts_nowhere(self):
        """Until v0.6.10 the panel parted where a time had come: drawn once, with no clock, it said waiting where the
        others said checking (the critic's correction to F5), and a `panel` field said so. It reads the page's clock
        now (F3), and its one timer reads it again the moment a time a row carries comes, so no vector parts - and
        the table still holds the moments that used to. The panel's checking lasts one watcher pass from the later
        of the row's time and its reading (the reviewer on F3); every vector is read at `now`, so a row whose time
        came more than a pass before is still checking - which the table holds too."""
        for vector in VECTORS:
            with self.subTest(vector["name"]):
                self.assertNotIn("panel", vector)
        checking = [vector for vector in VECTORS if vector["word"] == "checking"]
        self.assertGreaterEqual(len(checking), 3)
        self.assertTrue(any(row["eligible_at"] == NOW for vector in checking for row in vector["rows"]),
                        "a time that comes this very second is checking")
        self.assertTrue(any(NOW - row["eligible_at"] > runtime.DEFAULT_POLL
                            for vector in checking for row in vector["rows"] if row["eligible_at"] is not None),
                        "a reading of a time that came more than a pass before is checking, as the others say")

    def test_the_taskbar_keeps_its_red_and_no_header_shows_it(self):
        with_taskbar = [vector for vector in VECTORS if "taskbar" in vector]
        red = [vector for vector in with_taskbar if vector["taskbar"] == "failed"]
        self.assertTrue(red)
        for vector in red:
            self.assertTrue(vector["status"]["failure_unseen"])
            self.assertNotEqual(vector["light"], "failed")


# ------------------------------------------------------------------------------------------ the popup
class PopupTests(unittest.TestCase):
    def test_the_popup_says_each_vector_s_word_and_light(self):
        for vector in VECTORS:
            with self.subTest(vector["name"]):
                word = popup.activity(vector["status"], vector["rows"], NOW)
                self.assertEqual(word, vector["word"])
                self.assertEqual(popup.light_for(vector["status"], word, vector["rows"]), vector["light"])

    def test_the_view_it_draws_is_that_word_and_that_light(self):
        english = l10n.catalog("en")
        for vector in VECTORS:
            with self.subTest(vector["name"]):
                vm = popup.view_model(vector["rows"], vector["status"], english, NOW)
                self.assertEqual((vm["state"], vm["light"]), (vector["word"], vector["light"]))
                self.assertEqual(vm["state_text"], english["activity." + vector["word"]])


# ------------------------------------------------------------------------------------------ the panel
@unittest.skipUnless(NODE, "needs Node to run the panel's own code")
class PanelTests(unittest.TestCase):
    def test_the_panel_says_each_vector_s_word_and_light(self):
        answers = panel_answers()
        self.assertEqual(len(answers), len(VECTORS))
        for vector, (word, light, _) in zip(VECTORS, answers):
            with self.subTest(vector["name"]):
                self.assertEqual((word, light), (vector["word"], vector["light"]))

    def test_a_running_watcher_that_needs_a_person_says_why_and_not_that_recovery_is_on(self):
        english = l10n.catalog("en")
        for vector, (word, _, facts) in zip(VECTORS, panel_answers()):
            status = vector["status"]
            if word != "attention" or status is None:
                continue
            with self.subTest(vector["name"]):
                said = facts["en"]
                self.assertNotIn(english["status.recovery_on"], said)
                if status.get("watcher_running") is True:
                    self.assertEqual(len(said), 2)
                    self.assertNotIn(english["status.unknown"], said)
                    self.assertNotIn(english["status.recovery_idle"], said)


# ------------------------------------------------------------------------------------------ the window
@unittest.skipUnless(NODE, "needs Node to run the panel's own code")
class WindowTests(unittest.TestCase):
    def test_the_window_names_the_same_cause_as_the_panel(self):
        causes = json.loads(TABLE_PATH.with_name("light_causes.json").read_text(encoding="utf-8"))
        self.assertEqual(set(causes), {v["name"] for v in VECTORS if v["light"] == "attention"})
        for vector, (_, _, panel) in zip(VECTORS, panel_answers(), strict=True):
            if vector["light"] != "attention":
                continue
            for language in FACT_LANGUAGES:
                with self.subTest(vector=vector["name"], language=language):
                    catalog = l10n.catalog(language)
                    cause = catalog[causes[vector["name"]]]
                    self.assertEqual(cause, panel[language][0])
                    self.assertNotEqual(cause, catalog["status.recovery_on"])


if __name__ == "__main__":
    unittest.main()
