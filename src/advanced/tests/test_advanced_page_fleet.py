from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import advancedcase as ac  # noqa: E402
from codex_auto_resume_advanced import statement  # noqa: E402
from codex_auto_resume_advanced.engine import fleet  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_read_only_when_enabled_and_due(self):
        source = (WINDOW / "fleet.rs").read_text(encoding="utf-8")
        self.assertIn('let enabled = status(d).is_some_and(|m| yes(m, "fleet_on"));', source)
        self.assertIn('if enabled && !self.reading && due(d.now, self.next, 60.)', source)
        self.assertIn('call("advanced-fleet", Map::new(), false)', source)

    def test_save_requires_the_folder_and_alias(self):
        source = (WINDOW / "fleet.rs").read_text(encoding="utf-8")
        self.assertIn('!self.fleet_value(m, "fleet.alias").trim().is_empty()', source)
        self.assertIn('&& !typed(self.fleet_value(m, "fleet.folder")).is_empty()', source)
        self.assertIn('"advanced-fleet-save"', source)
        self.assertIn('c.w("fleet.off_note")', source)


class CardSourceTests(unittest.TestCase):
    def test_every_word_is_a_page_key_in_every_catalog_and_says_the_same_in_english(self):
        card = (WINDOW / "fleet.rs").read_text(encoding="utf-8")
        english = statement.CATALOGS.catalog("en")
        keys = {key for key in english if key.startswith("page.fleet.")}
        self.assertGreaterEqual(len(keys), 25)
        for key in keys:
            self.assertIn(key, statement.PAGE_KEYS)
            self.assertTrue(english[key].strip())
        for key in re.findall(r'"(fleet\.[a-z_.]+)"', card):
            if not key.endswith("."):
                self.assertIn("page." + key, keys)
        directory = ac.ROOT / "src/advanced/src/codex_auto_resume_advanced/locales"
        for locale in directory.glob("*.json"):
            words = json.loads(locale.read_text(encoding="utf-8"))
            for key in keys:
                self.assertTrue(words.get(key, "").strip(), (locale.name, key))

    def test_it_says_each_word_the_engine_can_stand_on(self):
        card = (WINDOW / "fleet.rs").read_text(encoding="utf-8")
        for word in (fleet.UNSET,) + fleet.WAITING_WORDS:
            self.assertIn(f'"{word}"', card)


if __name__ == "__main__":
    unittest.main()
