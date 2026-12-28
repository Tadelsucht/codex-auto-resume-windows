"""Shared motion times and native painting rules."""
from pathlib import Path
import re
import unittest

from codex_auto_resume import brand
from codex_auto_resume.brand import css as brand_css

ROOT = Path(__file__).resolve().parents[1]


class TokenTests(unittest.TestCase):
    def test_the_press_is_brands_one_shorter_time_for_the_window_and_the_panel_alike(self):
        self.assertEqual(brand.MOTION["press_ms"], 80)
        self.assertLess(brand.MOTION["press_ms"], brand.MOTION["transition_ms"])
        self.assertIn("--transition-press: 80ms;", brand_css.css_scale())
        panel = (ROOT / "src/codex_auto_resume/mcp/assets/panel.css").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"button[^{\n]*:active:not\(\[disabled\]\) \{[^}]*transition-duration: var\(--transition-press\);",
                                        panel)), 2, "a plain and a primary button press in the same time")


class SourceTests(unittest.TestCase):
    def test_press_and_hover_have_separate_durations(self):
        source = (ROOT / "src/rust/crates/car-ui/src/clock.rs").read_text(encoding="utf-8")
        self.assertIn('PRESS: Duration = Duration::from_millis(80)', source)
        self.assertIn('TRANSITION: Duration = Duration::from_millis(160)', source)
        source = (ROOT / "src/rust/crates/car-ui/src/controls/touch.rs").read_text(encoding="utf-8")
        self.assertIn('self.hot.go(clock, to(self.press.over), TRANSITION);', source)
        self.assertIn('self.down.go(clock, to(self.press.is_down()), PRESS);', source)

    def test_a_short_call_does_not_flash(self):
        source = (ROOT / "src/rust/crates/car-ui/src/controls/touch.rs").read_text(encoding="utf-8")
        self.assertIn('self.run.go(clock, 1.0, self.waits + TRANSITION);', source)

    def test_a_thumbnail_is_clipped_to_its_well(self):
        source = (ROOT / "src/rust/crates/car-ui/src/controls/thumb.rs").read_text(encoding="utf-8")
        self.assertIn('with.skin.well(with.painter, rect, Corner::Control, false);', source)
        self.assertIn('.in_well(with.painter, rect, Corner::Control, |painter| {', source)

    def test_the_dialog_footer_is_on_the_card(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn('let foot = tree.add(card, style, None).unwrap();', source)
