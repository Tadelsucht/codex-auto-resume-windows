"""Repeat check verdicts and dispatch. Actual host actions run in car-tray/tests/repeat_tray.rs."""
from __future__ import annotations

import json
from pathlib import Path
import sys
from unittest import mock
import unittest

ROOT = Path(__file__).resolve().parents[1]
for _folder in (ROOT / "tests", ROOT / "tests" / "repeatcheck"):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))

import repeatcheck  # noqa: E402
import repeatwindow  # noqa: E402


class JudgeTests(unittest.TestCase):
    """The verdict itself, on readings made by hand."""

    def reading(self, **given) -> dict:
        flat = {name: [0.0, 0.0] for name in repeatcheck.QUANTUM}
        found = {"action": "look", "times": 6.0, "quiet": True, "growth": dict(flat), "empty": dict(flat), "rising": [],
                 "limits": [], "said": [], "calls": {}}
        found.update(given)
        return found

    def test_growth_is_judged_against_the_empty_loop_and_the_floor(self):
        self.assertEqual(repeatcheck.judge(self.reading()), [])
        one = self.reading()
        one["growth"]["handles"] = [0.0, 1.0]
        self.assertEqual(len(repeatcheck.judge(one)), 1)
        one["empty"]["handles"] = [0.0, 1.0]
        self.assertEqual(repeatcheck.judge(one), [], "the empty loop moved as much")
        one["growth"]["managed"] = [0.0, 4096.0]
        self.assertEqual(repeatcheck.judge(one), [])
        one["growth"]["managed"] = [0.0, 4097.0]
        self.assertEqual(len(repeatcheck.judge(one)), 1)

    def test_a_cut_walk_a_logged_line_and_a_missing_call_are_failures_and_garbage_only_where_nothing_changes(self):
        self.assertEqual(len(repeatcheck.judge(self.reading(limits=["deeper than 60: x"]))), 1)
        self.assertEqual(len(repeatcheck.judge(self.reading(said=["the popup failed"]))), 1)
        self.assertEqual(len(repeatcheck.judge(self.reading(action="card"))), len(repeatcheck.ACTIONS["card"][1]))
        loud = self.reading()
        loud["growth"]["given"] = [0.0, 1e9]
        self.assertEqual(len(repeatcheck.judge(loud)), 1)
        loud["quiet"] = False
        self.assertEqual(repeatcheck.judge(loud), [])

    def test_one_late_step_is_no_growth_and_what_goes_on_is(self):
        """CI run 50660388882: `widgets` at N=3 moved the heaps by 11,104 bytes once. Measured on, 2N and 2N more tell the two apart."""
        def again(first, *then, name="heaps"):
            one = self.reading()
            one["growth"][name] = [0.0, float(first)]
            one["again"] = {"growth": {each: [0.0, 0.0] for each in repeatcheck.QUANTUM}, "counts": {}}
            one["again"]["growth"][name] = [float(each) for each in then]
            return one
        late = again(11104, 0, -320)
        self.assertEqual(repeatcheck.judge(late), [])
        self.assertIn("heaps rose once, by 11104", late["once"][0])
        self.assertEqual(len(repeatcheck.judge(again(11104, 11104, 11104))), 1, "a leak: as much for each repetition")
        self.assertEqual(len(repeatcheck.judge(again(17104, 6000, 6000))), 1, "a leak under a late step")
        self.assertEqual(len(repeatcheck.judge(again(12288, 0, 24576))), 1, "a table that doubles, once in the two stretches")
        self.assertEqual(len(repeatcheck.judge(again(1, 2, 2, name="handles"))), 1)
        self.assertEqual(repeatcheck.judge(again(1, 0, 0, name="handles")), [])
        path = self.reading(rising=[{"path": "a.b", "n": 3.0, "2n": 6.0, "4n": 12.0}])
        path["again"] = {"growth": {each: [0.0, 0.0] for each in repeatcheck.QUANTUM}, "counts": {"a.b": [18.0, 24.0]}}
        self.assertEqual(repeatcheck.judge(path), ["a.b rose: 3, 6, 12 and then 18, 24"])
        path["again"]["counts"]["a.b"] = [12.0, 12.0]
        self.assertEqual(repeatcheck.judge(path), [])
        for action, most in (("asked", 12 * 1024 + 4096), ("look", 4096)):
            told = json.loads(repeatcheck.asked_again(action, 6)["CAR_REPEAT_AGAIN"])
            self.assertEqual(told["numbers"]["heap"], most)

    def waits(self, steps, first=0, name="heap"):
        times, _, calls = repeatwindow.EDITION["waits"]
        self.assertEqual(len(steps), 2 * times)
        native = {key: [0] * len(steps) for key in repeatwindow.NATIVE}
        native[name] = steps
        one = self.reading(action="waits", quiet=False, calls=dict.fromkeys(calls, 4 * times), times=times, native=native)
        one["growth"][name] = [first, sum(steps)]
        return one

    def test_the_six_widget_steps_use_the_lower_middle_and_no_sparse_check(self):
        steps = [5420, 87628, 0, 0, 4172, -28888]
        times, _, calls = repeatwindow.ACTIONS["widgets"]
        one = self.reading(action="widgets", times=times, quiet=False, calls=dict.fromkeys(calls, 4 * times),
                           native=dict.fromkeys(repeatwindow.NATIVE, steps))
        self.assertEqual([], repeatwindow.judge(one))
        self.assertEqual({}, one["native kept"])

    def test_both_clean_waits_recordings_keep_no_unmatched_bytes_after_trimming(self):
        # waits-0-a and waits-0-b, 2026-12-22. Both heap counters gave these differences.
        for steps in ([2880, 96, 256, 0, 0, 0, 0, 3144, 0, 0, 0, 36480, -3144, 0, 0, 3144, 0, 0, 0, -66432, 0, 0, -3144, 0],
                      [6024, -3048, 0, 0, 0, 0, 0, 3432, -3144, -55680, 0, 0, 0, -21376, 0, 0, 0, 0, 0, 3144, -3144, 0, 0, 47104]):
            with self.subTest(first=steps[0]):
                one = self.waits(steps)
                one["native"]["heaps"] = steps
                self.assertEqual([], repeatwindow.judge(one))
                self.assertEqual({"heap": 0, "heaps": 0}, one["native kept"])

    def test_a_steady_leak_is_named_once_by_the_low_median(self):
        self.assertEqual(["heap grew by 683 bytes a repetition (low median of 24 steps; allowance 4096 over 24)"],
                         repeatwindow.judge(self.waits([683] * 24)))

    def test_every_second_or_third_step_can_leak_with_a_zero_low_median(self):
        for period, amount, kept in ((2, 1450, 10150), (3, 7800, 23400)):
            for phase in range(period):
                with self.subTest(period=period, phase=phase):
                    one = self.waits([amount if i % period == phase else 0 for i in range(24)], name="heaps")
                    self.assertEqual([f"heaps kept {kept:,} bytes over 24 steps that no step gave back "
                                      "(the 5 largest left out; allowance 4096)"], repeatwindow.judge(one))
                    self.assertEqual(0, one["native slopes"]["heaps"])

    def test_a_thread_exit_cannot_hide_a_sparse_leak(self):
        steps = [0, 1450] * 12
        steps[0] = -66432
        wrong = repeatwindow.judge(self.waits(steps))
        self.assertTrue(any("heap kept 10,150 bytes" in line for line in wrong), wrong)

    def test_twelve_mixed_steps_drop_three_and_keep_the_fourth(self):
        times, _, calls = repeatwindow.ACTIONS["mixed"]
        one = self.reading(action="mixed", times=times, quiet=False, calls=dict.fromkeys(calls, 4 * times),
                           native={"heap": [0] * 12, "heaps": [0, 0, 4097] * 4})
        self.assertEqual(["heaps kept 4,097 bytes over 12 steps that no step gave back (the 3 largest left out; allowance 4096)"],
                         repeatwindow.judge(one))

    def test_only_equal_returns_cancel_one_step_each_before_the_largest_are_dropped(self):
        # One exact match, one off by a byte. Five large steps and four of the five smaller ones remain.
        steps = [-1024, -1023] + [1024] * 5 + [9000] * 5 + [0] * 12
        one = self.waits(steps)
        self.assertEqual([], repeatwindow.judge(one))
        self.assertEqual(4096, one["native kept"]["heap"])
        steps[0] = -1025
        wrong = repeatwindow.judge(self.waits(steps))
        self.assertTrue(any("heap kept 5,120 bytes" in line for line in wrong), wrong)

    def test_the_clean_window_can_gain_and_lose_threads_and_keep_one_time_blocks(self):
        # Thread blocks come and go, with a large net gain in both stretches.
        steps = [3144, -3144, 0, 0, 0, 0, 0, 0] * 3
        steps[4], steps[11], steps[22] = 74496, -11312, 4172
        one = self.waits(steps, first=20000, name="heaps")
        one["again"] = {"growth": {"heaps": [5048, 28352]}}
        self.assertEqual([], repeatwindow.judge(one))

    def test_one_step_early_or_late_is_no_native_growth(self):
        for at in range(24):
            with self.subTest(at=at):
                steps = [0] * 24
                steps[at] = 150000
                self.assertEqual([], repeatwindow.judge(self.waits(steps, first=50000)))

    def test_a_native_leak_under_a_large_step_is_found(self):
        for at in range(24):
            with self.subTest(at=at):
                steps = [800] * 24
                steps[at] += 150000
                wrong = repeatwindow.judge(self.waits(steps, first=12 * 800))
                self.assertEqual(len(wrong), 1)
                self.assertIn("heap grew by 800", wrong[0])

    def test_a_native_leak_starting_after_2n_is_found(self):
        wrong = repeatwindow.judge(self.waits([0] * 8 + [683] * 16, name="heaps"))
        self.assertEqual(len(wrong), 1)
        self.assertIn("heaps grew by 683", wrong[0])

    def test_683_native_bytes_each_are_found_even_across_a_thread_exit(self):
        for name in repeatwindow.NATIVE:
            steps = [683] * 24
            steps[12] -= 29952
            wrong = repeatwindow.judge(self.waits(steps, first=12 * 683, name=name))
            self.assertEqual(len(wrong), 1)
            self.assertIn(name + " grew by 683", wrong[0])

    def test_only_native_window_counters_use_the_samples_and_keep_the_floor(self):
        one = self.waits([170] * 24)
        self.assertEqual([], repeatwindow.judge(one))
        one = self.waits([171] * 24)
        self.assertEqual(1, len(repeatwindow.judge(one)))
        one["empty"]["heap"] = [0, 4104]
        self.assertEqual([], repeatwindow.judge(one))
        one["growth"]["handles"] = [0, 1]
        self.assertIn("handles grew by 1", repeatwindow.judge(one)[0])
        one["native"]["heaps"].pop()
        with self.assertRaises(repeatcheck.CheckError):
            repeatwindow.judge(one)
        told = repeatcheck.asked_again("waits", 12, sampled=repeatwindow.NATIVE)
        self.assertEqual(set(repeatcheck.JUDGED) - {"heap", "heaps"}, set(json.loads(told["CAR_REPEAT_AGAIN"])["numbers"]))

    def test_the_three_changed_replies_are_compared_at_the_same_point_in_the_cycle(self):
        for kept in (0, 683):
            steps = [size + kept for size in (10000, 20000, -30000)] * 4
            native = dict.fromkeys(repeatwindow.NATIVE, steps)
            one = self.reading(action="changed", times=6, quiet=False, calls={"refresh": 24}, native=native)
            wrong = repeatwindow.judge(one)
            self.assertEqual(dict.fromkeys(repeatwindow.NATIVE, kept), one["native slopes"])
            self.assertEqual({}, one["native kept"])
            self.assertEqual(2 if kept else 0, len(wrong))
            for line in wrong:
                self.assertIn("683 bytes a repetition (low median of 4 steps", line)

    def test_the_shown_things_are_judged_by_the_whole_stretch_and_by_two_more_where_it_rose(self):
        """Its four steps moved by 5 to 49 KB each with nothing kept (2026-12-22): the lower middle one alone was 17 KB."""
        times, _, calls = repeatwindow.ACTIONS["shown"]
        for more, wrong in (((1000, -9000), 0), ((70000, 70000), 2)):
            with self.subTest(more=more):
                one = self.reading(action="shown", times=times, quiet=False, calls=dict.fromkeys(calls, 4 * times))
                for name in repeatwindow.NATIVE:
                    one["growth"][name] = [0, 68896]
                one["again"] = {"growth": {name: list(more) for name in repeatcheck.JUDGED}, "counts": {}}
                self.assertEqual(wrong, len([line for line in repeatwindow.judge(one) if line.startswith("heap")]))
        told = json.loads(repeatcheck.asked_again("shown", times, sampled=repeatwindow.sampled("shown"))["CAR_REPEAT_AGAIN"])
        self.assertEqual(65536, told["numbers"]["heap"])

    def test_only_shown_and_opened_are_judged_over_the_whole_stretch(self):
        for action in {*repeatwindow.ACTIONS, *repeatwindow.EDITION}:
            expected = () if action in ("shown", "opened") else ("heap", "heaps")
            self.assertEqual(repeatwindow.sampled(action), expected, action)


    def test_known_growth_passes_alone_and_only_while_it_grows(self):
        path = "action.stack.notices"
        table = {"refused": {"path": path, "numbers": ("managed",), "fix": "v0.6.28", "why": "a card that could not be placed"}}
        rise = lambda name: {"path": name, "n": 6.0, "2n": 12.0, "4n": 24.0}
        one = self.reading(action="refused", quiet=False, calls={"refused": 24.0}, rising=[rise(path), rise(path + "[].view")])
        one["growth"]["managed"] = [0.0, 1e6]
        self.assertEqual(repeatcheck.judge(one, table), [])
        one["rising"].append(rise(path + "Other"))
        self.assertEqual(len(repeatcheck.judge(one, table)), 1, "another collection")
        one["rising"] = [rise(path)]
        one["growth"]["gdi"] = [0.0, 1.0]
        self.assertEqual(len(repeatcheck.judge(one, table)), 1, "a number the known entries do not move")
        one["growth"]["gdi"] = [0.0, 0.0]
        one["rising"] = []
        self.assertEqual(len(repeatcheck.judge(one, table)), 1, "it stopped: the entry must go")
        for action, known in {**table, **repeatcheck.KNOWN}.items():
            self.assertIn(action, repeatcheck.ACTIONS)
            self.assertRegex(known["fix"], r"^v\d+\.\d+\.\d+$")
            self.assertTrue(known["why"])

    def test_the_pages_of_known_growth_are_not_judged_a_second_time_and_only_those(self):
        """CI run 50747828229: `opened` committed 1,564,672 bytes where its known growth added 1,105,496 to the heaps' blocks."""
        path = "action.stack.notices"
        table = {"refused": {"path": path, "numbers": ("heaps",), "fix": "v0.6.28", "why": "a card that could not be placed"}}
        one = self.reading(action="refused", quiet=False, calls={"refused": 24.0}, rising=[{"path": path, "n": 6.0, "2n": 12.0, "4n": 24.0}])
        one["growth"]["heaps"], one["growth"]["committed"] = [0.0, 1105496.0], [0.0, 1564672.0]
        self.assertEqual(repeatcheck.judge(one, table), [])
        one["growth"]["committed"] = [0.0, 1105496.0 + repeatcheck.QUANTUM["committed"] + 1]
        self.assertEqual(len(repeatcheck.judge(one, table)), 1, "more pages than the known blocks take")
        one["growth"]["heaps"], one["growth"]["committed"] = [0.0, -1e6], [0.0, 1564672.0]
        self.assertEqual(len(repeatcheck.judge(one, table)), 1, "blocks given back allow no page")
        other = self.reading()
        other["growth"]["committed"] = [0.0, 1564672.0]
        self.assertEqual(len(repeatcheck.judge(other)), 1, "nothing known: the quantum alone")
        other["again"] = {"growth": {each: [0.0, 0.0] for each in repeatcheck.QUANTUM}, "counts": {}}
        other["again"]["growth"]["committed"] = [1500000.0, 1600000.0]
        self.assertIn("and then by 1500000 and 1600000", repeatcheck.judge(other)[0])

    def test_what_windows_holds_for_a_while_has_a_most_of_its_own_and_only_in_its_own_numbers(self):
        self.assertEqual(repeatcheck.HELD, {"asked": {"heap": 1024, "heaps": 1024}, "shown": {"heap": 15360, "heaps": 15360}})
        one = self.reading(action="asked", quiet=False, calls={"answered": 24.0})
        most = 2 * one["times"] * 1024 + repeatcheck.QUANTUM["heap"]
        for name in ("heap", "heaps"):
            with self.subTest(name):
                one["growth"][name] = [0.0, float(most)]
                self.assertEqual(repeatcheck.judge(one), [])
                one["growth"][name] = [0.0, float(most + 1)]
                self.assertEqual(len(repeatcheck.judge(one)), 1)
                one["growth"][name] = [0.0, 0.0]
        for name in ("managed", "gdi", "user", "handles", "gdiplus"):
            with self.subTest(name):
                one["growth"][name] = [0.0, float(repeatcheck.QUANTUM[name] + 1)]
                self.assertEqual(len(repeatcheck.judge(one)), 1)
                one["growth"][name] = [0.0, 0.0]
        other = self.reading(action="popup", quiet=False, calls={call: 24.0 for call in repeatcheck.ACTIONS["popup"][1]})
        other["growth"]["heap"] = [0.0, float(repeatcheck.QUANTUM["heap"] + 1)]
        self.assertEqual(len(repeatcheck.judge(other)), 1, "another action's heap has the quantum alone")

    def test_a_part_of_a_turn_is_refused(self):
        for times in (0, 5, 7):
            with self.subTest(times), self.assertRaises(repeatcheck.CheckError):
                repeatcheck.turns(times)


class EditionTests(unittest.TestCase):
    def test_both_editions_hosts_are_the_one_list_of_sources(self):
        release = (ROOT / "scripts/build/rust_release.py").read_text(encoding="utf-8")
        self.assertIn('host = host or built("standard") / HOST_EXE', release)
        self.assertEqual(list((ROOT / "src/advanced/rust/crates").glob("car-tray")), [])

    def test_the_action_and_count_reach_the_native_check(self):
        with mock.patch.object(repeatcheck, "lowered"), mock.patch.object(repeatcheck.subprocess, "run") as run:
            run.return_value.returncode = 1
            self.assertEqual(repeatcheck.main(["--action", "popup", "--action", "frames", "--times", "12"]), 1)
        self.assertEqual(run.call_args.args[0][-4:], ["-p", "car-tray", "--test", "repeat_tray"])
        env = run.call_args.kwargs["env"]
        self.assertEqual(env["CAR_REPEAT_ONLY"], "popup,frames")
        self.assertEqual(env["CAR_REPEAT_TIMES"], "12")
        self.assertEqual(env["CAR_REPEAT_JOBS"], "1")


if __name__ == "__main__":
    unittest.main()
