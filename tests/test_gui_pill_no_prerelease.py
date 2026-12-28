"""Both pill inputs shorten only the numeric release while Diagnostics keeps its full version."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_only_the_pill_uses_release(self):
        source = (ROOT / "car-window/src/hero.rs").read_text(encoding="utf-8")
        self.assertIn("version: release(status.version()", source)
        prefs = (ROOT / "car-window/src/app/preferences.rs").read_text(encoding="utf-8")
        self.assertIn("hero.version = crate::hero::release(version).to_owned()", prefs)
        health = (ROOT / "car-window/src/diagnostics/health.rs").read_text(encoding="utf-8")
        self.assertIn('format!("v{}", text(status, "version").unwrap_or_default())', health)
