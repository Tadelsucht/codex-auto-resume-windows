from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest
KEY = "page.anchor.needs_occasion"
TIME_OFF, SWITCH_ON, SWITCH_OFF = 1, 1, 2  # a time off is 1; a switch is on at 1 and off at 2
LOCALES = ("ar", "cs", "de", "en", "es", "fa", "fr", "he", "hu", "id", "it", "ja", "ko", "pl", "pt-BR", "ru", "th", "tr", "uk",
           "vi", "zh-CN", "zh-TW")

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_the_hint_requires_no_time_and_an_explicit_off(self):
        source = (WINDOW / "status.rs").read_text(encoding="utf-8")
        self.assertIn('get(m, "state") == "armed"', source)
        self.assertIn('get(o, "key").starts_with("anchor_at_") && int(o, "value") >= 2', source)
        self.assertIn('get(o, "key") == "anchor_after_reset" && int(o, "value") == 2', source)
        self.assertIn('self.w("anchor.needs_occasion")', source)


class WordsTests(unittest.TestCase):
    def test_the_line_is_in_all_catalogs_and_names_the_options_by_their_own_words(self):
        from codex_auto_resume_advanced import statement
        catalogs = Path(statement.__file__).parent / "locales"
        self.assertEqual(sorted(path.stem for path in catalogs.glob("*.json")), sorted(LOCALES))
        for locale in LOCALES:
            with self.subTest(locale):
                words = json.loads((catalogs / (locale + ".json")).read_text(encoding="utf-8"))
                line = words[KEY]
                self.assertTrue(line.strip())
                if locale != "en":
                    self.assertNotEqual(line, json.loads((catalogs / "en.json").read_text(encoding="utf-8"))[KEY])
                label = words["page.option.anchor_after_reset"]
                self.assertIn(label, line, "names Start right after a reset as the catalog does")
        self.assertIn(statement.PAGE_PREFIX + "anchor.needs_occasion", statement.PAGE_KEYS)


if __name__ == "__main__":
    unittest.main()

