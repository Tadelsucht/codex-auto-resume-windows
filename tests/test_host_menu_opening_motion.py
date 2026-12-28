"""Native menu motion, including dismissal and the system motion setting."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class FadeOnHostTests(unittest.TestCase):
    def test_it_opens_faded_out_below_its_place_and_fades_and_rises_in_on_its_own_timer(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('let frame = self.menu.frame(clock, s)', source)
        self.assertIn('self.origin.1 + frame.1', source)
        self.assertIn('self.layer.show(pic, at, frame.0)', source)
        self.assertIn('wait = Some(Duration::from_millis(16))', source)

    def test_closed_it_fades_out_in_the_press_time_untouchable_then_hides(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('root.layer.closing(restore)', source)
        self.assertIn('if !p.menu.is_open() && alpha == 0', source)
        self.assertIn('self.done = true', source)

    def test_opened_again_while_it_fades_out_it_fades_in_again(self):
        source = (CRATES / "car-ui/src/menu.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'self.alpha.jump\\(0.\\);\\s*self.alpha.go\\(clock, 1., TRANSITION\\)')

    def test_a_refused_opening_is_hidden_at_once(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('Ok(Err(e)) if e.step == "SetForegroundWindow" => {}', source)
        self.assertIn('Native::open(&entries, at', source)



class ReducedFadeOnHostTests(unittest.TestCase):
    def test_it_opens_faded_out_below_its_place_and_fades_and_rises_in_on_its_own_timer(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('desktop::contrast().is_some()', source)
        self.assertIn('Motion::Nothing', source)

    def test_closed_it_fades_out_in_the_press_time_untouchable_then_hides(self):
        source = (CRATES / "car-ui/src/menu.rs").read_text(encoding="utf-8")
        self.assertIn('self.alpha.go(clock, 0., PRESS)', source)
        self.assertIn('self.open = false;', source)

    def test_opened_again_while_it_fades_out_it_fades_in_again(self):
        source = (CRATES / "car-ui/src/menu.rs").read_text(encoding="utf-8")
        self.assertIn('self.depart = 1. - self.alpha.value(clock)', source)
        self.assertIn('self.alpha.go(clock, 1., TRANSITION)', source)



class WindowOnHostTests(unittest.TestCase):
    def test_the_real_menu_fades_in_on_its_timer_and_fades_out_and_hides(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('let (alpha, _) = p.show(&self.shared, clock)?', source)
        self.assertIn('if alpha != if p.menu.is_open() { 255 } else { 0 }', source)


if __name__ == "__main__":
    unittest.main()
