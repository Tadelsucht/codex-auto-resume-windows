"""The three blocks measured by the Rust welcome-disc audit have both lines in every locale."""
import json
import unittest

from codex_auto_resume import l10n
from setup_native import source


class WelcomeDiscTests(unittest.TestCase):
    def test_each_number_has_a_heading_and_help_in_every_locale(self):
        pages = source("pages")
        self.assertIn('for (i, k) in ["notices", "resumes", "message"].into_iter().enumerate()', pages)
        self.assertIn('Item::Point(i as u8 + 1, s(&format!("{name}_help")))', pages)
        for locale in l10n.LOCALES:
            words = json.loads((l10n.DIRECTORY / (locale + ".json")).read_text(encoding="utf-8"))
            for step in ("notices", "resumes", "message"):
                with self.subTest(locale=locale, step=step):
                    key = "installer.welcome." + step
                    self.assertTrue(words[key].strip())
                    self.assertTrue(words[key + "_help"].strip())
