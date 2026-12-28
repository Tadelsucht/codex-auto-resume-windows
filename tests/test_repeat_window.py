"""The Dashboard repeat case and its planted growth, on the same native program."""
from pathlib import Path
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent / "repeatcheck"))
import repeatwindow  # noqa: E402


class WindowTests(unittest.TestCase):
    def test_every_page_and_refresh_in_a_random_order_keeps_nothing(self):
        done = repeatwindow.native()
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertIn("every_page_list_menu_dialog_and_refresh_in_any_order_keeps_nothing ... ok", done.stdout)


class PlantTests(unittest.TestCase):
    def test_kept_memory_is_found_by_the_same_rounds(self):
        done = repeatwindow.native(plant=True)
        self.assertNotEqual(done.returncode, 0, done.stdout)
        self.assertIn("every_page_list_menu_dialog_and_refresh_in_any_order_keeps_nothing", done.stdout)
        self.assertRegex(done.stdout, r"bytes: \d+ \d+ \[")


class DispatchTests(unittest.TestCase):
    def test_each_case_runs_only_its_own_check_and_the_plant_is_opt_in(self):
        for advanced, plant in ((False, False), (False, True), (True, False)):
            with self.subTest(advanced=advanced, plant=plant), mock.patch.dict(os.environ, CAR_WINDOW_PLANT="1"), \
                    mock.patch.object(repeatwindow.subprocess, "run") as run:
                repeatwindow.native(advanced=advanced, plant=plant)
                args = run.call_args.args[0]
                self.assertIn("car-adv-window" if advanced else "car-window", args)
                self.assertIn("--exact" if advanced else "repeat_window", args)
                self.assertEqual("CAR_WINDOW_PLANT" in run.call_args.kwargs["env"], plant)
