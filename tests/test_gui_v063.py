"""Dashboard wording and the native window's agreement with the watcher."""
import json
from pathlib import Path
import re
import unittest

from codex_auto_resume import machine, settings

ROOT = Path(__file__).resolve().parents[1]
WINDOW = ROOT / "src/rust/crates/car-window/src"


class KeptInStepTests(unittest.TestCase):
    def setUp(self):
        self.dashboard = (WINDOW / "pending/explain.rs").read_text(encoding="utf-8")

    def test_why_it_is_waiting_lists_the_watchers_checks_in_its_order(self):
        declared = re.search(r"const ORDER: .*? = \[([^\]]*)\]", self.dashboard)
        self.assertIsNotNone(declared)
        self.assertEqual(tuple(re.findall(r'"([a-z_]+)"', declared.group(1))), machine.GATES)

    def test_every_gate_and_result_has_words(self):
        english = json.loads((ROOT / "src" / "codex_auto_resume" / "locales" / "en.json").read_text(encoding="utf-8"))
        for name in machine.GATES:
            self.assertIn("gate." + name, english)
        for result in ("pass", "wait", "block", "unknown"):
            self.assertIn("gate.result." + result, english)

    def test_a_checks_result_reads_as_it_always_has(self):
        """Why it is waiting's result chips read OK, Waiting, Blocked and Unknown, as they always have: the
        look people know stays. v0.6.10 made them lowercase value words for a while (passed, waiting, ...;
        Japanese 通過 for OK) and gave that back. OK is OK where the language kept it (German, French,
        Japanese, Brazilian Portuguese). The window's own fallback is the English word."""
        from codex_auto_resume import l10n
        results = ("pass", "wait", "block", "unknown")
        english = l10n.catalog(l10n.DEFAULT)
        self.assertEqual([english["gate.result." + result] for result in results],
                         ["OK", "Waiting", "Blocked", "Unknown"])
        for locale in ("de", "fr", "ja", "pt-BR"):
            with self.subTest(locale=locale):
                self.assertEqual(l10n.catalog(locale)["gate.result.pass"], "OK")
        for locale in l10n.LOCALES:
            table = l10n.catalog(locale)
            for result in results:
                word = table["gate.result." + result]
                with self.subTest(locale=locale, result=result):
                    self.assertEqual(word[:1], word[:1].upper(), "a chip's first letter is a capital where there is one")
        for result in results:
            with self.subTest(result=result):
                self.assertIn('w.s("gate.result.%s")' % result, self.dashboard)

    def test_every_settings_group_the_window_shows_has_a_section(self):
        shown = {entry["group"] for entry in settings.describe()} - {"advanced"}
        pages = WINDOW / "settings"
        routed = set()
        for page in ("general", "appearance", "advanced", "recovery"):
            source = (pages / (page + ".rs")).read_text(encoding="utf-8")
            routed.update(re.findall(r'rows[.]fields[(].*?, "([a-z]+)"[)]', source))
            routed.update(re.findall(r'text[(]f, "group"[)] [!=]= Some[(]"([a-z]+)"[)]', source))
        self.assertLessEqual(shown - {"general", "continuation"}, routed)
        rows = (pages / "rows.rs").read_text(encoding="utf-8")
        for key in ("interface_language", "continuation_language"):
            self.assertIn('"' + key + '"', rows)


class SourceTests(unittest.TestCase):
    def test_the_light_obeys_the_clock_and_brand(self):
        source = (ROOT / "src/rust/crates/car-ui/src/light.rs").read_text(encoding="utf-8")
        self.assertIn('let still = clock.motion() != Motion::All;', source)
        self.assertIn('glow(Some(state), since, still, Some(design.name()))', source)
        self.assertIn('let stops = glow_stops(f64::from(dot()));', source)

    def test_blank_messages_clear_and_only_windows_newlines_change(self):
        source = (ROOT / "src/rust/crates/car-window/src/settings/continuation.rs").read_text(encoding="utf-8")
        self.assertIn('if s.trim().is_empty() {\n        Value::Null', source)
        self.assertIn('s.replace("\\r\\n", "\\n").into()', source)
