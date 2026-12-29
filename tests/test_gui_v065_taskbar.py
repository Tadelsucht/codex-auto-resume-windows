"""First-frame or desktop observations for the screen run, and native checks."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys
import types
import unittest

from codex_auto_resume import brand, control, l10n, machine
from codex_auto_resume.ui import tray
from codex_auto_resume.ui import popup as tray_popup


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "build"))
import make_brand                                    # noqa: E402

COLOURS = (brand.rgb(brand.ICON_ACCENT), tray.icon_head_colour("idle"), tray.icon_head_colour("attention"),
           tray.icon_head_colour("failed"), (0, 0, 0), (201, 7, 99))
NOW = 1_800_000_000.0


# ------------------------------------------------------------------ one watcher, as the window and the tray read it
def stored(index, state, now=NOW, **changes):
    """A pending record as the store keeps it: what control.describe_record and tray.snapshot_from read."""
    value = {"interruption_id": "%064x" % index, "thread_id": "00000000-0000-7000-8000-%012d" % index,
             "state": state, "category": "usage_limit", "detected_at": now - 900, "reset_at": None,
             "next_retry_at": None, "recovery_attempts": 1, "no_progress_count": 0, "chain_continuations": 0,
             "chain_origin_id": None, "parent_interruption_id": None, "budget_resets": 0, "cancel_requested": 0,
             "recovery_turn_status": None, "user_joined": 0, "after_user_work": 0, "outcome_at": None,
             "first_queued_at": None, "gate_eval": None, "gate_eval_at": None, "last_error": None, "queue_id": None}
    value.update(changes)
    return value


def pending_kinds(now=NOW):
    """One record of every kind store.pending() returns: each stored state that is not final, and the two whose public
    code is more than their state's - a retry that never reached Codex's queue, a claim already in it."""
    kinds = [stored(index + 1, state, now, next_retry_at=now + 600)
             for index, state in enumerate(sorted(machine.WAITING))]
    kinds.append(stored(20, "waiting_retry", now, last_error="queue_process_not_started", next_retry_at=now + 60))
    kinds.append(stored(21, "submitting", now))
    kinds.append(stored(22, "submitting", now, queue_id="queue-entry"))
    kinds += [stored(30 + index, state, now)
              for index, state in enumerate(sorted(machine.IN_FLIGHT | machine.OBSERVING))]
    return kinds


# What the control layer knows of the watcher (Control._watcher), in each case the window can see.
WATCHERS = {
    "watching": {"running": True, "ticking": True, "engine_state": "verified"},
    "a compatible engine": {"running": True, "ticking": True, "engine_state": "structurally_compatible"},
    "no heartbeat yet": {"running": True, "ticking": None, "engine_state": "unknown"},
    "not ticking": {"running": True, "ticking": False, "engine_state": "verified"},
    "an incompatible engine": {"running": True, "ticking": True, "engine_state": "incompatible"},
    "not running": {"running": False, "ticking": None, "engine_state": "unknown"},
    "not known to run": {"running": None, "ticking": None, "engine_state": "unknown"},
}


class WatcherStore:
    """The watcher's store, as tray.snapshot_from reads it."""

    def __init__(self, records, enabled, marks=None):
        self.records, self.enabled = records, enabled
        self.marks = marks or {"failed_at": None, "started_at": None}

    def pending(self):
        return [dict(record) for record in self.records]

    def settings(self):
        return {"enabled": self.enabled}

    def failure_marks(self):
        return dict(self.marks)


def tray_icon(status, rows, records, enabled, popup_open, now=NOW, failure=None):
    """The notification-area icon's state for one watcher, by tray.py's own code, as Tray._observe makes it: the tick's
    snapshot of the store (snapshot_from), whether a failure in it is still unseen (Tray._failure_unseen, through the
    control layer's rule), and whether its popup, open or not, says a person must act (popup_attention over a
    PopupModel that read the same get_status and list_pending the window reads). `failure` is (marks, seen_at)."""
    marks, seen = failure or (None, None)
    snapshot = tray.snapshot_from(WatcherStore(records, enabled, marks), now)
    failed = control.unseen_failure(snapshot["failures"], seen) is not None
    model = tray_popup.PopupModel()
    model.status, model.rows = copy.deepcopy(status), copy.deepcopy(rows)
    popup = types.SimpleNamespace(visible=popup_open, attention=model.attention)
    return tray.icon_state(snapshot, attention=tray.popup_attention(popup), failed=failed)


def watcher_case(name, records, *, watcher, enabled=True, listed=True, upgrade=False, disabled=(), now=NOW,
                 listed_with=None, failure=None):
    """One watcher: what the window reads of it - control.get_status and control.list_pending, as the bridge's dashboard
    reply carries them, each row from control.describe_record - and, where a watcher of this version runs and so has an
    icon, that icon's state with its popup closed and open (tray_icon). A list that could not be read is None, and the
    open popup is then given the status alone, as the window has it. An older watcher that still owns the state
    (upgrade_pending) is read as get_status reads it - no codes - and its records are not listed. `listed_with` is the
    watcher as list_pending found it, a moment after get_status, where the two differ."""
    watcher = dict(watcher, last_tick_at=now - 5)
    listed_with = watcher if listed_with is None else dict(listed_with, last_tick_at=now - 5)
    codes = {}
    if not upgrade:
        for record in records:
            code = machine.public_code(record)
            codes[code] = codes.get(code, 0) + 1
    status = {"version": "0.6.5", "enabled": enabled, "watcher_running": watcher["running"], "watcher": watcher,
              "upgrade_pending": upgrade, "startup_enabled": True, "pending": len(records), "codes": codes}
    if failure is not None:
        # get_status's key, by the same rule the icon asks the control layer (Control.failure_unseen).
        status["failure_unseen"] = control.unseen_failure(*failure) is not None
    rows = None
    if listed and not upgrade:
        rows = []
        for record in records:
            on = record["thread_id"] not in disabled
            row = control.describe_record(record, enabled=enabled, thread_enabled=on, watcher=listed_with)
            row.update({"thread_enabled": on, "name": None, "project": None, "cwd_basename": None})
            rows.append(row)
    icon = None
    if watcher["running"] is True and not upgrade:
        icon = tuple(tray_icon(status, rows, records, enabled, opened, now, failure) for opened in (False, True))
    return {"name": name, "status": status, "rows": rows, "tray": icon}


def button_for(case):
    """The taskbar button's state for one watcher: the tray icon's with its popup open - the window reads the watcher
    now, as the open popup does. Where no icon of this version can be showing, the header light's: grey with no
    watcher running or none known to, and needing a person while an older watcher still owns the state."""
    if case["tray"] is not None:
        return case["tray"][1]
    status = case["status"]
    return "attention" if status["upgrade_pending"] and status["watcher_running"] is True else "idle"


def window_cases():
    """Every kind of watcher the window can read: each of WATCHERS, recovery on and paused, listed and not, with nothing
    pending, some waiting, one due, one of every pending kind beside a waiting one, a switched-off conversation and a
    cancel asked for; and an older watcher that still owns the state, running or not."""
    waiting = stored(90, "waiting_reset", next_retry_at=NOW + 600)
    due = stored(91, "waiting_poll", next_retry_at=NOW - 5)
    sets = [("nothing pending", [], ()), ("one waiting", [waiting], ()), ("one due", [waiting, due], ())]
    sets += [("one %s (%s)" % (machine.public_code(kind), kind["state"]), [waiting, kind], ())
             for kind in pending_kinds()]
    sets += [("a switched-off conversation", [waiting], (waiting["thread_id"],)),
             ("a cancel asked for", [stored(92, "turn_started", cancel_requested=1)], ())]
    cases = []
    for watcher_name, watcher in WATCHERS.items():
        for enabled in (True, False):
            for set_name, records, disabled in sets:
                for listed in (True, False):
                    name = "%s, %s, %s, %s" % (watcher_name, "on" if enabled else "paused", set_name,
                                               "listed" if listed else "unlisted")
                    cases.append(watcher_case(name, records, watcher=watcher, enabled=enabled, listed=listed,
                                              disabled=disabled))
    for watcher_name in ("watching", "not running"):
        for enabled in (True, False):
            name = "an older watcher owns the state, %s, %s" % (watcher_name, "on" if enabled else "paused")
            cases.append(watcher_case(name, [waiting], watcher=WATCHERS[watcher_name], enabled=enabled, upgrade=True))
    # v0.6.8: a certain failure, unseen, seen, and followed by a new recovery - red only while nobody has seen it and
    # nothing has started since, whatever else the watcher is doing, and never where no watcher of this version runs.
    failures = {"a failure nobody has seen": ({"failed_at": NOW - 60, "started_at": NOW - 90}, NOW - 3600),
                "a failure already seen": ({"failed_at": NOW - 60, "started_at": NOW - 90}, NOW - 30),
                "a failure a new recovery followed": ({"failed_at": NOW - 60, "started_at": NOW - 20}, NOW - 3600)}
    for failure_name, failure in failures.items():
        for watcher_name in ("watching", "not running", "an incompatible engine"):
            for enabled in (True, False):
                name = "%s, %s, %s, one waiting" % (watcher_name, "on" if enabled else "paused", failure_name)
                cases.append(watcher_case(name, [waiting], watcher=WATCHERS[watcher_name], enabled=enabled,
                                          failure=failure))
    # The list read a moment after the status, the watcher changed between: its records carry what the status does not
    # yet say (tray_popup.ATTENTION_OVERLAYS), which the open popup reads as a person needing to act.
    for watcher_name in ("an incompatible engine", "not running", "not ticking"):
        for enabled in (True, False):
            name = "watching, then %s, %s, one waiting, listed" % (watcher_name, "on" if enabled else "paused")
            cases.append(watcher_case(name, [waiting], watcher=WATCHERS["watching"], enabled=enabled,
                                      listed_with=WATCHERS[watcher_name]))
    return cases


def tray_frames_digest(size) -> str:
    """The tray icon's own frames at `size`, every head position in each of COLOURS, with no badge."""
    frames = tray.IconFrames(size)
    digest = hashlib.sha256()
    for position in range(tray.ICON_MOTION["positions"]):
        for colour in COLOURS:
            digest.update(frames.compose(position, colour))
    return digest.hexdigest()


def taskbar_vectors(cases):
    """Keep repeated pending rows once. None distinguishes a failed list from an empty one."""
    rows = []
    vectors = []
    for case in cases:
        listed = case["rows"]
        for row in listed or ():
            if row not in rows:
                rows.append(row)
        vectors.append({
            "name": case["name"],
            "status": case["status"],
            "rows": None if listed is None else [rows.index(row) for row in listed],
            "icon": button_for(case),
        })
    return {"now": NOW, "rows": rows, "vectors": vectors}


class TrayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = window_cases()

    def test_the_native_cases_match_every_watcher_and_the_trays_own_answer(self):
        path = ROOT / "tests/data/taskbar_vectors.json"
        expected = taskbar_vectors(self.cases)
        recorded = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(expected["now"], recorded["now"])
        for key in ("rows", "vectors"):
            for index, (case, actual) in enumerate(zip(expected[key], recorded[key], strict=True)):
                with self.subTest(key=key, index=index):
                    self.assertEqual(case, actual)

    def test_the_native_mark_has_every_tray_pixel_at_every_supported_size(self):
        mark = (ROOT / "src/rust/crates/car-ui/src/controls/mark.rs").read_text(encoding="utf-8")
        self.assertEqual(make_brand.MARK_SIZES, (32, 40, 48, 64))
        for size in make_brand.MARK_SIZES:
            with self.subTest(size=size):
                self.assertIn(tray_frames_digest(size), mark)

    def test_the_window_does_not_share_the_watchers_taskbar_identity(self):
        from codex_auto_resume import startup

        self.assertEqual(startup.AUMID, "CodexAutoResume.Watcher")
        opening = (ROOT / "src/rust/crates/car-window/src/app/opening.rs").read_text(encoding="utf-8")
        identity = 'desktop::identify("CodexAutoResume.Settings");'
        self.assertEqual(opening.count(identity), 1)
        self.assertLess(opening.index(identity), opening.index("let request = match start::first("))
        self.assertNotIn(f'desktop::identify("{startup.AUMID}")', opening)

    def test_the_cases_are_every_kind_of_pending_record_and_every_watcher(self):
        kinds = pending_kinds()
        self.assertEqual({kind["state"] for kind in kinds}, machine.STATES - machine.TERMINAL)
        codes = {machine.public_code(kind) for kind in kinds}
        self.assertEqual(codes, set(machine.WAITING_CODES) | {"submission_claimed", "submitted", "withdrawing",
                                                               "turn_running", "turn_finishing"})
        self.assertEqual(len({case["name"] for case in self.cases}), len(self.cases))
        icons = {case["tray"] for case in self.cases if case["tray"] is not None}
        # "failed" since v0.6.8: a certain failure nobody has seen (window_cases' failure cases).
        self.assertEqual({opened for _, opened in icons}, {"watching", "recovering", "idle", "attention", "failed"})

    def test_the_button_is_the_icon_with_its_popup_closed_except_where_the_open_popup_says_attention(self):
        """The icon reads whether a person must act only while its popup is open (tray.popup_attention); the window
        reads the watcher now, as the open popup does. So that is the one way the button can part from the icon with
        its popup closed - and it does, for the watchers the window's header light says need a person too."""
        parted = []
        for case in self.cases:
            if case["tray"] is None:
                continue
            closed, opened = case["tray"]
            with self.subTest(case=case["name"]):
                if opened != closed:
                    self.assertEqual(opened, "attention")
                    parted.append(case["name"])
        self.assertTrue(parted)
        for name in parted:
            self.assertTrue(name.startswith(("not ticking,", "an incompatible engine,", "watching, then ")), name)

    def test_the_last_review_s_watchers(self):
        rows = {case["name"]: button_for(case) for case in self.cases}
        expected = {
            "watching, on, one withdrawing (withdrawn_unconfirmed), listed": "recovering",
            "watching, on, one withdrawing (withdrawn_unconfirmed), unlisted": "recovering",
            "an older watcher owns the state, watching, on": "attention",
            "an older watcher owns the state, not running, on": "idle",
            "not ticking, on, nothing pending, listed": "attention",
            "not ticking, paused, one waiting, unlisted": "attention",
            "an incompatible engine, on, nothing pending, listed": "attention",
            "an incompatible engine, on, one waiting, listed": "attention",
            "not running, on, one submitted (queued), listed": "idle",
            "not known to run, on, one waiting, listed": "idle",
            "watching, paused, one turn_running (turn_started), listed": "idle",
        }
        for name, icon in expected.items():
            with self.subTest(case=name):
                self.assertEqual(rows[name], icon)

class SourceTests(unittest.TestCase):
    def test_the_window_follows_the_taskbar_state_at_each_update(self):
        source = (ROOT / "src/rust/crates/car-window/src/app.rs").read_text(encoding="utf-8")
        self.assertIn('mark.follow(crate::hero::taskbar(&data, desktop::seconds()));', source)
        self.assertIn('let next_mark = mark.update(', source)

    def test_the_frame_and_delay_use_the_tray_rules(self):
        source = (ROOT / "src/rust/crates/car-ui/src/controls/mark.rs").read_text(encoding="utf-8")
        self.assertIn('let (position, level) = icon_frame(state, now, !moves, 1).ok()?;', source)
        self.assertIn('let next = icon_frame_ms(state, now, !moves, 1).ok()?;', source)
        self.assertIn('let head = icon_level_colour(icon_head_colour(state).ok()?, level as f64).ok()?;', source)

    def test_live_observations_are_preserved(self):
        import json
        data = json.loads((ROOT / "tests/data/window_screen_cases.json").read_text(encoding="utf-8"))
        cases = [r["case"] for r in data["cases"] if r["source"] == "tests/test_gui_v065_taskbar.py" and r["observe"].strip()]
        self.assertEqual(cases, [
            'TaskbarMarkTests.test_the_session_is_windows_own_answer_read_where_windows_writes_it',
            'TaskbarMarkTests.test_there_are_frames_for_each_ico_entry_the_big_icon_is_up_to_300_percent_and_for_no_other_size',
            'TaskbarMarkTests.test_the_big_icon_is_windows_own_size_and_there_are_frames_for_it',
            'TaskbarMarkTests.test_watching_breathes_and_sweeps_on_the_big_icon_and_the_small_icon_never_changes',
            'TaskbarMarkTests.test_the_frame_timer_moves_it_by_itself',
            'TaskbarMarkTests.test_recovering_keeps_sweeping',
            'TaskbarMarkTests.test_paused_and_stopped_are_grey_and_still_with_no_timer',
            'TaskbarMarkTests.test_a_failure_sweeps_on_the_big_icon_twice_as_quickly_as_recovering',
            'TaskbarMarkTests.test_attention_breathes_slowly_for_as_long_as_it_lasts',
            'TaskbarMarkTests.test_each_reason_holds_it_still_and_it_moves_again_when_the_reason_goes',
            'TaskbarMarkTests.test_with_motion_reduced_every_state_is_its_colour_at_rest',
            'TaskbarMarkTests.test_hundreds_of_frames_hold_the_gdi_and_user_objects_level',
            'TaskbarMarkTests.test_a_shutdown_called_off_leaves_the_button_following_the_window',
            'TaskbarMarkTests.test_closing_stops_the_timer_and_leaves_the_window_its_own_icons_and_nothing_of_the_mark_s',
            'TaskbarMarkTests.test_what_the_window_reads_tells_the_mark_the_tray_icon_s_state_for_that_watcher',
        ])
