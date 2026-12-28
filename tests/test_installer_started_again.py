"""An update or repair distinguishes a restart from a watcher deliberately left stopped."""
from __future__ import annotations

import json
from pathlib import Path
import unittest

from test_installer import block
import test_installer_left_stopped as left_stopped  # the module, not its TestCase: a TestCase named here is
from test_installer_left_stopped import INSTALL, left_stopped_line  # discovered again under this module's name
from setup_native import CRATES, source

from codex_auto_resume import l10n

ROOT = Path(__file__).resolve().parents[1]
LOCALES = ROOT / "src" / "codex_auto_resume" / "locales"
KEY = "installer.done.started_again"
LEFT_KEY = "installer.done.left_stopped"


def started_again_line() -> str:
    marker = 'self.started_again |= s.starts_with("'
    lines = source("lines")
    start = lines.index(marker) + len(marker)
    return lines[start:lines.index('")', start)]


def catalog(locale: str) -> dict:
    return json.loads((LOCALES / ("%s.json" % locale)).read_text(encoding="utf-8"))


class LastWords:
    """install.ps1's last word as it prints, for a watcher in each state. A plain class borrowing LastWordTests' script
    runner: none of its tests run again here."""

    run_script = left_stopped.LastWordTests.run_script
    WORD = left_stopped.LastWordTests.WORD

    def last_word(self, *, again=False, left=False, repair=False):
        text = INSTALL.read_text(encoding="utf-8")
        stubs = ("function Invoke-Setup { param([string[]]$Arguments)\n"
                 "    $global:LASTEXITCODE = 0; return 0 }\n"
                 "function Open-ClosedDashboard { param([switch]$Updated) }\n")
        flag = lambda value: "$true" if value else "$false"   # noqa: E731
        script = ("$script:Failed = $false\n$upgrade = $true\n$repair = %s\n$watcherUnconfirmed = $false\n"
                  "$previousWatcherStillRunning = $false\n$watcherLeftStopped = %s\n$watcherStartedAgain = %s\n"
                  % (flag(repair), flag(left), flag(again)) + stubs + block(text, *self.WORD))
        done = self.run_script(script)
        if done.returncode != 0:
            raise AssertionError(done.stdout + done.stderr)
        return done.stdout


class SourceTests(unittest.TestCase):
    def test_the_line_is_the_start_of_install_ps1s_started_again_line_and_of_no_other(self):
        line = started_again_line()
        for repair in (False, True):
            said = LastWords().last_word(again=True, repair=repair).splitlines()
            with self.subTest(repair=repair):
                self.assertEqual(len([each for each in said if each.strip().startswith(line)]), 1, said)
        for other, kwargs in (("left stopped", {"left": True}), ("running", {}), ("repair left", {"left": True, "repair": True})):
            with self.subTest(other=other):
                self.assertFalse(any(each.strip().startswith(line) for each in LastWords().last_word(**kwargs).splitlines()))

    def test_neither_line_starts_with_the_other(self):
        again, left = started_again_line(), left_stopped_line()
        self.assertFalse(again.startswith(left) or left.startswith(again))

    def test_the_line_is_the_one_install_ps1_prints_before_update_or_repair(self):
        text = INSTALL.read_text(encoding="utf-8")
        self.assertIn("Write-Host ('" + started_again_line() + "' + $what", text)

    def test_the_finish_page_shows_the_box_for_the_line_and_never_beside_the_left_stopped_one(self):
        pages = source("pages")
        self.assertRegex(pages, r'if ok && n.left_stopped \{\s+r.call\(say\("left_stopped"\)\)\s+\}'
                                r' else if ok && n.started_again \{\s+r.call\(say\("started_again"\)\)')
        words = CRATES / "car-words" / "locales" / "en.json"
        self.assertEqual(json.loads(words.read_text(encoding="utf-8"))[KEY], catalog("en")[KEY])

    def test_the_light_is_the_running_watchers_not_the_stopped_ones(self):
        self.assertIn("self.flow.mode != Mode::Uninstall && !n.unconfirmed && !n.left_stopped", source("window"))


class CatalogTests(unittest.TestCase):
    def test_every_catalog_says_it(self):
        english = catalog("en")[KEY]
        self.assertTrue(english.startswith("The watcher had ended unexpectedly"), english)
        for locale in l10n.LOCALES:
            with self.subTest(locale=locale):
                own = catalog(locale)
                self.assertIn(KEY, own)
                self.assertTrue(own[KEY].strip())
                self.assertEqual(l10n.placeholders(own[KEY]), l10n.placeholders(english))
                if locale != "en":
                    self.assertNotEqual(own[KEY], english, "translated, not English left in")

    def test_it_is_one_sentence_beside_the_left_stopped_one_in_the_catalogs_own_word_for_the_watcher(self):
        # The word for the watcher the same catalog's left-stopped sentence uses (its first words).
        for locale in l10n.LOCALES:
            if locale == "en":
                continue
            own = catalog(locale)
            with self.subTest(locale=locale):
                self.assertLess(len(own[KEY]), len(own[LEFT_KEY]), "shorter than the left-stopped box")
                self.assertEqual(own[KEY].count("\n"), 0)

    def test_the_korean_words_use_the_products_own_watcher_word(self):
        ko = catalog("ko")[KEY]
        self.assertIn("워처", ko)
        self.assertNotIn("감시기", ko)
        self.assertNotIn("에디션", ko)

    def test_each_catalog_keeps_its_key_order_and_has_the_key_after_left_stopped(self):
        for locale in l10n.LOCALES:
            with self.subTest(locale=locale):
                keys = list(json.loads((LOCALES / ("%s.json" % locale)).read_text(encoding="utf-8")))
                self.assertEqual(keys.index(KEY), keys.index(LEFT_KEY) + 1)
