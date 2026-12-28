"""Column readability and pending switch motion."""
from pathlib import Path
import unittest

from codex_auto_resume import brand

ROOT = Path(__file__).resolve().parents[1]


class SourceTests(unittest.TestCase):
    def test_a_switch_glides_from_its_current_face_on_the_answer(self):
        source = (ROOT / "src/rust/crates/car-ui/src/list/mod.rs").read_text(encoding="utf-8")
        self.assertEqual(brand.MOTION["transition_ms"], 160)
        self.assertIn('if let Some(on) = r.switch {', source)
        self.assertIn('face.turn.go(clock, f32::from(on), crate::clock::TRANSITION);', source)
        source = (ROOT / "src/rust/crates/car-ui/src/list/view.rs").read_text(encoding="utf-8")
        self.assertIn('&& let Some(switch) = self.switches.get(&row.key)', source)
        self.assertIn('switch.paint(', source)

    def test_system_motion_and_hidden_pages_stop_the_glide(self):
        source = (ROOT / "src/rust/crates/car-platform/src/ui/desktop.rs").read_text(encoding="utf-8")
        self.assertIn('SPI_GETCLIENTAREAANIMATION,', source)
        source = (ROOT / "src/rust/crates/car-ui/src/clock.rs").read_text(encoding="utf-8")
        self.assertIn('if quiet.reduced || quiet.animations_off || quiet.contrast || quiet.unseen {', source)
