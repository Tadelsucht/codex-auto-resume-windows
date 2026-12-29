"""LED1 gui_list_composited_paint.

The retained list has no ListView child, header HWND or nested WM_PAINT
debt to settle. The first nine WinForms message-order probes therefore
retire with that control. car-window/src/app/first_frame_tests.rs checks
the first painted frame after each press in both themes.
"""
from pathlib import Path
import unittest


CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"


class ListPaintTests(unittest.TestCase):
    def test_the_scene_paints_the_list_ground_and_contents_in_the_same_pass(self):
        scene = (CRATES / "car-window/src/app/scene.rs").read_text(encoding="utf-8")
        self.assertIn("tree.paint(&paint, area)", scene)
        view = (CRATES / "car-ui/src/list/view.rs").read_text(encoding="utf-8")
        paint = view.split("fn paint(", 1)[1].split("\n    }", 1)[0]
        self.assertLess(paint.index("w.painter.fill(rect, card)"), paint.index("self.draw(w, &v)"))

    def test_no_separate_native_list_or_header_waits_for_a_second_paint(self):
        for source in (CRATES / "car-ui/src/list").rglob("*.rs"):
            with self.subTest(source=source):
                self.assertNotRegex(source.read_text(encoding="utf-8"), r"(?i)SysListView32|SysHeader32|CreateWindowEx")


if __name__ == "__main__":
    unittest.main()
