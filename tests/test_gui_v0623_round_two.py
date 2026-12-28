"""Native list, tooltip, card and installer transitions."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SourceTests(unittest.TestCase):
    def test_one_switch_waits_for_the_reply(self):
        source = (ROOT / "src/rust/crates/car-ui/src/list/mod.rs").read_text(encoding="utf-8")
        self.assertIn('if !self.switches.contains_key(key) || self.busy.is_some() {', source)
        self.assertIn('self.busy = Some(key.to_owned());', source)

    def test_a_tip_can_fade_or_leave_immediately(self):
        source = (ROOT / "src/rust/crates/car-ui/src/tip.rs").read_text(encoding="utf-8")
        self.assertIn('self.fade.go(clock, 0., PRESS)', source)
        self.assertIn('self.fade.jump(0.)', source)

    def test_an_arriving_card_fades_in(self):
        source = (ROOT / "src/rust/crates/car-ui/src/tree/arrive.rs").read_text(encoding="utf-8")
        self.assertIn('fade.go(clock, 1., TRANSITION);', source)

    def test_the_installer_keeps_the_departing_log_only_on_the_same_page_and_scale(self):
        source = (ROOT / "src/rust/crates/car-installer/src/reveal.rs").read_text(encoding="utf-8")
        self.assertIn('if old.page != next.page || old.room.scale != next.room.scale {', source)
        self.assertIn('self.leaving = Some((editor, at))', source)
        self.assertIn('.go(c, if shown.is_some() { 1. } else { 0. }, TRANSITION);', source)
