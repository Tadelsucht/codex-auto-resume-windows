"""Opening the native window. The GUI-lock runner owns timing on a quiet desktop.

Rust has no CLR profile, JIT or WinForms font collection to turn off for a
relative speed comparison. Keep the absolute budgets from process creation
and through the first font measurement. The single canvas replaces the
individually painted child handles. Its pixels are checked in first_frame_tests.rs.
"""
import json
import os
from pathlib import Path
import statistics
import subprocess
import unittest

WORKSPACE = Path(__file__).resolve().parents[1] / "src/rust"
WINDOW = WORKSPACE / "crates/car-window/src"


class SourceTests(unittest.TestCase):
    def test_the_completed_canvas_reaches_windows_before_reveal(self):
        app = (WINDOW / "app.rs").read_text(encoding="utf-8")
        scene = (WINDOW / "app/scene.rs").read_text(encoding="utf-8")
        native = (WORKSPACE / "crates/car-platform/src/ui/window.rs").read_text(encoding="utf-8")
        self.assertIn("tree.paint(&paint, area)", scene)
        self.assertLess(app.index("surface.paint("), app.index("Shown::Yes =>"))
        self.assertLess(app.index("Shown::Yes =>"), app.index("window.drawn();"))
        self.assertLess(app.index("window.drawn();"), app.index("window.open_to_others("))
        drawn = native.split("pub fn drawn(&self)", 1)[1].split("pub fn covered", 1)[0]
        self.assertLess(drawn.index("DwmFlush()"), drawn.index("self.inner.unveil()"))

    def test_timing_is_only_taken_for_the_probe_and_includes_first_layout(self):
        app = (WINDOW / "app.rs").read_text(encoding="utf-8")
        start = app.index("probe.as_ref().map(|_| Instant::now())")
        self.assertLess(start, app.index("let setter = setter("))
        self.assertLess(app.index("crate::pages::needed("), app.index("measure::font_elapsed("))
        self.assertLess(app.index("return p.frames("), app.index("show(&window, &request, behind);"))
        probe = (WINDOW / "app/measure.rs").read_text(encoding="utf-8")
        self.assertIn("ownnumbers::creation()", probe)
        self.assertIn("self.before + self.start.elapsed()", probe)
        self.assertLess(probe.index("surface.paint(canvas, s)? != Shown::Yes"),
                        probe.index("let first = self.elapsed()"))


@unittest.skipUnless(os.name == "nt" and os.environ.get("CAR_GUI_LOCKED") == "1",
                     "requires the GUI-lock runner for timing")
class FirstFrameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        target = Path(os.environ.get("CARGO_TARGET_DIR") or WORKSPACE / "target").resolve()
        subprocess.run(["cargo", "build", "-j", "3", "--locked", "--release",
                        "-p", "car-window", "--example", "opening", "--target-dir", str(target)],
                       cwd=WORKSPACE, check=True, timeout=900, creationflags=subprocess.CREATE_NO_WINDOW)
        program = target / "release/examples/opening.exe"
        cls.runs = [json.loads(subprocess.check_output([str(program)], timeout=90,
                                                       creationflags=subprocess.CREATE_NO_WINDOW)) for _ in range(4)]

    def test_the_first_frame_comes_within_its_budget(self):
        budget = 4000 if os.environ.get("GITHUB_ACTIONS") else 2500
        self.assertLessEqual(min(row["first_frame_ms"] for row in self.runs[1:]), budget)
        for row in self.runs:
            self.assertGreater(row["window_ms"], 0)
            self.assertLess(row["window_ms"], row["first_frame_ms"])

    def test_the_windows_first_font_waits_for_no_font_collection(self):
        self.assertLessEqual(statistics.median(row["font_ms"] for row in self.runs), 250)
