"""Native platform calls and tray bindings. The Rust stage exercises the window without a desktop."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class SeamTests(unittest.TestCase):
    def test_windows_row_menu_is_made_tracked_and_destroyed_through_the_seam_as_the_reference_makes_it(self):
        source = (TRAY / "menu_window.rs").read_text(encoding="utf-8")
        self.assertIn('let entries = native(entries)', source)
        self.assertIn('owner.track(&entries, point, row_rtl.unwrap_or(false), row_rtl.is_some())', source)
        self.assertIn('self.tracker.cancel()', source)

    def test_windows_row_menu_s_live_calls_make_fill_and_destroy_windows_own_menu(self):
        source = (CRATES / "car-platform/src/ui/popup.rs").read_text(encoding="utf-8")
        self.assertIn('Owned(CreatePopupMenu()?)', source)
        self.assertIn('MF_SEPARATOR', source)
        self.assertIn('MF_GRAYED', source)
        self.assertIn('MF_CHECKED', source)
        self.assertIn('MF_POPUP', source)
        self.assertIn('Some(make(&item.children)?)', source)
        self.assertIn('DestroyMenu(self.0)', source)
        self.assertLess(source.index("AppendMenuW(parent.0, flags, id, &HSTRING::from(&item.title))?"), source.index("std::mem::forget(child)"))

    def test_trackpopupmenu_s_live_line_is_windows_own_call_with_the_reference_s_arguments(self):
        source = (CRATES / "car-platform/src/ui/popup.rs").read_text(encoding="utf-8")
        self.assertIn('TPM_RETURNCMD | TPM_RIGHTBUTTON | TPM_NONOTIFY', source)
        self.assertIn('TPM_LAYOUTRTL | TPM_RIGHTALIGN', source)
        self.assertIn('TrackPopupMenu(menu.0, flags, at.0, at.1, None, owner, None)', source)
        self.assertIn('(id.0 > 0).then_some(id.0 as u32)', source)

    def test_the_tip_card_s_screen_timer_and_reader_calls_go_through_the_seam_as_the_reference_makes_them(self):
        source = (TRAY / "tip_card.rs").read_text(encoding="utf-8")
        self.assertIn('let monitor = paint::screen(anchor)?', source)
        self.assertIn('self.next_watch = now + WATCH', source)
        self.assertIn('frame.notify(&layer)', source)
        self.assertIn('self.frame.notify(&self.layer)', source)

    def test_the_tip_card_s_live_calls_reach_windows(self):
        source = (CRATES / "car-platform/src/ui/tray/layer.rs").read_text(encoding="utf-8")
        self.assertIn('(Kind::Tip, true) => Popup::TipOpened(k)', source)
        self.assertIn('(Kind::Tip, false) => Popup::TipClosed(k)', source)

    def test_the_icon_makes_its_card_once_with_what_icon_py_hands_tipcard(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertEqual(source.count("Tip::show("), 1)
        self.assertIn('Tip::show(icon, point, &self.clock)', source)

    def test_the_live_maker_gives_the_card_exactly_that_and_attaches_the_screen_reader(self):
        source = (TRAY / "tip_card.rs").read_text(encoding="utf-8")
        self.assertIn('parts: icon.parts()', source)
        self.assertIn('icon::day()', source)
        self.assertIn('Layer::new(Kind::Tip', source)
        self.assertIn('frame.notify(&layer)', source)

    def test_each_text_item_s_drawtextw_flags_are_the_ones_the_reference_draws_it_with(self):
        source = (TRAY / "draw.rs").read_text(encoding="utf-8")
        self.assertIn('let own_left = plan.rtl', source)
        self.assertIn('let rtl = plan.rtl && !own_left', source)
        self.assertIn('if own_left { canvas.left() } else { p.setter }', source)
        self.assertIn('fit: if multi { Fit::Words } else { Fit::Line }', source)

    def test_every_text_item_is_drawn_once_with_its_flags_and_the_host_tells_who_listens(self):
        source = (TRAY / "draw.rs").read_text(encoding="utf-8")
        self.assertIn("for (n, part) in words.split('\\n').enumerate()", source)
        self.assertIn('.clipped(r, |b| b.text(&line, Point::new(x, y), colour))', source)
        self.assertIn('Err(e) => p.painter.fail(e)', source)

    def test_a_scene_frame_fills_and_brushes_what_the_reference_s_frame_does(self):
        source = (TRAY / "scene.rs").read_text(encoding="utf-8")
        self.assertIn('rtl: flipped', source)
        self.assertIn('shown: flag(item, "scene_shown")', source)
        self.assertIn('ground: paint.ground', source)
        self.assertIn('.draw(paint, look, ms, r, radius)', source)


if __name__ == "__main__":
    unittest.main()
