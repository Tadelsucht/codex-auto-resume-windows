from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import advancedcase as ac  # noqa: E402
from codex_auto_resume_advanced import statement, surfaces  # noqa: E402
from codex_auto_resume_advanced.vocabulary import BridgeCommand  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_only_the_open_card_with_a_listing_or_kept_profiles_is_drawn(self):
        source = (WINDOW / "accounts.rs").read_text(encoding="utf-8")
        self.assertIn('if !matches!(self.open.as_str(), ACCOUNT | AUTO)', source)
        self.assertIn('let m = self.cards.get("advanced-accounts")?', source)
        self.assertIn('(standing(self.row()?) || !items(m, "profiles").is_empty())', source)
        self.assertIn('self.accounts.meters.retain(m)', source)


class CardSourceTests(unittest.TestCase):
    def test_every_word_is_a_page_key_in_every_catalog(self):
        card = (WINDOW / "accounts.rs").read_text(encoding="utf-8")
        used = {"page." + k for k in re.findall(r'"(accounts\.[a-z_.]+)"', card)}
        self.assertTrue({"page.accounts.title", "page.accounts.not_file", "page.accounts.add", "page.accounts.save",
                         "page.accounts.delete", "page.accounts.delete_all"} <= used)
        for key in sorted(used):
            with self.subTest(key):
                # Seat acctmask: and #74's note under Show full email addresses, a page key the Rust build adds
                # (DECISIONS.md "Issue #74: saved accounts told apart under the mask, ..."; tests/tag_amendments.json).
                self.assertIn(key, statement.PAGE_KEYS + ("page.option.full_email_note",))
                for locale_file in sorted((ac.ROOT / "src" / "advanced" / "src" / "codex_auto_resume_advanced" / "locales")
                                          .glob("*.json")):
                    words = json.loads(locale_file.read_text(encoding="utf-8"))
                    self.assertTrue(words.get(key, "").strip(), locale_file.name)

    def test_every_command_it_sends_is_answered_with_the_arguments_the_bridge_takes(self):
        card = (WINDOW / "accounts.rs").read_text(encoding="utf-8")
        sent = set(re.findall(r'"(advanced-accounts(?:-[a-z]+)?)"', card))
        self.assertEqual(sorted(sent), ["advanced-accounts", "advanced-accounts-add", "advanced-accounts-delete",
                                        "advanced-accounts-read", "advanced-accounts-save", "advanced-accounts-switch"])
        for command in sent:
            with self.subTest(command):
                names = set(re.findall('"' + command + r'",\s*fields\(\[\("([a-z_]+)"', card))
                self.assertLessEqual(names, set(surfaces.ARGUMENTS[BridgeCommand(command)]))
        self.assertIn('fields([("id", id.into())])', card)

    def test_it_says_each_state_the_bridge_answers(self):
        from codex_auto_resume_advanced import profiles
        card = (WINDOW / "accounts.rs").read_text(encoding="utf-8")
        states = card.split('let state = match get(r, "state")', 1)[1].split("};", 1)[0]
        for state in profiles.STATES:
            self.assertIn('"' + state + '"', states)
        self.assertIn('format!("accounts.state.{state}")', card)


if __name__ == "__main__":
    unittest.main()
