"""Local version and edition are loaded before the first layout and do not shift the tabs when status arrives."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_manifest_precedes_the_first_shell(self):
        source = (ROOT / "car-window/src/app.rs").read_text(encoding="utf-8")
        self.assertLess(source.index("preferences::local_version("), source.index("let shell = surface.build("))
        prefs = (ROOT / "car-window/src/app/preferences.rs").read_text(encoding="utf-8")
        self.assertIn('stored(app.join(".codex-plugin/plugin.json"))', prefs)
        self.assertIn("car_installer::look::edition(&app)", prefs)
