"""Check the corner requested by motion, stills and capture against the native renderer.

car-platform/src/ui/edge/rim/tests.rs checks the composited pixels, ownership and cost.
The dialog tests also use the independent brand outline below.
"""
from pathlib import Path
import unittest

from codex_auto_resume import brand
from codex_auto_resume.brand import shape

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "src" / "rust" / "crates" / "car-ui" / "src"


class _Ideal:
    """The corner as it should look, worked out from brand/shape.py alone: each pixel's coverage by the window's outline
    and by the one a hairline inside it, 16 x 16 samples where the outline passes, and the shadow's light."""

    def __init__(self, width, height, radius, smoothing, hair, reach, drop):
        self.width, self.height, self.radius, self.smoothing = width, height, radius, smoothing
        self.hair, self.reach, self.drop = hair, reach, drop
        self.outer_rect = (0.0, 0.0, float(width), float(height))
        self.inner_rect = (float(hair), float(hair), float(width - hair), float(height - hair))
        self.corner = shape.corner(radius, smoothing, min(width, height) / 2.0).p + hair + 2
        self.cache = {}

    def _cover(self, x, y, rect, radius):
        left, top, right, bottom = rect
        half_w, half_h = (right - left) / 2.0, (bottom - top) / 2.0
        d = shape.distance(x + 0.5 - (left + right) / 2.0, y + 0.5 - (top + bottom) / 2.0, half_w, half_h, radius, self.smoothing)
        if d <= -1.5:
            return 1.0
        if d >= 1.5:
            return 0.0
        inside = sum(1 for j in range(16) for i in range(16)
                     if shape.inside(x + (i + 0.5) / 16.0, y + (j + 0.5) / 16.0, rect, radius, self.smoothing))
        return inside / 256.0

    def covers(self, x, y):
        """(outer, inner) coverage of the window's pixel (x, y); (0, 0) outside the window."""
        if x < 0 or y < 0 or x >= self.width or y >= self.height:
            return 0.0, 0.0
        xx, yy = min(x, self.width - 1 - x), min(y, self.height - 1 - y)
        if xx >= self.corner or yy >= self.corner:
            return 1.0, 1.0 if (xx >= self.hair and yy >= self.hair) else 0.0
        key = (xx, yy)
        if key not in self.cache:
            self.cache[key] = (self._cover(xx, yy, self.outer_rect, self.radius),
                               self._cover(xx, yy, self.inner_rect, max(0.0, self.radius - self.hair)))
        return self.cache[key]

    def shadow(self, x, y):
        d = shape.distance(x + 0.5 - self.width / 2.0, y + 0.5 - self.drop - self.height / 2.0, self.width / 2.0,
                           self.height / 2.0, self.radius, self.smoothing)
        layers = max(0.0, min(self.reach, self.reach - d))
        return 1.0 - (1.0 - 0.17 / self.reach) ** layers


class StillTests(unittest.TestCase):
    """5.6: a still's corner is cut by the same decision - the window's own corner at the still's scale while the switch
    is on, Windows' 8 px circle as today while it is off."""

    def test_the_still_job_names_the_corner_only_while_the_switch_is_on(self):
        import sys
        from unittest import mock
        sys.path.insert(0, str(ROOT / "scripts" / "build"))
        try:
            import make_screenshots as shots
        finally:
            sys.path.remove(str(ROOT / "scripts" / "build"))
        self.assertEqual(shots.still_job(shots.PINNED_DPI), {"radius": 12, "dpi": shots.PINNED_DPI, "corner": "squircle"})
        with mock.patch.object(brand, "WINDOW_SQUIRCLE", False):
            self.assertEqual(shots.still_job(shots.PINNED_DPI), {"radius": 12, "dpi": shots.PINNED_DPI})

    def test_the_frames_held_to_the_stills_are_cut_by_the_same_edge(self):
        # The motion, its fidelity check and the Advanced-page pictures lay the render's frames in the stills' chrome and
        # hold them to the stills: while the stills carry the window's own edge (the squircle corner and its hairline along
        # every side), each frame must too, or every page differs from its still by the hairline (v0.6.24: 4,882 px).
        import sys
        from unittest import mock
        sys.path.insert(0, str(ROOT / "scripts" / "build"))
        try:
            import make_screenshots as shots
            import motion_window
        finally:
            sys.path.remove(str(ROOT / "scripts" / "build"))
        self.assertEqual(motion_window.frame_edge(), {"edge_dpi": shots.PINNED_DPI})
        with mock.patch.object(brand, "WINDOW_SQUIRCLE", False):
            self.assertEqual(motion_window.frame_edge(), {})
        for name in ("motion_window.py", "motion_fidelity.py", "advanced_shots.py"):
            self.assertIn("frame_edge()", (ROOT / "scripts" / "build" / name).read_text(encoding="utf-8"), name)
        frames = (UI / "render_job" / "window.rs").read_text(encoding="utf-8")
        self.assertIn('edge_dpi: number(&job["edge_dpi"])', frames)
        cut = "cut(Corner::Own, settings.edge_dpi)"
        overlay = frames.index("drawn(Part::Over")
        self.assertLess(frames.index(cut), overlay)
        self.assertGreater(frames.rindex(cut), overlay)

    def test_the_render_and_the_capture_cut_by_the_same_decision(self):
        self.assertIs(brand.WINDOW_SQUIRCLE, True)
        frames = (UI / "render_job" / "window.rs").read_text(encoding="utf-8")
        self.assertRegex(frames, r'if still\["corner"\] == "squircle" \{\s*Corner::Own')
        self.assertIn('Corner::Round(number(&still["radius"]))', frames)
        self.assertIn('(corner, number(&still["dpi"]))', frames)
        still = frames.split("let still = settings.still.map", 1)[1]
        self.assertIn("window.cut(&mut picture, &open.look, corner, dpi)", still)
        chrome = (UI / "chrome.rs").read_text(encoding="utf-8")
        self.assertIn("corner: WINDOW_SQUIRCLE.b()", chrome)
        self.assertIn("radius: theme.radius(Corner::Card,", chrome)
        own = chrome.split("Cut::Own =>", 1)[1].split("Cut::Round", 1)[0]
        self.assertIn("Dpi::new(dpi).scale()", own)
        self.assertIn("rim.cut_still(&look, &mut picture.bytes)", own)
        script = (ROOT / "scripts" / "build" / "capture_window.ps1").read_text(encoding="utf-8")
        for step in ("GetWindowRgn($handle, $own) -gt 1", "[System.Drawing.Region]::FromHrgn($own)",
                     "$shaped.Translate(-$cropLeft, 0)", "$paint.FillRegion($brush, $shaped)", "$radius = 0"):
            self.assertIn(step, script)
        # The region's cut comes before Windows' circle, which it turns off.
        self.assertLess(script.index("GetWindowRgn($handle"), script.index("$path.AddArc(0, 0, $d, $d, 180, 90)"))

if __name__ == "__main__":
    unittest.main()
