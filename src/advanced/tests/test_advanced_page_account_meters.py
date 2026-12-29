from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import advancedcase as ac  # noqa: E402
from test_advanced_autoswitch_profiles import opened, sealed  # noqa: E402
from codex_auto_resume_advanced import profiles, statement  # noqa: E402
from codex_auto_resume_advanced.control import autoswitch as accounts  # noqa: E402
LOCALES = ac.ROOT / "src" / "advanced" / "src" / "codex_auto_resume_advanced" / "locales"


def source(path) -> str:
    return path.read_text(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_the_bar_uses_the_inset_well_and_warning_edge(self):
        source = (WINDOW / "meter.rs").read_text(encoding="utf-8")
        self.assertIn('low = used >= 90.;', source)
        self.assertIn('fill: skin.colour(Token::Inset)', source)
        self.assertIn('edge: skin.colour(if self.low { tone } else { Token::Line })', source)
        self.assertIn('depth: Some(Recipe::Inset)', source)
        self.assertIn('let mut left = -1.;', source)

    def test_the_read_button_is_in_the_active_header(self):
        source = (WINDOW / "accounts.rs").read_text(encoding="utf-8")
        self.assertIn('if active {\n            v.button(\n                header,\n                "accounts.read"', source)
        self.assertIn('self.act("advanced-accounts-read", Map::new(), out)', source)


class MeterTests(unittest.TestCase):
    def test_every_word_is_a_page_key_in_every_catalog(self):
        both = source(WINDOW / "meter.rs") + source(WINDOW / "accounts.rs")
        used = {"page." + k for k in re.findall(r'"(accounts\.[a-z_.]+)"', both) if not k.endswith(".")}
        used.update("page.accounts." + k for k in re.findall(r'"(five_hour|weekly)"', both))
        self.assertTrue({"page.accounts.read", "page.accounts.five_hour", "page.accounts.weekly", "page.accounts.in_use",
                         "page.accounts.not_read", "page.accounts.unread", "page.accounts.candidate"} <= used)
        for key in sorted(used):
            with self.subTest(key):
                # Seat acctmask: and #74's note under Show full email addresses, a page key the Rust build adds
                # (DECISIONS.md "Issue #74: saved accounts told apart under the mask, ..."; tests/tag_amendments.json),
                # as test_advanced_page_accounts counts it.
                self.assertIn(key, statement.PAGE_KEYS + ("page.option.full_email_note",))
                for catalog in sorted(LOCALES.glob("*.json")):
                    self.assertTrue(json.loads(catalog.read_text(encoding="utf-8")).get(key, "").strip(), catalog.name)


class FieldTests(unittest.TestCase):
    def answer(self) -> dict:
        folder = Path(tempfile.mkdtemp(prefix="car-account-meters-fields-"))
        self.addCleanup(lambda: shutil.rmtree(folder, ignore_errors=True))
        store = profiles.Profiles(folder, seal=sealed, open_=opened)
        store.save(json.dumps({"fixture": "two"}).encode("utf-8"), "two@example.com", "plus")
        return accounts.meters(None, store, {}, ac.NOW, usage={})

    def test_every_field_the_window_reads_is_one_the_bridge_writes(self):
        """Fails with a field renamed on either side: the window would read nothing and show no meter."""
        answer = self.answer()
        top = set(answer) | {"done", "refusal", "store", "add_state", "switched_at", "offered", "standing", "switch_state",
                             "switch_mask"}
        card = source(WINDOW / "accounts.rs")
        meter = source(WINDOW / "meter.rs")
        # The two lookup closures in full_email shadow the account map with a capability and an option.
        fields = re.sub(r'\|m\| get\(m, "(id|key)"\)', '', card)
        read_top = set(re.findall(r'(?:get|number|int|yes|maps|items)\(m, "([a-z_]+)"', fields))
        read_row = set(re.findall(r'(?:get|number|yes)\(r, "([a-z_]+)"', card.split("pub fn account_reply")[0]))
        read_row.update(re.findall(r'"(five_hour|weekly)"', meter))
        read_window = set(re.findall(r'number\(r, "([a-z_]+)"', meter))
        self.assertTrue({"read_next_at", "read_state", "candidate", "candidate_state", "read_at"} <= read_top)
        self.assertLessEqual(read_top, top)
        self.assertTrue({"in_use", "five_hour", "weekly", "unread"} <= read_row)
        self.assertLessEqual(read_row, set(answer["profiles"][0]))
        self.assertEqual(read_window, {"used", "resets_at"})


if __name__ == "__main__":
    unittest.main()

