"""Page swaps build the next view before submitting it. See car-installer/src/frames.rs."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class PageSwapTests(unittest.TestCase):
    def test_it_went_through_every_page(self):
        source = (CRATES / "car-installer/src/window.rs").read_text(encoding="utf-8")
        self.assertIn('Page::Welcome => self.show(Page::Options, clock)', source)
        self.assertIn('self.show(Page::Progress, clock)', source)
        self.assertIn('self.show(Page::Finish, clock)', source)

    def test_no_control_of_a_new_page_comes_while_the_window_paints(self):
        source = (CRATES / "car-installer/src/native.rs").read_text(encoding="utf-8")
        self.assertRegex(source, '(?s)let mut next = Layout \\{.*?\\.build\\(&self.window\\);.*?self.view = next;')

    def test_each_page_change_is_painted_whole_at_once(self):
        source = (CRATES / "car-installer/src/native.rs").read_text(encoding="utf-8")
        self.assertIn('submit: impl FnOnce(', source)
        self.assertRegex(source, '(?s)let shown = submit\\(&areas,.*?view.tree.paint\\(&paint, area\\);.*?reveal.paint\\(view, &paint\\);.*?view.paint_list\\(&paint\\)')

    def test_the_window_keeps_its_size_through_every_page_change(self):
        source = (CRATES / "car-installer/src/native.rs").read_text(encoding="utf-8")
        self.assertRegex(source, '(?s)if \\(at.w, at.h\\) != \\(view.room.width, view.room.height\\) \\{.*?resize\\(at\\)')



class PageSwapSourceTests(unittest.TestCase):
    def test_every_page_change_holds_the_painting_and_paints_once(self):
        source = (CRATES / "car-installer/src/native.rs").read_text(encoding="utf-8")
        self.assertRegex(source, '(?s)view.tree.settle\\(clock\\);.*?let areas = view.tree.take_dirty\\(\\);.*?let shown = submit\\(&areas,.*?reveal.settle\\(clock\\)')


if __name__ == "__main__":
    unittest.main()
