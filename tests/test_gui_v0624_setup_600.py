"""The installer chooses the larger of its opening height and the space its pages need."""
import unittest

from setup_native import source


class SourceTests(unittest.TestCase):
    def test_the_height_is_the_larger_of_600_and_what_the_pages_need(self):
        view = source("view")
        self.assertIn("let width = px(600);", view)
        self.assertIn("let needed = 4 * pad + head + px(32) + tallest + button_h;", view)
        self.assertIn("let floor = if self.work_height > 0 {", view)
        self.assertIn("px(600).min(self.work_height)", view)
        self.assertIn("let height = needed.max(floor);", view)
