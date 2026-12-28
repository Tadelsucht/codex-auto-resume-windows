"""Script faces in Python and the native window. See car-window/tests/window_contracts.rs."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import unittest

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from codex_auto_resume import l10n  # noqa: E402
from codex_auto_resume.mcp import panel as mcpui  # noqa: E402
from codex_auto_resume.ui import popup  # noqa: E402
from codex_auto_resume.ui.popup import fonts  # noqa: E402
from codex_auto_resume.win import typeface  # noqa: E402

FACES = {"ko": "Malgun Gothic", "ja": "Yu Gothic UI", "zh-CN": "Microsoft YaHei UI", "zh-TW": "Microsoft JhengHei UI",
         # v0.6.23: Thai, whose letters Segoe UI does not have.
         "th": "Leelawadee UI"}
MISSING = "CodexAutoResume No Such Face"


def letters(locale) -> str:
    return typeface.letters(l10n.catalog(locale).values())


def lacking(table):
    return lambda face, text: "".join(char for char in text if char in table.get(face, ""))


class RuleTests(unittest.TestCase):
    def test_each_script_language_has_the_face_windows_sets_it_in(self):
        self.assertEqual(typeface.SCRIPT_FACES, FACES)

    def test_a_script_language_is_set_in_its_own_face_whatever_the_ui_font(self):
        lacks = lacking({"Segoe UI": "日本語한국어中文"})
        for locale, face in FACES.items():
            for system in ("Segoe UI", "Malgun Gothic", "Yu Gothic UI", None):
                with self.subTest(locale=locale, system=system):
                    self.assertEqual(typeface.language_face(locale, system, letters(locale), lacks, lambda name: True), face)

    def test_a_missing_face_falls_back_to_the_choice_before_v0617(self):
        lacks = lacking({"Segoe UI": "日本語"})
        for locale in FACES:
            for system in ("Segoe UI", "Malgun Gothic"):
                with self.subTest(locale=locale, system=system):
                    self.assertEqual(typeface.language_face(locale, system, letters(locale), lacks, lambda name: False),
                                     typeface.face_for(system, letters(locale), lacks))

    def test_every_other_language_is_set_as_before(self):
        lacks = lacking({"Malgun Gothic": "ếệĐ"})
        for locale in l10n.LOCALES:
            if str(locale) in FACES:
                continue
            for system in ("Segoe UI", "Malgun Gothic"):
                with self.subTest(locale=locale, system=system):
                    self.assertEqual(typeface.language_face(str(locale), system, letters(locale), lacks, lambda name: True),
                                     typeface.face_for(system, letters(locale), lacks))

    def test_the_popup_and_the_card_take_the_same_table(self):
        self.assertIs(fonts._SCRIPT_FACES, typeface.SCRIPT_FACES)
        for locale, face in FACES.items():
            with self.subTest(locale=locale):
                self.assertEqual(popup.font_faces(locale, "Segoe UI")[0], face)

    def test_the_panel_names_each_face_first_for_its_language(self):
        for locale, face in FACES.items():
            with self.subTest(locale=locale):
                self.assertIn(':root:lang(%s) { --font: "%s", system-ui, ' % (locale, face), mcpui._STYLE)
        self.assertTrue(mcpui.FONT_STACK.startswith("system-ui, "), "every other language: Windows' UI font first")


@unittest.skipUnless(os.name == "nt", "the faces are Windows' own, asked through GDI")
class InstalledTests(unittest.TestCase):
    def test_gdi_says_which_faces_are_there(self):
        self.assertTrue(typeface.installed("Segoe UI"))
        self.assertFalse(typeface.installed(MISSING))
        self.assertFalse(typeface.installed(""))


class NativeTests(unittest.TestCase):
    def test_window_uses_the_language_face(self):
        source = (Path(__file__).resolve().parents[1] / "src/rust/crates/car-platform/src/ui/text.rs").read_text(encoding="utf-8")
        self.assertIn('face: face_of(language)', source)
        self.assertIn('SCRIPT_FACES', source)
