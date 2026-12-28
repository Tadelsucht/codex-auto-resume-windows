"""Edition requests stay on the persistent connection. See car-window bridge/tests.rs and bridge/tests/late.rs."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_read_refusals_are_visible_and_sent_actions_never_replay(self):
        source = (ROOT / "src/rust/crates/car-window/src/bridge.rs").read_text(encoding="utf-8")
        self.assertIn('if matches!(self.call.mode, Mode::Edition { .. }) && why != Error::Closed', source)
        self.assertIn('error_code: "reconnecting".into()', source)
        self.assertIn('Mode::Edition { .. } if !w.call.acts()', source)
        self.assertIn('if w.call.mode != Mode::Normal || (sent && w.call.acts())', source)

    def test_edition_calls_mark_actions_and_explain_reconnection(self):
        source = (ROOT / "src/advanced/rust/crates/car-adv-window/src/model.rs").read_text(encoding="utf-8")
        self.assertIn('mode: Mode::Edition { action },', source)
        source = (ROOT / "src/advanced/rust/crates/car-adv-window/src/page.rs").read_text(encoding="utf-8")
        self.assertIn('self.note = d.word(&self.c.locale, "note.reconnecting");', source)

    def test_reconnection_is_explained_in_every_language(self):
        from codex_auto_resume import l10n

        for locale in l10n.LOCALES:
            with self.subTest(locale=locale):
                self.assertTrue(l10n.catalog(locale).get("note.reconnecting"))
