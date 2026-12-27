"""A monitor move consumes the Windows frame once. A text scale change is separate."""
from pathlib import Path
import unittest


CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"
WINDOW = CRATES / "car-window/src"


class SourceTests(unittest.TestCase):
    def test_windows_gets_the_retained_size_before_it_moves_the_frame(self):
        answer = (CRATES / "car-platform/src/ui/window/answer.rs").read_text(encoding="utf-8")
        size, move = answer.split("WM_GETDPISCALEDSIZE if self.framed && stance(window) == Stance::Normal =>", 1)[1].split("WM_DPICHANGED =>", 1)
        self.assertIn("self.sizes.get().window(dpi, self.frame(dpi))", size)
        move = move.split("WM_ENTERSIZEMOVE", 1)[0]
        self.assertIn("self.tell(Event::Scaled(dpi))", move)
        self.assertIn("move_to(window, at, Default::default())", move)
        self.assertNotIn("scaled(", move)

    def test_reopening_uses_text_fit_without_scaling_the_frame_by_monitor_dpi_again(self):
        app = (WINDOW / "app.rs").read_text(encoding="utf-8")
        self.assertIn("surface.room.scale = follow.monitor_scale(d, factor, fitted)", app)
        replacement = (WINDOW / "app/replacement.rs").read_text(encoding="utf-8")
        self.assertRegex(replacement, r"self\.text_changed\(factor, fitted\);\s*dpi\.scale\(\) \* factor")
        self.assertIn("reopen::scaled(b, (0, 0), drawn, now)", replacement)
        self.assertIn("self.scale = None", replacement)

    def test_initial_placement_gives_way_to_the_persons_next_move(self):
        opening = (WINDOW / "app/opening.rs").read_text(encoding="utf-8")
        self.assertIn("return reopen::place(at, work, min, request.frame)", opening)
        app = (WINDOW / "app.rs").read_text(encoding="utf-8")
        self.assertIn("(monitor.dpi.dips(at.w), monitor.dpi.dips(at.h))", app)
        replacement = (WINDOW / "app/replacement.rs").read_text(encoding="utf-8")
        remember = replacement.split("fn remember_window(", 1)[1].split("\n    }", 1)[0]
        self.assertIn("let bounds = window.place()", remember)
        self.assertIn("self.next.bounds = Some(bounds)", remember)


if __name__ == "__main__":
    unittest.main()
