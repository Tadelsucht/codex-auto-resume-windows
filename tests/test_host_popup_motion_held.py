"""Motion policy flows from the icon clock to the popup and its light."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class WindowOnHostTests(unittest.TestCase):
    def test_the_real_popup_stops_its_frames_within_a_tick_and_starts_them_again(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('self.held != held', source)
        self.assertIn('self.held = held', source)
        self.assertIn('wait = wait.min(BREATH)', source)



class GateOnHostTests(unittest.TestCase):
    def test_the_breathing_light_runs_the_frame_timer_and_battery_saver_or_a_lock_stops_it(self):
        source = (TRAY / "icon.rs").read_text(encoding="utf-8")
        self.assertIn('self.locked || self.away', source)
        self.assertIn('self.session.held() || ambient.still(self.epoch.elapsed(), presence::still)', source)

    def test_the_day_scene_holds_still(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('== "scene") && !held', source)
        self.assertIn('scene_ms: if held { 0. }', source)

    def test_a_running_timer_is_stopped_once_it_is_held(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('let held = clock.motion() != Motion::All', source)
        self.assertIn('let settling = std::mem::replace(&mut s.animated, animate)', source)

    def test_the_light_is_drawn_still_while_held(self):
        source = (TRAY / "halo.rs").read_text(encoding="utf-8")
        self.assertIn('let still = held || theme.is_contrast()', source)
        self.assertIn('light::glow_moves(state, still)', source)

    def test_a_switch_s_change_does_not_glide_while_held(self):
        source = (TRAY / "draw.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'if held \\{\\s+glide.jump\\(end\\)')

    def test_the_seventh_press_shows_no_sweep_while_held(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('self.aside.sweep(ms).filter(|_| !held)', source)
        self.assertIn('self.aside.press(clock.now().as_millis() as u64, self.held)', source)

    def test_it_asks_on_each_opening_and_a_question_that_fails_holds_nothing(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'icon.ask_again\\(\\)\\s+}\\s+self.motion\\(\\)')
        self.assertIn('else if icon.held()', source)



class IconReadingOnHostTests(unittest.TestCase):
    def test_the_icon_hands_the_popup_its_own_reading(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('p.tick(&self.clock, i)', source)
        self.assertIn('Motion::OnceOnly', source)

    def test_the_popup_is_made_with_it(self):
        source = (TRAY / "popup/window.rs").read_text(encoding="utf-8")
        self.assertIn('fn render(&mut self, clock: &Clock, icon: &Icon)', source)
        self.assertIn('clock.motion() != Motion::All', source)


if __name__ == "__main__":
    unittest.main()
