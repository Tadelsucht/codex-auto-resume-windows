"""Keep the native setup mirror audit in step with the shipped right-to-left locales."""
import re
import unittest

from codex_auto_resume import l10n
from setup_native import CRATES, source


class SetupMirrorTests(unittest.TestCase):
    def test_every_right_to_left_locale_is_measured(self):
        native = source("vocab_gen", "words").split("pub const RIGHT_TO_LEFT:", 1)[1].split(";", 1)[0]
        self.assertCountEqual(l10n.RIGHT_TO_LEFT, re.findall(r'"([a-z]+)"', native))
        audit = (CRATES / "car-installer" / "tests" / "audit.rs").read_text(encoding="utf-8")
        mirror = audit.split("fn every_page_and_finish_mirrors_the_same_words_on_each_display()", 1)[1]
        locales = mirror.split("for locale in [", 1)[1].split("]", 1)[0]
        self.assertCountEqual(l10n.RIGHT_TO_LEFT, re.findall(r'"([a-z]+)"', locales))
