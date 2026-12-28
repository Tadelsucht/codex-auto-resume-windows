"""Account for every native window source. Exercise the old slice reader on isolated compiler inputs."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)        # guiscan lives next to this file

import guiscan  # noqa: E402
from guifixture import setUpModule  # noqa: E402,F401


class ManifestTests(unittest.TestCase):
    def test_every_tracked_source_is_compiled_or_known_to_be_separate(self):
        crates = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
        for crate in ("car-window", "car-tray", "car-installer", "car-ui"):
            with self.subTest(crate=crate):
                root = crates / crate / "src"
                reached = guiscan.modules(root)
                self.assertTrue(reached)
                self.assertEqual(reached, set(root.rglob("*.rs")))

    def test_the_list_names_files_that_are_there_and_says_each_once(self):
        self.assertEqual(len(set(guiscan.manifest())), len(guiscan.manifest()))
        # A temporary directory may be spelled through an alias (RUNNER~1 in CI).
        root = guiscan.ROOT
        with patch.object(guiscan, "ROOT", root / ".." / root.name):
            self.assertEqual(set(guiscan.manifest()) | set(guiscan.SEPARATE),
                             {guiscan.relative(path) for path in guiscan.on_disk()})

    def test_the_scan_refuses_to_answer_about_nothing(self):
        """A scan that quietly returns an empty listing proves whatever it is asked."""
        with self.assertRaises(guiscan.ScanError):
            guiscan.read("gui/NotASource.cs")
        with self.assertRaises(guiscan.ScanError):
            guiscan.type_body("NoSuchTypeExistsHere")


class SliceTests(unittest.TestCase):

    def test_a_type_comes_back_whole_and_with_its_declaration(self):
        body = guiscan.type_body("Ground")
        self.assertTrue(body.lstrip().startswith(("internal", "public", "static", "sealed",
                                                  "partial", "class")))
        self.assertIn("class Ground", body.splitlines()[0])
        self.assertEqual(body.count("{"), body.count("}"), "the block is balanced")
        self.assertTrue(body.rstrip().endswith("}"))

    def test_a_member_is_found_inside_its_own_type(self):
        body = guiscan.member_body("SettingsForm", "BuildFooter")
        self.assertIn("BuildFooter", body.splitlines()[0])
        self.assertEqual(body.count("{"), body.count("}"))
        self.assertLess(len(body.splitlines()), 200, "a member, not half the file")

    def test_the_window_is_one_partial_class_in_as_many_parts_as_it_has_files(self):
        parts = guiscan.parts_of("SettingsForm")
        self.assertEqual(len(parts), 2)
        for part in parts:
            with self.subTest(part.splitlines()[0].strip()[:40]):
                self.assertIn("partial", part.splitlines()[0])
        with self.assertRaises(guiscan.ScanError):
            guiscan.type_body("SettingsForm")          # ambiguous without a source
        self.assertTrue(guiscan.type_body("SettingsForm", "fixture/Page.cs"))

    def test_a_missing_type_or_member_raises_rather_than_widening(self):
        """The whole point. The slices this replaces ended at the next occurrence of some
        other text, so a type that stopped being followed by it silently grew to the end of
        the file, and every assertion about it went on passing over the wrong code."""
        with self.assertRaises(guiscan.ScanError):
            guiscan.type_body("ThisTypeWasRenamedLastWeek")
        with self.assertRaises(guiscan.ScanError):
            guiscan.member_body("SettingsForm", "ThisMethodWasRenamedLastWeek")


    def test_every_type_the_window_declares_is_findable(self):
        self.assertEqual(guiscan.types(), ["Ground", "SettingsForm", "SettingsForm"])
        for path in guiscan.manifest():
            self.assertEqual(guiscan.top_level(path), guiscan.types(path))
            for name in guiscan.types(path):
                self.assertIn("class " + name, guiscan.type_body(name, path))
