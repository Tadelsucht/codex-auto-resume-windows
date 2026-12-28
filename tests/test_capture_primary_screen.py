"""Offscreen pictures use the job dimensions regardless of the monitor under the pointer."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"


class CaptureOpensOnThePrimaryScreenTests(unittest.TestCase):
    def test_a_person_opens_on_the_pointer_monitor_unless_restoring_bounds(self):
        app = (CRATES / "car-window/src/app.rs").read_text(encoding="utf-8")
        self.assertIn("screens.of(request.bounds.unwrap_or_else(desktop::pointer))", app)
        self.assertIn("let dpi = drawn_at(monitor.dpi, factor);", app)
        self.assertIn("opening(monitor.work, dpi, &request, 0)", app)

    def test_both_picture_jobs_require_their_own_scale(self):
        for path, refusal, layout in [
            ("car-ui/src/render_job/window.rs", "the job pins no scale", "scale: grown(scale, job)"),
            ("car-installer/src/render_job.rs", "missing scale", "Bitmap::new(d, width, height, room.scale"),
        ]:
            with self.subTest(path=path):
                source = (CRATES / path).read_text(encoding="utf-8")
                self.assertIn('scale = job["scale"]', source)
                self.assertIn(f'.ok_or("{refusal}")?', source)
                self.assertIn(layout, source)
                self.assertNotIn("desktop::pointer", source)
                self.assertNotIn("GetCursorPos", source)


if __name__ == "__main__":
    unittest.main()
