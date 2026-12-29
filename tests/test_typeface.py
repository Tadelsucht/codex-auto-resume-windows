"""One face for a language on every surface (v0.6.11, win/typeface.py).

An East Asian Windows sets its interface - the message font - in an East Asian face: Malgun Gothic, Yu
Gothic UI, the Chinese UI faces. Each has every letter of the languages v0.6.10 spoke, but not of every
language v0.6.11 adds: Malgun Gothic has no `ế`, `ї`, `ą` or `ş`, Microsoft JhengHei UI no Cyrillic. GDI
draws a letter its face lacks from a face linked to it, a browser from the next face of its stack - in
that face's shape and weight, so one word ends up in two faces ("Tiếng Việt", its `ế` and `ệ` heavier
than the letters beside them). Nothing is a box, so the glyph coverage tests pass through it.

So a language whose letters Windows' UI font does not all have, and Segoe UI does, is set in Segoe UI -
on the Dashboard, the popup, the card and the panel alike - and every other language exactly as before.
Here: the rule, pure; GDI's answer against an independent reading of it; the popup's faces under every
message font Windows sets; the panel's rule; and the window's, compiled and asked through reflection,
letter for letter the same as Python's.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys
import unittest
import unittest.mock

import source_tree

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from codex_auto_resume import l10n  # noqa: E402
from codex_auto_resume.mcp import panel as mcpui  # noqa: E402
from codex_auto_resume.ui import popup  # noqa: E402
from codex_auto_resume.win import typeface  # noqa: E402
import test_glyph_coverage as coverage  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

EAST_ASIAN = ("Malgun Gothic", "Yu Gothic UI", "Microsoft YaHei UI", "Microsoft JhengHei UI")
# The languages v0.6.10 spoke outside a script face: each keeps Windows' UI font, whichever it is.
V0610 = ("en", "es", "de", "fr", "pt-BR")


def lacking(table):
    """A stand-in for GDI: the characters of a text each face in `table` has no glyph for."""
    return lambda face, text: "".join(char for char in text if char in table.get(face, ""))


class RuleTests(unittest.TestCase):
    def test_the_letters_are_what_is_drawn_once_each_in_order(self):
        self.assertEqual(typeface.letters(["b a\n", "a​c‎", None, 7]), "abc")
        self.assertEqual(typeface.letters([]), "")

    def test_a_face_with_every_letter_keeps_the_language_and_one_without_hands_it_to_segoe_ui(self):
        lacks = lacking({"Malgun Gothic": "ế", "Yu Gothic UI": "ếД", "Segoe UI": "한"})
        self.assertEqual(typeface.face_for("Malgun Gothic", "Tiếng", lacks), "Segoe UI")
        self.assertEqual(typeface.face_for("Malgun Gothic", "Deutsch", lacks), "Malgun Gothic")
        # A script Segoe UI lacks too keeps its own face: nothing would be gained.
        self.assertEqual(typeface.face_for("Malgun Gothic", "한ế", lacks), "Malgun Gothic")
        for face in ("Segoe UI", "segoe ui", None, "", "  "):
            self.assertEqual(typeface.face_for(face, "Tiếng", lacks), face)
        self.assertEqual(typeface.face_for("Malgun Gothic", "", lacks), "Malgun Gothic")

    def test_the_popup_follows_the_rule_and_without_an_answer_keeps_v0610s_faces(self):
        lacks = lacking({"Malgun Gothic": "ếệ"})
        self.assertEqual(popup.font_faces("vi", "Malgun Gothic", lacks), ("Segoe UI",))
        self.assertEqual(popup.font_candidates("vi", 600, "Malgun Gothic", lacks),
                         (("Segoe UI Semibold", 400), ("Segoe UI", 600)))
        self.assertEqual(popup.font_faces("en", "Malgun Gothic", lacks), ("Malgun Gothic", "Segoe UI Variable Text", "Segoe UI"))
        self.assertEqual(popup.font_faces("vi", "Malgun Gothic"),
                         ("Malgun Gothic", "Segoe UI Variable Text", "Segoe UI"), "no one asked: as before")
        self.assertEqual(popup.font_faces("ko", "Segoe UI", lacks), ("Malgun Gothic", "Segoe UI"))
        self.assertEqual(popup.font_faces("vi", None, lacks), ("Segoe UI Variable Text", "Segoe UI"))

    def test_the_panel_sets_what_the_ui_font_lacks_in_segoe_ui_by_the_pages_language(self):
        with unittest.mock.patch.object(typeface, "lacks", lacking({"Malgun Gothic": "ếệĐ"})):
            style = mcpui.typeface_style("Malgun Gothic")
            self.assertEqual(mcpui.typeface_style("Segoe UI"), "")
        self.assertEqual(style, '<style>:root:lang(vi) { --font: "Segoe UI", %s; }</style>' % mcpui.FONT_STACK)
        self.assertTrue(mcpui.FONT_STACK.startswith("system-ui, "), "Windows' UI font first, as before")
        self.assertEqual(mcpui.typeface_style(None), "")
        with unittest.mock.patch.object(typeface, "lacks", lacking({"Malgun Gothic": "ếệĐ"})):
            page = mcpui.settings_page(text=1.0, face="Malgun Gothic")
            self.assertIn("</style>" + style + "</head>", page)
            self.assertEqual(mcpui.settings_page(text=1.0, face="Segoe UI").count("<style>"), 1,
                             "a Windows set in Segoe UI is served the page as it always was")


class PersianFaceTests(unittest.TestCase):
    """Persian is drawn in Segoe UI, as Arabic is (the maintainer, 2026-11-11, on pull request #63): Windows' own face
    has every letter both Persian catalogs use, so Persian takes no face of its own on any surface and no font
    file ships with the product."""

    @staticmethod
    def whole(face, text):
        return ""                                     # a Segoe UI Windows: every face has every letter

    def test_persian_takes_the_face_arabic_takes_on_every_surface(self):
        self.assertLessEqual({"ar", "fa"}, l10n.RIGHT_TO_LEFT)
        for locale in ("ar", "fa"):
            with self.subTest(locale=locale):
                self.assertNotIn(locale, typeface.SCRIPT_FACES, "a face of its own, as Korean has")
                text = typeface.letters(l10n.catalog(locale).values())
                self.assertEqual(typeface.language_face(locale, "Segoe UI", text, self.whole, lambda face: True),
                                 "Segoe UI")
                self.assertEqual(popup.font_faces(locale, "Segoe UI", self.whole), ("Segoe UI",))
        for weight in (400, 600):
            self.assertEqual(popup.font_candidates("fa", weight, "Segoe UI", self.whole),
                             popup.font_candidates("ar", weight, "Segoe UI", self.whole))
        native = (ROOT / "src/rust/crates/car-platform/src/typeface.rs").read_text(encoding="utf-8")
        table = native.split("pub const SCRIPT_FACES:", 1)[1].split("];", 1)[0]
        self.assertEqual(dict(re.findall(r'\("([^"]+)", "([^"]+)"\)', table)), dict(typeface.SCRIPT_FACES))
        # The panel: no rule on Persian's language and no face loaded into the page.
        with unittest.mock.patch.object(typeface, "lacks", self.whole):
            self.assertEqual(mcpui.typeface_style("Segoe UI"), "")
        css = (ROOT / "src" / "codex_auto_resume" / "mcp" / "assets" / "panel.css").read_text(encoding="utf-8")
        self.assertNotIn(":lang(fa)", css)
        self.assertNotIn("@font-face", css)

    def test_no_font_file_is_bundled_or_shipped(self):
        fonts = (".ttf", ".otf", ".woff", ".woff2", ".ttc")
        for tree in ("src", "assets", "src/advanced/src", "src/rust/crates", "src/advanced/rust/crates"):
            with self.subTest(tree=tree):
                self.assertEqual([path.relative_to(ROOT).as_posix() for path in source_tree.sources(ROOT, tree)
                                  if path.suffix.lower() in fonts], [])
        self.assertFalse((ROOT / "assets" / "fonts").exists())
        source = (ROOT / "scripts" / "build" / "make_release.py").read_text(encoding="utf-8")
        shipped = re.search(r"SHIPPED_ASSETS\s*=\s*\((.*?)\)", source, re.S)
        self.assertIsNotNone(shipped)
        self.assertNotIn("font", shipped.group(1).lower())


@unittest.skipUnless(os.name == "nt", "the faces are Windows' own, asked through GDI")
class WindowsFacesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gdi = coverage._Gdi()
        cls.faces = [face for face in coverage.MESSAGE_FACES if cls.gdi.installed(face)]

    @classmethod
    def tearDownClass(cls):
        cls.gdi.close()

    def test_gdi_is_asked_what_a_face_lacks_as_the_coverage_tests_ask_it(self):
        self.assertEqual(typeface.lacks("Segoe UI", "A͸"), "͸", "a probe that finds a missing glyph")
        for face in self.faces:
            for locale in l10n.LOCALES:
                text = typeface.letters(l10n.catalog(locale).values())
                with self.subTest(face=face, locale=locale):
                    self.assertEqual(typeface.lacks(face, text), self.gdi.lacks(face, text))

    def test_the_ui_font_is_the_one_the_popup_and_the_window_start_from(self):
        self.assertEqual(typeface.ui_face(), popup.message_face())

    def test_every_language_is_set_whole_in_the_face_the_popup_and_the_card_choose(self):
        """Under this Windows' UI font and every other one Windows sets, every letter of each language not set
        in a script face is in the face its words are drawn in - none is borrowed through a font link."""
        for system in [popup.message_face()] + self.faces:
            for locale in l10n.LOCALES:
                if locale in coverage.SCRIPT_FACED:
                    continue
                for weight in (400, 600):
                    candidates = popup.font_candidates(locale, weight, system, typeface.lacks)
                    face, actual = next(((name, value) for name, value in candidates if self.gdi.installed(name)),
                                        candidates[-1])
                    with self.subTest(system=system, locale=locale, face=face, weight=actual):
                        self.assertEqual(self.gdi.lacks(face, coverage.characters(locale), actual), "")

    def test_a_language_the_ui_font_has_whole_keeps_it_as_v0610_did(self):
        for system in [face for face in EAST_ASIAN if face in self.faces]:
            for locale in V0610 + ("it", "id"):
                with self.subTest(system=system, locale=locale):
                    self.assertEqual(popup.font_faces(locale, system, typeface.lacks)[0], system)
        self.assertEqual(popup.font_faces("vi", "Segoe UI", typeface.lacks), ("Segoe UI",))

    def test_the_panel_names_the_languages_the_popup_sets_in_segoe_ui(self):
        for system in [popup.message_face()] + self.faces:
            moved = [locale for locale in l10n.OFFERED
                     if popup.font_faces(locale, system, typeface.lacks) == ("Segoe UI",)
                     and locale not in coverage.SCRIPT_FACED and system and system.lower() != "segoe ui"]
            style = mcpui.typeface_style(system)
            with self.subTest(system=system):
                self.assertEqual(style.split(" {")[0].replace("<style>", "").split(", ") if style else [],
                                 [":root:lang(%s)" % locale for locale in moved])
        if "Malgun Gothic" in self.faces:
            self.assertIn(":root:lang(vi)", mcpui.typeface_style("Malgun Gothic"))


class WindowTests(unittest.TestCase):
    """The native window uses DirectWrite for the language and every role."""
    def test_the_window_opens_in_that_face_at_its_size_and_every_role_follows_it(self):
        crates = ROOT / "src/rust/crates"
        text = (crates / "car-platform/src/ui/text.rs").read_text(encoding="utf-8")
        self.assertIn("face: face_of(language)", text)
        self.assertIn(".map_or(SEGOE, |(_, face)| face)", text)
        self.assertIn("Weight::Strong => strong_of(self.face)", text)
        self.assertIn("Weight::Regular => DWRITE_FONT_WEIGHT_NORMAL", text)
        roles = (crates / "car-ui/src/theme/dashboard.rs").read_text(encoding="utf-8")
        self.assertIn("let points = 9.0 + larger / DASHBOARD.get()", roles)
        self.assertIn("size: points / 72.0 * 96.0 * text.factor()", roles)
        self.assertRegex(roles, r"Role::Heading[^;]+=> Weight::Strong")


if __name__ == "__main__":
    unittest.main()
