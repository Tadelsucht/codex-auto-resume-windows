"""Finish uses the same single-instance Dashboard handoff as a replacement.

car-installer/src/dashboard.rs exercises each branch, and tests/dashboard_once.rs
runs the real open function with isolated process and launch records. The platform's
ui/peer/tests.rs checks the request bytes against the receiver.
"""
import unittest

from setup_native import source


class FinishOpensOnceSourceTests(unittest.TestCase):
    def test_finish_opens_the_dashboard_through_the_shared_look(self):
        live = source("live")
        self.assertEqual(live.count("dashboard::open("), 1)
        self.assertRegex(live, r"if done\.dashboard \{\s*dashboard::open\(&root, None\);")
        self.assertIn("car_installer::dashboard::open(&root, page)", source("maintenance", "window"))
        self.assertNotIn("SystemStarter", live)

    def test_the_look_is_compiled_into_the_setup_program(self):
        self.assertIn("pub mod dashboard;", source("lib"))
        look = source("dashboard")
        self.assertIn("there && (hand() || starting() || launch())", look)
        # What it is handed, in the order the look asks: an open window first, then one that starts, then a new one.
        self.assertRegex(look, r"\|name\| peer::to_an_open_one\(name, None, None\),\s*"
                               r"peer::runs_already,\s*"
                               r"\|start\| SystemStarter\.launch\(start\)")
        self.assertRegex(look, r"once\(\s*Path::new\(name\)\.is_file\(\),\s*"
                               r"\|\| hand\(name\),\s*"
                               r"\|\| running\(name\),\s*"
                               r"\|\| launch\(&start\)")
        self.assertEqual(look.count(".launch("), 1)

    def test_the_mark_and_the_answer_are_the_window_s_own(self):
        sender = source("handover", "platform")
        receiver = source("ui/window/answer", "platform")
        self.assertIn("WM_COPYDATA,", sender)
        self.assertIn("dwData: OPEN_REQUEST_MARK,", sender)
        self.assertIn("answer == OPEN_REQUEST_TAKEN", sender)
        self.assertIn("WM_COPYDATA =>", receiver)
        self.assertIn("peer::received(l)", receiver)
        self.assertIn("copy.dwData != OPEN_REQUEST_MARK", source("ui/peer", "platform"))
        self.assertIn("LRESULT(crate::handover::OPEN_REQUEST_TAKEN as isize)", receiver)


if __name__ == "__main__":
    unittest.main()
