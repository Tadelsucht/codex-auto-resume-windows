"""Compare the committed motion plans with the native popup and tip timers."""
from pathlib import Path
import re
import unittest
from unittest import mock

import test_motion_tray_story as original
import test_motion_popup as motion_popup

CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"
TRAY = CRATES / "car-tray/src"


def milliseconds(path, pattern):
    found = re.search(pattern, path.read_text(encoding="utf-8"))
    if not found:
        raise AssertionError(f"Missing timer in {path}")
    return int(found[1])


def host_glide_frame_ms():
    return milliseconds(TRAY / "popup/window.rs", r"wait = wait.min\(Duration::from_millis\((\d+)\)\)")


def host_frame_ms():
    return milliseconds(CRATES / "car-ui/src/clock.rs", r"const BREATH: Duration = Duration::from_millis\((\d+)\)")


class StoryOnHostTests(unittest.TestCase):
    def test_the_card_fades_in_over_brands_transition_and_goes_at_once_where_the_popup_comes(self):
        from codex_auto_resume.ui.popup import motion
        frame = milliseconds(TRAY / "tip_card.rs", r"const FRAME: Duration = Duration::from_millis\((\d+)\)")
        with mock.patch.object(motion, "GLIDE_FRAME_MS", frame):
            original.StoryTests.test_the_card_fades_in_over_brands_transition_and_goes_at_once_where_the_popup_comes(self)

    def test_the_popup_opens_with_the_products_fade_and_rise_in_frames_of_16_ms(self):
        from codex_auto_resume.ui.popup import motion
        with mock.patch.object(motion, "GLIDE_FRAME_MS", host_glide_frame_ms()):
            original.StoryTests.test_the_popup_opens_with_the_products_fade_and_rise_in_frames_of_16_ms(self)

    def test_the_constant_is_the_host_s(self):
        from codex_auto_resume.ui.popup import motion
        self.assertEqual(motion.GLIDE_FRAME_MS, host_glide_frame_ms())
        self.assertIn("wait.min(BREATH)", (TRAY / "popup/window.rs").read_text(encoding="utf-8"))


class DrawnOnHostTests(unittest.TestCase):
    def test_the_hover_card_stands_beside_the_icon_on_the_taskbar_s_side_as_the_product_places_it(self):
        from codex_auto_resume.ui.tray import tipplan
        source = (TRAY / "tip.rs").read_text(encoding="utf-8")
        self.assertIn("car_surface::popup::placement::place(", source)
        self.assertIn(f"round({tipplan.TIP_GAP:.0f}. * plan.scale)", source)

    def test_the_card_and_the_place_are_the_host_s(self):
        source = (TRAY / "tip_card.rs").read_text(encoding="utf-8")
        self.assertIn("tip::layout(", source)
        self.assertIn("tip::place(&plan, edges(monitor.work), edges(monitor.whole), anchor)", source)


class MotionPopupPlanOnHostTests(unittest.TestCase):
    def setUp(self):
        from codex_auto_resume.ui.popup import motion, window
        for target, name, value in ((window, "FRAME_MS", host_frame_ms()), (motion, "GLIDE_FRAME_MS", host_glide_frame_ms())):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_a_press_waits_then_the_answer_glides_the_switch_for_brand_s_transition_time(self):
        motion_popup.PopupPlanTests.test_a_press_waits_then_the_answer_glides_the_switch_for_brand_s_transition_time(self)

    def test_a_frame_is_held_for_the_popup_s_own_timer_and_the_pointer_s_own_while_it_moves_or_clicks(self):
        motion_popup.PopupPlanTests.test_a_frame_is_held_for_the_popup_s_own_timer_and_the_pointer_s_own_while_it_moves_or_clicks(self)

    def test_the_constants_are_the_host_s(self):
        from codex_auto_resume.ui.popup import motion, window
        self.assertEqual((window.FRAME_MS, motion.GLIDE_FRAME_MS), (host_frame_ms(), host_glide_frame_ms()))


if __name__ == "__main__":
    unittest.main()
