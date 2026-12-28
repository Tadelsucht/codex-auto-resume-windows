"""The live frame must use the same caption, client and grip rules as the mounted tests."""
from pathlib import Path
import unittest


CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"
PLATFORM = CRATES / "car-platform/src/ui"


class FrameTests(unittest.TestCase):
    def test_maximised_client_leaves_only_the_current_monitors_auto_hide_edges(self):
        answer = (PLATFORM / "window/answer.rs").read_text(encoding="utf-8")
        self.assertIn("WM_NCCALCSIZE if l.0 != 0 => self.client(window, w, l)", answer)
        self.assertIn("let maximised = stance(window) == Stance::Maximised;", answer)
        self.assertRegex(answer, r"if maximised && let Some\(monitor\) = Screens::now\(\).of\(whole\) \{\s*"
                                 r"area = Bars::of\(monitor.whole\).left_free\(area, monitor.whole\);")
        frame = (PLATFORM / "frame.rs").read_text(encoding="utf-8")
        self.assertIn("(computed.x - whole.x).max(0)", frame)
        self.assertIn("let top = whole.y + overhang", frame)

    def test_the_installed_caption_uses_the_windows_resize_band(self):
        app = (CRATES / "car-window/src/app.rs").read_text(encoding="utf-8")
        self.assertIn("window.set_caption(shell.header.caption.clone())", app)
        self.assertIn("window.set_caption(caption)", app)
        answer = (PLATFORM / "window/answer.rs").read_text(encoding="utf-8")
        self.assertIn("hit(at, size, self.grip(window), &caption)", answer)
        self.assertIn("let band = dpi::band(self.dpi.get())", answer)
        self.assertRegex(answer, r"Corner::Squircle => Grip::All \{\s*band,\s*span: edge.span\(\)")
        header = (CRATES / "car-window/src/header.rs").read_text(encoding="utf-8")
        self.assertIn('let footer = (data.page == "settings").then(', header)

    def test_the_title_strip_adds_eight_pixels_above_and_below_the_taller_of_button_and_text(self):
        dialog = (CRATES / "car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn("column().pad(Edges::of(exact(8.), 0.))", dialog)
        self.assertIn(".least(0., line.max(exact(buttons::HEIGHT)))", dialog)
        self.assertIn("height: tree.tall(width, m)", dialog)

    def test_an_unavailable_button_is_gray_text_only_in_high_contrast(self):
        buttons = (PLATFORM / "frame/buttons.rs").read_text(encoding="utf-8")
        self.assertIn("tints.contrast.map_or(muted.at(0.43), |own| own.grey)", buttons)
        self.assertIn("tints.contrast.map_or(tints.muted, |own| own.text)", buttons)


if __name__ == "__main__":
    unittest.main()
