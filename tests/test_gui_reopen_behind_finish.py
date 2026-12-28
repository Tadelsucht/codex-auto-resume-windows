"""A window reopened by setup stays behind the active window without taking its keyboard or becoming topmost."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_placement_before_and_after_show_never_activates_or_raises(self):
        source = (ROOT / "car-window/src/app.rs").read_text(encoding="utf-8")
        show = source.index("window.show(presentation(")
        self.assertIn("window.stand_behind_front();", source[:show])
        self.assertIn("window.stand_behind_front();", source[show:])
        self.assertIn("behind && request.maximized", source)
        peer = (ROOT / "car-platform/src/ui/peer.rs").read_text(encoding="utf-8")
        front = peer.split("fn stands_before(", 1)[1].split("#[cfg(test)]", 1)[0]
        for guard in ("front.visible", "!front.ours", "!front.minimised", "!front.topmost",
                      "front.is_invalid() || front == window", "process == std::process::id()",
                      "IsWindowVisible(front)", "IsIconic(front)", "WS_EX_TOPMOST"):
            self.assertIn(guard, front)
        call = " ".join(front.split())
        self.assertIn("SetWindowPos( window, Some(front), 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE,", call)
        self.assertNotIn("HWND_TOPMOST", front)
