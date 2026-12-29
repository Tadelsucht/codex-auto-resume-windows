"""Native day header painting and invalidation."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SourceTests(unittest.TestCase):
    def test_a_scene_fits_past_the_words_or_is_absent(self):
        source = (ROOT / "src/rust/crates/car-window/src/day.rs").read_text(encoding="utf-8")
        self.assertIn('let scene = room >= px(28.);', source)
        self.assertIn('Frame::window(band.day, ms, band.scene)', source)
        self.assertIn('changed = Some(band.rect(self.scale));', source)

    def test_the_card_precedes_its_band_and_captions_get_their_patch(self):
        source = (ROOT / "src/rust/crates/car-window/src/day.rs").read_text(encoding="utf-8")
        self.assertIn('Card.paint(p, at);\n        if let (Some(band), Some((_, frame))) = (self.band, &self.frame) {', source)
        self.assertIn('band.paint(p, frame, at, self.area.unwrap_or(at))', source)
        self.assertIn('b.scene(p.skin.theme(), Some(&pic), dpi);', source)

    def test_stale_caption_art_is_cleared_when_the_day_changes(self):
        source = (ROOT / "src/rust/crates/car-window/src/day.rs").read_text(encoding="utf-8")
        self.assertIn('.is_some_and(|h| h.day != day)', source)
        self.assertIn('b.scene(theme, None, dpi);', source)
        self.assertIn('h.day = day;', source)
