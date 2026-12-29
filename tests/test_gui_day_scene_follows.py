"""The native scene follows the local date and Windows' motion events.

The offscreen clock transitions live in car-ui/src/days/tests.rs.
"""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"
WINDOW = CRATES / "car-window/src"


class SceneWiringTests(unittest.TestCase):
    def test_a_tick_checks_the_date_and_only_a_change_replaces_the_band(self):
        app = (WINDOW / "app.rs").read_text(encoding="utf-8")
        self.assertIn("tick = now + Duration::from_secs(1)", app)
        tick = app.split("if due {")[-1].split("data.preview_due", 1)[0]
        self.assertIn("let (year, month, day) = desktop::today();", tick)
        self.assertIn("surface.follow_day(", tick)
        self.assertIn("Day::on(year, month, day)", tick)
        scene = (WINDOW / "app/scene.rs").read_text(encoding="utf-8")
        follow = scene.split("fn follow_day(", 1)[1].split("\n    }", 1)[0]
        self.assertRegex(follow, r"if day == self\.egg_day \{\s*return;\s*\}\s*self\.egg_day = day;")
        self.assertIn("Theme::new(t.appearance(), t.design(), day)", follow)
        self.assertIn("self.skin.set_theme(next)", follow)
        self.assertIn("s.shell.place_day(", follow)

    def test_lock_power_and_animation_changes_reach_the_clock(self):
        answer = (CRATES / "car-platform/src/ui/window/answer.rs").read_text(encoding="utf-8")
        self.assertIn("WTS_SESSION_LOCK => self.see(Unseen::Locked, true)", answer)
        self.assertIn("WTS_SESSION_UNLOCK => self.see(Unseen::Locked, false)", answer)
        app = (WINDOW / "app.rs").read_text(encoding="utf-8")
        self.assertRegex(app, r"Event::Seen\(seen\) => \{\s*quiet\.unseen = !seen;\s*"
                              r"state\.borrow\(\)\.clock\.set_motion\(Motion::of\(quiet\)\)")
        self.assertIn("quiet.animations_off = !desktop::animations()", app)
        self.assertIn("let mut quiet = motion(&prefs);", app)
        opening = (WINDOW / "app/opening.rs").read_text(encoding="utf-8")
        motion = opening.split("pub(super) fn motion(", 1)[1].split("pub(super) fn stamp(", 1)[0]
        self.assertIn("battery_saver: car_platform::presence::battery_saver()", motion)
        self.assertIn("animations_off: !desktop::animations()", motion)
        self.assertIn("Around::Power) => replacement::battery(", app)
        tick = app.split("if due {")[-1].split("data.preview_due", 1)[0]
        self.assertIn("replacement::battery(", tick)
        self.assertIn("car_platform::presence::battery_saver()", tick)
        clock = (CRATES / "car-ui/src/clock.rs").read_text(encoding="utf-8")
        self.assertIn("BREATH: Duration = Duration::from_millis(33)", clock)


if __name__ == "__main__":
    unittest.main()
