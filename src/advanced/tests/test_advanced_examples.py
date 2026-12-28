from __future__ import annotations

from pathlib import Path
import json
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from advancedcase import ROOT  # noqa: E402
from codex_auto_resume import l10n  # noqa: E402
from codex_auto_resume_advanced import registry, statement  # noqa: E402

SOURCE = ROOT / "src/advanced/rust/crates/car-adv-window/src/scenes.rs"
FIXTURES = {"PROJECT": "example-project", "SERVICE": "example-service", "APP": "example-app", "DOCS": "example-docs"}
KEYS = ("page.example.button", "page.example.title", "page.example.before", "page.example.after", "page.example.note")


def text() -> str:
    return SOURCE.read_text(encoding="utf-8")


# Keep the two reserved examples as fixtures. Neither is a branch of the shipped scene selector.
RESERVED = {
    "codex_retry_settings": (("exhausted", "server_5xx", 4, 4), ("scheduled", "server_5xx", 4, 8)),
    "stop_hook_continuation": (("recovered", "network_transient", -60, -44),
                               ("recovered", "network_transient", -60, -60)),
}


def examples():
    body = text().split("Some(match c.open.as_str() {", 1)[1].split("_ => return None", 1)[0]
    return re.findall(r'(?ms)^        "([a-z_]+)" => \[(.*?)(?=^        "[a-z_]+" => |\Z)', body)


def capabilities():
    return [definition.id for definition in registry.DEFINITIONS] + [definition.id for definition, _ in registry.WAITING]

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_a_card_uses_the_scene_pair(self):
        source = (WINDOW / "examples.rs").read_text(encoding="utf-8")
        self.assertIn('let [before, after] = scenes(c, w)?;', source)


class TableTests(unittest.TestCase):
    def test_every_capability_has_exactly_one_example(self):
        """Fails with an example taken out of the table, or a capability added to the registry without one."""
        table_ids = [key for key, _ in examples()] + list(RESERVED)
        self.assertEqual([each for each in table_ids if "#" in each], [], "no capability twice")
        self.assertEqual(len(table_ids), len(set(table_ids)), "no capability in both tables")
        missing = [each for each in capabilities() if each not in table_ids]
        self.assertEqual(missing, [], "every capability has an example")
        self.assertEqual([each for each in table_ids if each not in capabilities()], [], "no example of nothing")

    def test_only_a_capability_the_page_shows_opens_an_example(self):
        """M13 (the v0.6.22 reachability audit): codex_retry_settings is hidden (MB2 failed), so its example was a dead
        entry in the table a card opens from. The table is registry.REGISTRY's; a waiting capability's example is held,
        whole, for the build that lets it out - and moving the entry is what that build's registry change fails here for."""
        self.assertEqual(sorted(key for key, _ in examples()), sorted(definition.id for definition in registry.REGISTRY))
        waiting = [definition.id for definition, _m in registry.WAITING if registry.REGISTRY.get(definition.id) is None]
        self.assertIn("codex_retry_settings", waiting)
        self.assertEqual(sorted(RESERVED), sorted(waiting))

    def test_each_example_has_a_before_and_an_after_with_something_in_each(self):
        for key, body in examples():
            with self.subTest(key):
                # Count only the two outer vectors. Lists of rows inside a pane have their own vectors.
                panes = []
                depth = 0
                for match in re.finditer(r'vec!\[|\[|\]', body):
                    if match[0] == "]":
                        depth -= 1
                        if depth == 0:
                            panes.append(body[start:match.start()])
                    else:
                        if depth == 0:
                            self.assertEqual(match[0], "vec![")
                            start = match.end()
                        depth += 1
                self.assertEqual(len(panes), 2)
                for pane in panes:
                    self.assertRegex(pane, r'\b(history|pending|report|Sent|Line)\(')
        for pair in RESERVED.values():
            self.assertEqual(len(pair), 2)
            self.assertTrue(all(pair))

    def test_the_samples_name_only_the_fixtures_and_nothing_real(self):
        source = text()
        for constant, value in FIXTURES.items():
            self.assertIn('%s: &str = "%s"' % (constant, value), source)
        named = re.findall(r"\b(?:rec|rule|queued)\(\s*(\w+)", source.split("pub fn scenes", 1)[1])
        self.assertTrue(named)
        self.assertEqual(sorted(set(named) - set(FIXTURES)), [], "a conversation is one of the fixtures")
        literals = re.findall(r'"((?:[^"\\]|\\.)*)"', source)
        for literal in literals:
            self.assertNotRegex(literal, r"(?i)[a-z]:\\|\\users\\|/users/", "no path")
            for found in re.findall(r"[0-9a-f]{8}-[0-9a-f]{4}", literal):
                self.assertTrue(found.startswith("0a1b2c3d"), "a thread id of the fixtures' shape: %s" % literal)
        conversations = [literal for literal in literals if literal.startswith("example-")]
        self.assertEqual(sorted(set(conversations) - set(FIXTURES.values()) - {"example-"}), [])

    def test_every_row_says_a_state_and_a_kind_core_has_words_for(self):
        core = l10n.catalog("en")
        rows = re.findall(r'\b(?:rec\(\s*\w+,\s*|project\(\s*)"(\w+)",\s*"(\w+)"', text())
        rows.extend((code, category) for pair in RESERVED.values() for code, category, *_ in pair)
        self.assertTrue(rows)
        for code, category in rows:
            self.assertIn("code." + code, core, "the state is said in core's words")
            self.assertTrue("reason." + category in core or "field.recover_" + category in core, category)

    def test_every_word_a_pane_says_is_one_the_window_is_handed(self):
        source = text() + (WINDOW / "examples.rs").read_text(encoding="utf-8")
        page = set(re.findall(r'\bc\.word\("([\w.]+)"', source))
        page.update("page." + key for key in re.findall(r'\bc\.(?:w|fill)\("([\w.]+)"', source))
        self.assertTrue(page)
        self.assertEqual(sorted(page - set(statement.CATALOGS.words("en"))), [])
        said = set(re.findall(r'\bw\.s\("([\w.]+)"', source))
        self.assertTrue(said)
        self.assertEqual(sorted(said - set(l10n.catalog("en"))), [])


class WordTests(unittest.TestCase):
    def test_the_view_s_words_are_in_every_language_with_their_placeholders(self):
        english = statement.CATALOGS.own("en")
        for key in KEYS:
            self.assertIn(key, statement.PAGE_KEYS)
        self.assertIn("{name}", english["page.example.title"])
        for locale in l10n.LOCALES:
            with self.subTest(locale):
                own = statement.CATALOGS.own(locale)
                for key in KEYS:
                    self.assertTrue(isinstance(own.get(key), str) and own[key].strip(), key)
                    self.assertEqual(l10n.placeholders(own[key]), l10n.placeholders(english[key]), key)
                if locale != "en":
                    for key in ("page.example.button", "page.example.before", "page.example.after", "page.example.note"):
                        self.assertNotEqual(own[key], english[key], key)
                    self.assertTrue(own["page.example.button"].endswith("..."), "it opens a dialog, as Find... does")

    def test_advanced_words_hands_over_the_continuations_a_pane_shows(self):
        for locale in l10n.LOCALES:
            with self.subTest(locale):
                words = statement.CATALOGS.words(locale)
                for key in ("continue.keep_going", "continue.empty_response", "continue.wrap_up.standard",
                            "continue.subagent.line", "continue.subagent.kind.temporary"):
                    self.assertIn(key, words)
        self.assertEqual(json.dumps(sorted(statement.CONTINUATION_KEYS)),
                         json.dumps(sorted(key for key in statement.CATALOGS.words("en") if key.startswith("continue."))))


if __name__ == "__main__":
    unittest.main()

