"""The setup frame, live and in the renderer.

The old WinForms window and corner HWND probes move to platform tests
setup_is_fixed_with_either_corner_policy and fixed_taskbar_program_and_external_close.
Installer contracts/sizing.rs covers client dimensions, drag and button hits,
placement and locale changes. render_job/tests.rs checks the cut image.
"""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT / "src", ROOT / "scripts/build"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

CRATES = ROOT / "src/rust/crates"
UI = CRATES / "car-platform/src/ui"
SETUP = CRATES / "car-installer/src"


class SourceTests(unittest.TestCase):
    def test_the_setup_window_asks_for_its_corner_with_the_dashboard_s_one_policy(self):
        plan = (SETUP / "view.rs").read_text(encoding="utf-8").split("fn plan_for", 1)[1].split("\n    }", 1)[0]
        self.assertIn("kind: Kind::Installer { owner }", plan)
        self.assertIn("framed: Some(chrome::framed(theme))", plan)
        self.assertIn("Sizes::new((width as f32 / scale, height as f32 / scale)", plan)
        window = (UI / "window.rs").read_text(encoding="utf-8")
        self.assertIn("Edge::new(handle, framed.route, framed.corner, framed.look)", window)
        edge = (UI / "edge.rs").read_text(encoding="utf-8")
        self.assertIn("Corner::of(Room::now(wanted), stance(window))", edge)
        self.assertIn("Corner::of(Room::now(self.wanted && !failed), stance(self.gate.window))", edge)
        self.assertRegex(edge, r"if IsIconic\(window\).as_bool\(\) \{\s*Stance::Minimised")

    def test_every_way_the_setup_window_is_shown_is_that_one_window(self):
        native = (SETUP / "native.rs").read_text(encoding="utf-8")
        self.assertEqual(native.count("Handle::new("), 1)
        self.assertIn("Handle::new(view.plan_for(&theme, work, owner), receiver)", native)
        self.assertIn("self.handle.set_sizes(s.view.plan(s.skin.theme(), at).sizes)", native)
        self.assertIn("self.handle.set_caption(s.view.caption.clone())", native)

    def test_the_resize_bands_are_a_sizable_window_s_alone(self):
        plan = (UI / "window/plan.rs").read_text(encoding="utf-8")
        self.assertIn("Kind::Installer { owner } => crate::ui::installer::style(owner.is_some())", plan)
        style = (UI / "installer.rs").read_text(encoding="utf-8").split("fn style(", 1)[1].split("\n}", 1)[0]
        self.assertIn("WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX", style)
        self.assertNotRegex(style, "WS_THICKFRAME|WS_MAXIMIZEBOX")
        grip = (UI / "window/answer.rs").read_text(encoding="utf-8").split("fn grip(", 1)[1]
        self.assertLess(grip.index("if !self.sizable"), grip.index("return Grip::Fixed"))
        self.assertLess(grip.index("return Grip::Fixed"), grip.index("dpi::band"))

    def test_the_setup_window_s_drawing_cuts_the_same_corner(self):
        renderer = (SETUP / "render_job.rs").read_text(encoding="utf-8")
        self.assertIn('still["corner"] == "squircle"', renderer)
        self.assertIn("chrome::cut(&mut picture, &theme, corner, dpi)", renderer)
        self.assertIn("chrome::cut(&mut pic, &theme, Corner::Own, edge)", renderer)

    def test_the_install_motion_asks_for_the_corner_while_the_switch_is_on(self):
        from unittest import mock
        from codex_auto_resume import brand
        import make_install_motion as motion
        import make_screenshots as shots
        plan = motion.load("install-en")
        job = motion.job(plan, [], Path("frames"))
        self.assertEqual(job.get("edge_dpi"), shots.PINNED_DPI if brand.WINDOW_SQUIRCLE else None)
        with mock.patch.object(brand, "WINDOW_SQUIRCLE", False):
            self.assertNotIn("edge_dpi", motion.job(plan, [], Path("frames")))
        source = (ROOT / "scripts" / "build" / "make_install_motion.py").read_text(encoding="utf-8")
        fidelity = source[source.index("def check_fidelity"):source.index("def draw_still")]
        self.assertIn("**motion_window.frame_edge()", fidelity, "the Welcome page held to the still is cut as the still is")
        still = source[source.index("def draw_still"):source.index("def render_input")]
        self.assertIn('"still": make_screenshots.still_job(make_screenshots.PINNED_DPI)', still,
                      "the still's job names the corner (make_screenshots.still_job)")


if __name__ == "__main__":
    unittest.main()
