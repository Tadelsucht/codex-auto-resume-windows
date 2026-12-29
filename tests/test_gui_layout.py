"""car-window/src/app/tests.rs exercises the native layout matrix. Native assertions and shared fixtures."""
import json
from pathlib import Path
import subprocess
import tempfile
import sys
import unittest

from codex_auto_resume import machine

ROOT = Path(__file__).resolve().parents[1]

SHORTEST_AT_150 = 1008 - 11
WINDOW = ROOT / "src/rust/crates/car-window/src"
UI = ROOT / "src/rust/crates/car-ui/src"


def native(path):
    return " ".join(path.read_text(encoding="utf-8").split())


class NativeLayoutTests(unittest.TestCase):
    def test_the_window_opens_at_a_size_the_overview_fits_and_does_not_grow(self):
        opening = native(WINDOW / "app/opening.rs")
        self.assertIn("let size = (wide(1000.), dpi.pixels(618.).min(work.h))", opening)
        self.assertIn("let min = (wide(800.), dpi.pixels(420.).min(work.h))", opening)
        self.assertLessEqual(round(1000 * 1.5) + 22, 1920)
        self.assertLessEqual(round(618 * 1.5), SHORTEST_AT_150)

    def test_a_page_switch_does_not_ask_again_for_a_snapshot_it_has_just_had(self):
        data = native(WINDOW / "data.rs")
        self.assertIn("self.snapshot.is_none() || now.saturating_sub(self.last_good) >= 2000", data)
        self.assertEqual(data.count("self.last_good = now;"), 1)

    def test_only_the_selected_page_is_mounted_and_uses_the_current_catalog(self):
        header = native(WINDOW / "header.rs")
        self.assertIn("if let Some(spec) = pages.iter().find(|p| p.name == data.page) { book.mount(", header)
        opening = native(WINDOW / "app/opening.rs").split("fn initial_data(", 1)[1].split("#[cfg(test)]", 1)[0]
        self.assertLess(opening.index("client.ask(call"), opening.index("rx.recv_timeout(wait)"))
        self.assertLess(opening.index("data.complete(Read::Strings"), opening.index("let locale = data"))
        self.assertIn('unwrap_or("en")', opening)
        self.assertNotIn("fs::", opening)
        self.assertIn("data.ask(Read::Strings)", native(WINDOW / "data.rs"))

    def test_the_editor_owns_its_height_and_the_label_takes_the_remaining_width(self):
        row = native(WINDOW / "settings/rows.rs").split("pub fn editor_row(", 1)[1].split("#[derive", 1)[0]
        self.assertIn("row(12.).pad(pad(indent, 6., 6.))", row)
        self.assertLess(row.index("Style::default().grow(1)"), row.index("column(0.)"))
        self.assertIn("column(0.).pad(pad(0., 0., 2.)).place(Place::Start)", row)

    def test_watcher_result_is_reported_after_the_background_call(self):
        prompts = native(WINDOW / "prompts.rs")
        self.assertIn('Some("running" | "already-running") => None', prompts)
        self.assertIn('Some("exited") => Some("start.exited")', prompts)
        self.assertIn('_ => Some("start.unconfirmed")', prompts)
        self.assertNotIn("thread::sleep", prompts)
        self.assertIn('worker("bridge once", move ||', native(WINDOW / "bridge/process.rs"))

    def test_the_whole_tree_paints_inside_the_buffer(self):
        scene = native(WINDOW / "app/scene.rs")
        paint = scene.split("canvas.draw(", 1)[1]
        self.assertLess(paint.index("p.fill(area, ground)"), paint.index("tree.paint(&paint, area)"))
        self.assertIn("let areas = tree.take_dirty()", scene)

    def test_footer_height_includes_the_wrapped_note_and_both_buttons(self):
        footer = native(WINDOW / "header.rs").split("let footer =", 1)[1]
        self.assertIn("let nw = (rx - px(9.) - px(8.) - nx).max(0)", footer)
        self.assertIn("note.height(m, dpi.dips(nw))", footer)
        self.assertIn("save .height(m, dpi.dips(sw)) .max(restore.height(m, dpi.dips(rw)))", footer)
        self.assertIn("let fh = nh.max(bh) + 2 * px(10.)", footer)
        self.assertIn("let fy = room.height - px(12.) - fh", footer)
        self.assertIn("let by = fy + (fh - bh) / 2", footer)

    def test_only_the_number_edit_gets_a_scaled_physical_left_inset(self):
        number = native(UI / "controls/number.rs")
        self.assertIn("const INDENT: f32 = 4.0", number)
        room = number.split("pub fn room(", 1)[1].split("fn edit_room(", 1)[0]
        self.assertIn("let inset = exact(INDENT, scale)", room)
        self.assertIn("room.w = (room.w - inset).max(0.)", room)
        self.assertIn("room.moved(rect.x + inset, rect.y)", room)
        self.assertNotIn("self.", room)


# v0.6.27 (P6 S6.2a): the window starts the installation's core, `codex-auto-resume.exe bridge ...`, whose bridge role
# is controlcli.main over the same words (car-bin `roles::bridge`, held to the reference by tests/rustdiff/diffs_cli.py).
# So the words after `bridge` are run through the reference's controlcli here, on a scratch home.
CONTROLCLI = ("import sys;sys.path.insert(0,sys.argv[1]);"
              "from codex_auto_resume.controlcli import main;"
              "sys.exit(main(sys.argv[2:]))")


class PersistentBridgeTests(unittest.TestCase):
    """The long-lived bridge process actually starts.

    Its first version passed the Python code without "-c", so python.exe took the code
    for a script path and exited, and every call fell back to the one-shot bridge. Every
    answer was still right, which is exactly why nothing noticed: the fallback hid a start
    that had never once worked. So this runs the command line the window builds and
    requires a real serve reply.
    """

    def test_the_serve_command_line_answers_a_request(self):
        method = native(WINDOW / "bridge/process.rs").split("fn program(", 1)[1].split("fn streams(", 1)[0]
        self.assertIn('self.core.to_string_lossy().into_owned(), "bridge".into()', method)
        self.assertIn('else { args.push("serve".into())', method)
        words = ["bridge", "serve"]
        request = json.dumps({"id": 1, "command": "strings"}) + "\n"
        with tempfile.TemporaryDirectory() as home:
            # --home keeps this off the real installation; the rest is the words the window hands the core's bridge.
            result = subprocess.run([sys.executable, "-X", "disable-remote-debug", "-c", CONTROLCLI, str(ROOT / "src"),
                                     "--home", home] + words[1:],
                                    input=request, capture_output=True, text=True, encoding="utf-8",
                                    timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
        replies = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
        self.assertEqual(len(replies), 1, result.stderr)
        self.assertEqual(replies[0]["id"], 1)
        self.assertIs(replies[0]["reply"]["ok"], True)


class OneShotBridgeTests(unittest.TestCase):
    """The one-shot bridge never puts its argument on a command line.

    It answers whenever the long-lived process has failed, and it then carries every Custom
    message on the Settings page - for a Preview on each pause in typing, and for Save. A
    command line can be read by any process of the same user and is what process-creation
    auditing keeps, and it stops at 32767 characters. So the argument goes to stdin, and this
    runs the command line the window builds with an argument waiting there.
    """

    def setUp(self):
        self.method = native(WINDOW / "bridge/process.rs")

    def test_the_argument_is_written_to_stdin_and_not_to_the_command_line(self):
        args = self.method.split("fn program(", 1)[1].split("fn streams(", 1)[0]
        self.assertIn('if !call.argument.is_empty() { args.push("-".into())', args)
        self.assertEqual(args.count("call.argument"), 1)
        self.assertIn("with_streams(Stream::Piped, Stream::Piped, Stream::Null)", self.method)
        self.assertIn('worker("bridge once input", move || { let _ = input.write_all(argument.as_bytes());', self.method)

    def test_the_command_line_it_builds_reads_its_argument_from_stdin(self):
        self.assertIn('self.core.to_string_lossy().into_owned(), "bridge".into()', self.method)
        self.assertIn("args.push(call.command.clone())", self.method)
        code = CONTROLCLI
        message = "Keep going — 계속 \U0001f9e9\nwith a second line"
        with tempfile.TemporaryDirectory() as home:
            # --home keeps this off the real installation; the rest is the window's own argv.
            result = subprocess.run([sys.executable, "-c", code, str(ROOT / "src"), "--home", home, "update", "-"],
                                    input=json.dumps({"custom_message": message}, ensure_ascii=False),
                                    capture_output=True, text=True, encoding="utf-8", timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertEqual(result.returncode, 0, result.stderr)
        reply = json.loads(result.stdout)
        self.assertIs(reply["ok"], True)
        self.assertEqual(reply["settings"]["custom_message"], message)


def fullest_snapshot(now: float) -> dict:
    """A dashboard reply with the most the pages ever show, in the shape `controlcli dashboard`
    answers: the watcher running, two recoveries waiting - one for hours - and one running in Codex,
    each with the checks the watcher recorded, and four finished conversations with long names. A
    table measures a label at its column's width, and a long name used to wrap the Overview past the
    bottom of the window."""
    gates = {name: [machine.PASS, "ok"] for name in machine.GATES}
    gates["schedule"] = [machine.WAIT, "waiting_reset"]
    for name in ("thread_available", "no_newer_user_work", "usage"):
        gates[name] = [machine.UNKNOWN, "not_checked"]

    def pending(index, code, category, eligible, name):
        return {"interruption_id": ("%x" % index) * 64, "thread_id": "%08d-0000-7000-8000-000000000000" % index,
                "name": name, "state": code, "code": code, "category": category, "overlays": [],
                "eligible_at": eligible, "reset_at": eligible, "detected_at": now - 1500,
                "recovery_attempts": 2, "thread_enabled": True, "gates": gates, "gates_at": now - 40}

    def finished(index, code, category, name, hours):
        return {"interruption_id": ("%x" % index) * 64, "thread_id": "%08d-0000-7000-8000-000000000000" % index,
                "name": name, "state": code, "code": code, "category": category, "overlays": [],
                "eligible_at": None, "detected_at": now - hours * 3600 - 600, "outcome_at": now - hours * 3600,
                "recovery_attempts": 1, "thread_enabled": True}

    waiting = [pending(1, "waiting_reset", "usage_limit", now + 9 * 3600, "payments-api-retry-and-idempotency-review"),
               pending(2, "scheduled", "network_transient", now + 50 * 60, "migrate-the-docs-site-to-the-new-theme"),
               pending(3, "turn_running", "server_5xx", None, "flaky-integration-tests-in-the-sync-service")]
    history = [finished(4, "recovered", "usage_limit", "payments-api-retry-and-idempotency-review", 2),
               finished(5, "stopped_by_user", "network_transient", "migrate-the-docs-site-to-the-new-theme", 8),
               finished(6, "no_progress", "server_5xx", "flaky-integration-tests-in-the-sync-service", 26),
               finished(7, "submission_unknown", "stream_interrupted", "release-notes-and-changelog-for-the-next-version", 50)]
    return {"ok": True,
            # v0.6.11: the edition beside the version, at its longest word - an advanced installation whose
            # package could not be loaded - in the save bar and in Diagnostics' Version row (VersionLine).
            "status": {"version": "0.6.4", "edition": "advanced_not_loaded",
                       "enabled": True, "watcher_running": True, "upgrade_pending": False,
                       "startup_enabled": True, "pending": len(waiting),
                       "watcher": {"running": True, "ticking": True, "engine_state": "verified", "last_tick_at": now,
                                   # v0.6.11: the last usage reading, under Waiting - Codex's two windows, both
                                   # resetting on another day, so each reset is said with its date.
                                   "usage": fullest_usage(now),
                                   # and, before it on the same line, that the watcher has kept this PC awake since
                                   # a time on another day - said with its date too (WaitingLine).
                                   "awake_since": now - 2 * 86400 - 3600}},
            "week": {"interruptions_detected": 128, "continuations_submitted": 117, "pending": len(waiting),
                     "outcomes": {"recovered": 96}, "success_rate": 0.82},
            "pending": waiting, "history": waiting + history,
            # Answered by the bridge's own `compatibility` command, not by `dashboard`: LayoutAudit hands it to the
            # Diagnostics page's card, so the card is measured at its fullest (fullest_compatibility).
            "compatibility": fullest_compatibility(now)}


def fullest_usage(now: float) -> dict:
    """The last usage reading at its longest as Codex gives it: the 5-hour and the weekly window, read two hours
    ago, each resetting on another day - so each reset is said with its date - as the heartbeat hands it over."""
    return {"read_at": now - 7200, "windows": [
        {"bucket": "codex", "window": "primary", "used_percent": 100, "window_minutes": 300,
         "reset_at": int(now) + 2 * 86400 + 3600},
        {"bucket": "codex", "window": "secondary", "used_percent": 62, "window_minutes": 10080,
         "reset_at": int(now) + 3 * 86400 + 3600}]}


def fullest_compatibility(now: float) -> dict:
    """A Compatibility Registry view, as the bridge's `compatibility` command answers, with the most the Diagnostics
    page's card shows: every part the registry offers, in each of its four states, a long engine version, refreshed
    data that has expired, and a watcher still acting on what it found when it started - every line the card adds."""
    from codex_auto_resume import compat
    capabilities = {}
    for index, (name, (checks, tier)) in enumerate(compat.CAPABILITIES.items()):
        state = ("VERIFIED", "COMPATIBLE", "INCOMPATIBLE", "UNKNOWN")[index % 4] if checks else "UNKNOWN"
        capabilities[name] = {"state": state, "source": "cache" if state in ("VERIFIED", "INCOMPATIBLE") else "local",
                              "tier": tier,
                              "reason": {"VERIFIED": "registry_verified", "COMPATIBLE": "local_checks_passed",
                                         "INCOMPATIBLE": "registry_incompatible",
                                         "UNKNOWN": "local_check_unavailable"}[state] if checks else "not_implemented"}
    return {"status": "ok", "overall": "incompatible", "acting": "structurally_compatible", "checked_at": now - 90,
            "live": False, "engine": {"found": True, "version": "codex-cli 0.155.0-alpha.123456789.987654321"},
            "data": {"bundled": "ok", "bundled_sequence": 1, "cache": "expired", "cache_sequence": 123456,
                     "cache_origin": "main", "fetched_at": now - 200 * 86400, "source": "cache", "expired": True},
            "checks": {name: "PASS" for name in compat.CHECKS}, "capabilities": capabilities}


class NativeTests(unittest.TestCase):
    def test_native_matrix_keeps_its_coverage(self):
        source = (ROOT / "src/rust/crates/car-window/src/app/tests.rs").read_text(encoding="utf-8")
        self.assertIn('for &locale in l10n::LOCALES {', source)
        self.assertIn('for scale in [1., 2.] {', source)
        self.assertIn('for (width, height) in [(1000., 618.), (800., 420.)] {', source)
        self.assertIn('for line in shell.audit(&skin, measure)', source)
