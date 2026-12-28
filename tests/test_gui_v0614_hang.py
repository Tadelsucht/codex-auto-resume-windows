"""Keep repeated measurements cached and verify idle layouts, visible countdowns and unchanged status in the native pages."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_equal_words_reuse_the_measured_paragraph_before_layout(self):
        source = (ROOT / "car-platform/src/ui/text.rs").read_text(encoding="utf-8")
        self.assertRegex(
            source,
            r"(?s)let key = key\(text, setting, scale\);.*?shelf.paragraphs.get_mut\(&key\)"
            r"\s*&& \*kept.paragraph.text == \*text\s*&& kept.paragraph.setting == \*setting"
            r"\s*&& kept.paragraph.scale == scale\s*\{\s*kept.used = shelf.asked;"
            r"\s*return Ok\(kept.paragraph.clone\(\)\);\s*\}\s*\}\s*let made = Rc::new\(self.lay_out",
        )
        page = (ROOT / "car-window/src/page.rs").read_text(encoding="utf-8")
        self.assertRegex(page, r"pub fn update\(&mut self, v: &mut View<'_>\) \{\s*"
                               r"if let Some\(p\) = self.current.and_then\(\|name\| self.pages.get_mut\(name\)\) \{"
                               r"\s*guard\(\|\| p.update\(v\)\);")
