"""Check the native message path alongside car-platform's edge window tests."""
from pathlib import Path
import unittest

UI = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates" / "car-platform" / "src" / "ui"


class CornerSyncTests(unittest.TestCase):
    def test_contrast_changes_reconsider_the_corner_before_notifying_the_window(self):
        answer = (UI / "window" / "answer.rs").read_text(encoding="utf-8")
        change = answer.split("WM_SETTINGCHANGE |", 1)[1].split("return None;", 1)[0]
        self.assertLess(change.index("self.sync();"), change.index("self.tell(Event::Around"))
        edge = (UI / "edge.rs").read_text(encoding="utf-8")
        self.assertIn("contrast: asked.is_ok() && contrast.dwFlags.contains(HCF_HIGHCONTRASTON)", edge)
        sync = edge.split("pub fn sync(", 1)[1].split("fn prefer(", 1)[0]
        self.assertIn("Room::now(self.wanted && state.failed.is_none())", sync)
        self.assertIn("self.become_corner(&mut state, due)", sync)
        self.assertIn("state.cut.whole()", sync)
        self.assertIn("show(companion.window.handle(), false)", sync)

    def test_the_owned_companion_follows_the_region_and_visibility(self):
        edge = (UI / "edge.rs").read_text(encoding="utf-8")
        self.assertIn("owner: Some(self.gate.window)", edge)
        follow = edge.split("fn follow(", 1)[1].split("fn picture(", 1)[0]
        self.assertIn("self.shape(state, now, beside)?", follow)
        self.assertIn("state.cut.cut(&rim)?", follow)
        self.assertIn("layer::slide(companion.window.handle(), beside)?", follow)
        self.assertIn("show(companion.window.handle(), self.gate.open())", follow)


if __name__ == "__main__":
    unittest.main()
