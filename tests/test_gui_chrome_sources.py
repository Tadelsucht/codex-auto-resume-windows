"""Native title rows, Windows hit testing and the controls that own the caption."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
CRATES = ROOT / "src/rust/crates"


def source(path):
    return " ".join((CRATES / path).read_text(encoding="utf-8").split())


class CaptionTests(unittest.TestCase):
    def test_only_resizable_viewers_offer_maximise(self):
        # Frame is also used by the two editors, which have Close alone.
        callers = {}
        for path in (CRATES / "car-window/src").rglob("*.rs"):
            text = source(path)
            for call in text.split("Frame::new(")[1:]:
                self.assertNotIn(path.name, callers)
                callers[path.name] = 'Some("Maximize")' in call.split(")?;", 1)[0]
        self.assertEqual(callers, {"log.rs": True, "report.rs": True, "versions.rs": True, "message.rs": False})
        self.assertIn("maximise: Some(&self.maximise)", source("car-window/src/timeline.rs"))
        self.assertIn("maximise: None", source("car-window/src/app/dialogs/asked.rs"))
        other = ROOT / "src/advanced/rust/crates/car-adv-window/src"
        if other.is_dir():
            pages = [page.split("maximise:", 1) for p in other.rglob("*.rs")
                     for page in source(p).split("Answer::Page {")[1:]]
            self.assertGreaterEqual(len(pages), 4)
            for page in pages:
                self.assertEqual(page[1].split(",", 1)[0].strip(), "None")
        dialog = source("car-ui/src/dialog.rs")
        self.assertIn("let minimise = max_word.map(", dialog)
        self.assertIn("let maximise = max_word.map(", dialog)
        self.assertIn("controls::Ability::Off", dialog)
        self.assertIn("button(Command::Close, prompt.close)", dialog)
        self.assertIn("w.act(ui::frame::Button::Maximise)", source("car-window/src/app/dialogs/own.rs"))

    def test_the_heading_and_its_padding_count_towards_screen_fit(self):
        dialog = source("car-ui/src/dialog.rs")
        self.assertLess(dialog.index("let strip = tree"), dialog.index("let card = add("))
        self.assertIn("Edges::of(exact(8.), 0.)", dialog)
        self.assertIn("line.max(exact(buttons::HEIGHT))", dialog)
        self.assertIn("Words::new(prompt.title, Role::Heading", dialog)
        self.assertIn("height: tree.tall(width, m)", dialog)
        self.assertIn("solid: vec![self.tree.pixels(self.card)]", dialog)
        self.assertIn("(624., 545.)", source("car-window/src/tools/message.rs"))
        self.assertIn(".fitting((m.dpi.dips(m.work.w), m.dpi.dips(m.work.h)), (816., 599.))",
                      source("car-window/src/app/preferences.rs"))
        self.assertGreaterEqual(599, 545 + 8 + 26 + 8 + 8)

    def test_actions_are_client_rectangles_before_the_first_hit(self):
        window = source("car-window/src/header.rs")
        self.assertIn("h.caption.solid = tabs .iter() .copied() .chain(pill) .chain(footer.into_iter().flatten()) "
                      ".chain([page]) .map(|id| tree.pixels(id))", window)
        setup = source("car-installer/src/view.rs")
        self.assertIn("chrome::header(card, dpi, self.flow", setup)
        self.assertIn("caption.solid.push(mount.tree.pixels(body))", setup)
        self.assertIn("for &(_, id) in &actions { caption.solid.push(mount.tree.pixels(id))", setup)
        edge = source("car-platform/src/ui/edge.rs")
        self.assertIn("Corner::Round | Corner::Square => DWMWCP_ROUND", edge)
        self.assertIn("attribute(self.gate.window, DWMWA_WINDOW_CORNER_PREFERENCE, corner.0)", edge)
        self.assertIn("ask(DWMWA_USE_IMMERSIVE_DARK_MODE, dark.into())", edge)

    def test_windows_supplies_names_and_snap_hover_but_never_a_second_press(self):
        window = source("car-platform/src/ui/window.rs")
        for name in ("SC_MINIMIZE", "SC_MAXIMIZE", "SC_RESTORE", "SC_CLOSE"):
            self.assertIn(name, window)
        self.assertIn("GetSystemMenu(self.handle(), false)", window)
        self.assertIn("GetMenuStringW(menu, command, Some(&mut text), MF_BYCOMMAND)", window)
        chrome = source("car-ui/src/chrome.rs")
        self.assertIn("tab_stop: false, ..Access::pressed(Kind::Button, &self.name, Action::Press", chrome)
        self.assertIn("snap_layouts && self.command == Button::Maximise", chrome)
        answer = source("car-platform/src/ui/window/answer.rs")
        self.assertIn("hit(at, size, self.grip(window), &caption)", answer)
        self.assertIn("button != Button::Maximise", answer)
        presses = answer.split("WM_NCLBUTTONDOWN | WM_NCLBUTTONDBLCLK =>", 1)[1].split("_ => self.input", 1)[0]
        self.assertEqual(presses.count("Hit::button(w.0 as i32)?"), 2)
        self.assertEqual(presses.count("DONE"), 2)
        self.assertNotIn("default(", presses)
        self.assertIn("WM_NCLBUTTONUP", presses)
        self.assertIn("if acts { act(window, button); }", presses)
        self.assertIn("PostMessageW(", answer)
        self.assertIn("Stance::Maximised => SC_RESTORE", answer)

    def test_button_dimensions_and_all_four_looks(self):
        buttons = source("car-platform/src/ui/frame/buttons.rs")
        for key, value in (("WIDTH", "34.0"), ("HEIGHT", "26.0"), ("GAP", "4.0"), ("GLYPH", "10.0"),
                           ("GLYPH_CORNER", "2.0"), ("STROKE", "1.3")):
            self.assertIn(f"const {key}: f32 = {value};", buttons)
        for piece in ("INSET: (f32, f32) = (10.0, 10.0)", "(STROKE * factor).max(1.0 / dpi.scale())",
                      "muted.at(0.43)", "mix(tints.danger, tints.ink, 0.15)", "well: true",
                      "own.highlight, own.highlight, own.highlight_text", "if down { tints.line } else { tints.inset }"):
            self.assertIn(piece, buttons)
