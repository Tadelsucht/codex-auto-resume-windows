"""The Dashboard and installer use the pinned job scale and Windows script faces."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"


def rust(path):
    return (CRATES / path).read_text(encoding="utf-8")


class PinnedFaceTests(unittest.TestCase):
    def test_the_dashboard_drawn_for_a_picture_starts_from_segoe_ui(self):
        job = rust("car-ui/src/render_job/window.rs")
        self.assertIn('.ok_or("the job pins no scale")?', job)
        self.assertIn("scale: grown(scale, job)", job)
        self.assertIn("setter: setter(drawing, &look.locale)", job)
        self.assertIn("Typesetter::new(drawing, locale, reading)", job)
        self.assertIn('pub const SEGOE: &str = "Segoe UI";', rust("car-platform/src/typeface.rs"))
        self.assertIn(".map_or(SEGOE, |(_, face)| face)", rust("car-platform/src/ui/text.rs"))

    def test_each_language_then_takes_its_own_windows_face(self):
        faces = rust("car-platform/src/typeface.rs")
        for language, face in (("ko", "Malgun Gothic"), ("ja", "Yu Gothic UI"), ("zh-CN", "Microsoft YaHei UI"),
                               ("zh-TW", "Microsoft JhengHei UI"), ("th", "Leelawadee UI")):
            self.assertIn('("%s", "%s")' % (language, face), faces)
        self.assertIn("face: face_of(language)", rust("car-platform/src/ui/text.rs"))

    def test_the_setup_window_drawn_for_a_picture_starts_from_segoe_ui(self):
        job = rust("car-installer/src/render_job.rs")
        self.assertIn('let t = typesetter(&d, locale, flow)', job)
        self.assertIn("text: TextSize::default()", job)
        self.assertIn("scale: self.scale", job)
        self.assertRegex(rust("car-installer/src/native.rs"), r"Typesetter::new\(\s+drawing,\s+locale,")

if __name__ == "__main__":
    unittest.main()
