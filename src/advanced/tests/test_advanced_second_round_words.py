from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import advancedcase as ac  # noqa: E402
from codex_auto_resume_advanced import statement  # noqa: E402
from codex_auto_resume_advanced.codex import swap  # noqa: E402
from codex_auto_resume_advanced.registry import USAGE_PAUSE  # noqa: E402

LOCALES = ac.ROOT / "src" / "advanced" / "src" / "codex_auto_resume_advanced" / "locales"
PAUSE_WORDS, UNVERIFIED_WORDS = "page.pause_limits", "page.accounts.switch_unverified"



ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_the_bound_replaces_daily_numbers(self):
        source = (WINDOW / "frame.rs").read_text(encoding="utf-8")
        self.assertIn('"usage_pause" => Some(c.w("pause_limits"))', source)
        self.assertIn('if let Some(s) = special {\n            line(v, limits, s, Token::Secondary)\n        } else', source)

    def test_unverified_is_distinct_from_undone(self):
        source = (WINDOW / "accounts.rs").read_text(encoding="utf-8")
        self.assertIn('"unverified" => Some("switch_unverified")', source)
        self.assertIn('_ => Some("switch_undone")', source)
        self.assertIn('&format!("accounts.{k}")', source)
        self.assertIn('self.mask(m, "switch_mask")', source)


def catalogs():
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in sorted(LOCALES.glob("*.json"))}


class StopNearALimitSaysItsOwnBound(unittest.TestCase):
    def test_its_listing_says_no_ceiling_counts_its_sends(self):
        """Fails with `sends` left to its points: GATES made it True, and the page showed 1 and 1 as limits."""
        self.assertIs(USAGE_PAUSE.sends, False)

    def test_the_bound_is_said_in_every_language(self):
        found = catalogs()
        self.assertEqual(len(found), 22)
        english = found["en"][PAUSE_WORDS]
        self.assertEqual(english, statement.CATALOGS.catalog("en")[PAUSE_WORDS])
        for locale, words in found.items():
            with self.subTest(locale=locale):
                self.assertTrue(words.get(PAUSE_WORDS))
                if locale != "en":
                    self.assertNotEqual(words[PAUSE_WORDS], english)
        self.assertIn(PAUSE_WORDS, statement.PAGE_KEYS)


class AnUnverifiedSwitchSaysSo(unittest.TestCase):
    def test_the_words_name_the_account_in_every_language(self):
        found = catalogs()
        self.assertEqual(found["en"][UNVERIFIED_WORDS], statement.CATALOGS.catalog("en")[UNVERIFIED_WORDS])
        self.assertEqual(swap.UNVERIFIED, "unverified")
        for locale, words in found.items():
            with self.subTest(locale=locale):
                self.assertIn("{account}", words[UNVERIFIED_WORDS])
        self.assertIn(UNVERIFIED_WORDS, statement.PAGE_KEYS)


if __name__ == "__main__":
    unittest.main()
