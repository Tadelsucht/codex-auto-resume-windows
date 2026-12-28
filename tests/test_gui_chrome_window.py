"""window_contracts.rs and caption_contrast.rs check the caption. days/tests.rs compares each sampled patch to its painted scene."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_dialog_preserves_optional_maximise(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn('let maximise = max_word.map(|word| {', source)
        self.assertIn('maximise: self.maximise.map(|id| Placed {', source)

    def test_contrast_uses_the_actual_patch_and_prefers_muted_at_three_to_one(self):
        source = (ROOT / "src/rust/crates/car-ui/src/chrome.rs").read_text(encoding="utf-8")
        self.assertIn('picture.and_then(|p| under_glyph(p, dpi))', source)
        self.assertIn('crate::audit::contrast(c, under)', source)
        self.assertIn('if ratio(muted) >= 3. {\n            muted', source)
        self.assertIn('if ratio(ink) >= ratio(on_accent) {\n            ink\n        } else {\n            on_accent', source)
