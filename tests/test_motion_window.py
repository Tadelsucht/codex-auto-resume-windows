"""Dashboard job isolation, frame preparation and offscreen rendering.

The separate dashboard_job example uses the native window tree with canned answers.
Its driver refuses a missing job or any command line argument.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
import unittest.mock

ROOT = Path(__file__).resolve().parents[1]
CRATES = ROOT / "src/rust/crates"
WINDOW = CRATES / "car-window/src"
UI = CRATES / "car-ui/src"
for _path in (str(ROOT / "src"), str(ROOT / "scripts" / "build"), str(ROOT / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import motion_plan  # noqa: E402
import motion_window  # noqa: E402


class SourceTests(unittest.TestCase):
    def test_the_render_mode_is_compiled_with_the_window(self):
        build = (ROOT / "scripts/build/motion_window.py").read_text(encoding="utf-8")
        self.assertIn('picture_jobs.build("car-window", "dashboard_job")', build)
        main = (WINDOW.parent / "examples/dashboard_job/main.rs").read_text(encoding="utf-8")
        self.assertIn('include!("driver.rs")', main)
        self.assertIn('run(|_, _, _| Box::new(NoPlug))', main)

    def test_a_job_is_taken_only_beside_a_capture_s_event(self):
        driver = (WINDOW.parent / "examples/dashboard_job/driver.rs").read_text(encoding="utf-8")
        entry = driver.split("fn run(", 1)[1].split("window::run(", 1)[0]
        self.assertRegex(entry, r"if std::env::args_os\(\).len\(\) != 1 \{\s*return 2;")
        self.assertRegex(entry, r"var_os\(render_job::JOB\).filter\(\|v\| !v.is_empty\(\)\) else \{\s*return 2;")
        self.assertNotIn("render_job", (WINDOW / "main.rs").read_text(encoding="utf-8"))

    def test_the_bridge_answers_from_the_job_and_starts_no_process(self):
        job = WINDOW.parent / "examples/dashboard_job"
        driver = (job / "driver.rs").read_text(encoding="utf-8")
        pipe = (job / "canned.rs").read_text(encoding="utf-8").split("#[test]", 1)[0]
        answers = (UI / "render_job.rs").read_text(encoding="utf-8")
        self.assertIn("let pipe = Canned::new()?", driver)
        self.assertIn("Client::start(Pipe {", pipe)
        self.assertIn("a.ask(&call.command, argument.as_ref())", pipe)
        self.assertEqual(pipe.count("self.reply.lock().unwrap().take()"), 2)
        self.assertIn('json!({"ok": false, "error": "not answered in the render"})', answers)
        for source in (driver, pipe, answers):
            self.assertNotRegex(source, r"Command::|\.spawn\(|CreateProcess|ShellExecute")

    def test_the_drop_list_is_drawn_fading_in_and_rising_as_show_animates_it(self):
        combo = (UI / "combo.rs").read_text(encoding="utf-8")
        opening, live = combo.split("pub fn opening(", 1)[1].split("pub fn frame(", 1)
        for source in (opening, live.split("\n    }", 1)[0]):
            self.assertIn("(255. * a).round_ties_even() as u8", source)
            self.assertIn("GAP * ", source)
            self.assertIn("1. - a", source)
        self.assertIn("alpha.go(&clock, 1., TRANSITION)", opening)
        self.assertIn("self.alpha.go(clock, 1., TRANSITION)", combo)
        render = (WINDOW / "settings/render.rs").read_text(encoding="utf-8")
        self.assertIn('time("appear_ms").unwrap_or(car_ui::clock::TRANSITION)', render)
        self.assertIn("car_ui::combo::Combo::opening(v.room.scale, ms)", render)
        self.assertIn("self.rows.layer.pin(opening(self.appearing))", render)

    def test_a_rendered_window_never_reopens_itself(self):
        job = WINDOW.parent / "examples/dashboard_job"
        for file in ("main.rs", "driver.rs", "canned.rs"):
            body = (job / file).read_text(encoding="utf-8").split("#[test]", 1)[0]
            self.assertNotRegex(body, r"app::run\s*\(|\breopen\s*\(|Command::|ShellExecute|CreateWindow")

    def test_the_light_s_moment_can_be_set_per_frame(self):
        render = (UI / "render_job/window.rs").read_text(encoding="utf-8")
        self.assertLess(render.index('clock.set_light(frame.moment("light").unwrap_or_default())'),
                        render.index("window.put(stage,"))

class JobTests(unittest.TestCase):
    def plan(self):
        plan = {"format": motion_plan.FORMAT, "name": "t", "locale": "en", "canvas": {"theme": "light"},
                "scenes": [{"id": "A", "steps": [{"move": "page.history", "frames": 2}, {"hover": "page.history"},
                                                 {"set": {"page": "settings", "section": "general"}},
                                                 {"open": "setting.interface_language"}, {"rows": ["en"]}]}]}
        motion_plan.check(plan)
        return plan

    def test_each_frame_is_its_state_and_the_moment_of_its_lights(self):
        plan = self.plan()
        frames = motion_plan.expand(plan)
        job = motion_window.job(plan, frames, Path("out"), forms={"en": {"answers": []}})
        self.assertEqual([frame["index"] for frame in job["frames"]], list(range(len(frames))))
        self.assertEqual([frame["light"] for frame in job["frames"]], [frame.t for frame in frames])
        self.assertEqual(job["frames"][2]["hover"], "page.history")
        self.assertEqual(job["frames"][-1]["droplist"], {"field": "interface_language", "hover": "en"})
        self.assertEqual(job["targets"], ["page.history", "row.en"])
        self.assertEqual((job["theme"], job["design"]), ("light", "soft"))

    def test_replies_keep_the_usage_reading_the_captured_pictures_show(self):
        """The captures write the envelope's heartbeat (test_still_usage), so the motion keeps its usage reading
        as the pinned installation gives it: nothing is taken out of a reply."""
        replies = {item["command"]: item["reply"] for item in motion_window.answers("en")}
        self.assertIsNotNone(replies["status"]["status"]["watcher"].get("usage"))
        self.assertIsNotNone(replies["dashboard"]["status"]["watcher"].get("usage"))

    def test_the_pictures_are_rebuilt_whole_from_each_frame_s_rectangle(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "00000.rgb").write_bytes(bytes(range(12)))
            (folder / "00001.rgb").write_bytes(b"\xff\xfe\xfd")
            result = {"client": [2, 2], "frames": [
                {"index": 0, "box": [0, 0, 2, 2], "file": "00000.rgb", "bounds": {"save": [0, 0, 1, 1]}},
                {"index": 1, "box": [1, 1, 1, 1], "file": "00001.rgb"},
                {"index": 2, "box": [0, 0, 0, 0], "file": ""}]}
            drawn = list(motion_window.pictures(result, folder))
        self.assertEqual([index for index, _picture, _bounds in drawn], [0, 1, 2])
        self.assertEqual(drawn[0][1], bytes(range(12)))
        self.assertEqual(drawn[1][1], bytes(range(9)) + b"\xff\xfe\xfd")
        self.assertEqual(drawn[2][1], drawn[1][1])
        self.assertEqual(drawn[0][2], {"save": [0, 0, 1, 1]})


@unittest.skipUnless(os.name == "nt", "the stand-in compiler is a .cmd file")
class CompileTests(unittest.TestCase):
    """A stand-in for Cargo checks diagnostics in the console's code page and a fresh output folder."""

    # A compiler on a Korean Windows can write cp949, followed by an invalid lead byte.
    # strict decode raises in whichever code page the default encoding is.
    SAID = "error CS0103: 컬파일 오류".encode("cp949") + b"\x81\x20 end"

    def stand_in(self, root: Path, *, writes: bool) -> Path:
        script = root / "fake_cargo.py"
        lines = ["import os, pathlib, sys",
                 "assert sys.argv[1:] == ['build', '--release', '--locked', '-p', 'car-window', '--example', 'dashboard_job']",
                 "out = pathlib.Path(os.environ['CARGO_TARGET_DIR']) / 'release/examples/dashboard_job.exe'",
                 "sys.stderr.buffer.write(%r)" % self.SAID]
        lines += ["out.parent.mkdir(parents=True)", "out.write_bytes(b'MZ')", "sys.exit(0)"] if writes else ["sys.exit(1)"]
        script.write_text("\n".join(lines) + "\n", encoding="utf-8")
        command = root / "fake_cargo.cmd"
        command.write_text('@"%s" "%s" %%*\r\n' % (sys.executable, script), encoding="ascii")
        return command

    def compile_with(self, root: Path, folder: Path, *, writes: bool):
        import picture_jobs
        import rust_release
        env = dict(os.environ, CARGO_TARGET_DIR=str(root / "target"))
        with unittest.mock.patch.object(picture_jobs, "CARGO", str(self.stand_in(root, writes=writes))), \
                unittest.mock.patch.object(rust_release, "release_environment", return_value=env):
            return motion_window.compile_window(folder)

    def test_a_compile_error_in_the_consoles_code_page_is_shown_not_a_decode_error(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            with self.assertRaises(RuntimeError) as raised:
                self.compile_with(root, root / "out", writes=False)
        message = str(raised.exception)
        self.assertIn("the window did not compile", message)
        self.assertIn("error CS0103", message)
        self.assertIn(self.SAID.decode("mbcs", errors="replace"), message)

    def test_the_output_folder_is_made_when_it_is_not_there(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            folder = root / "fresh" / "checkout" / "out"
            exe = self.compile_with(root, folder, writes=True)
            self.assertEqual(exe, folder / "CodexAutoResumeSettings.exe")
            self.assertTrue(exe.is_file())


@unittest.skipUnless(os.name == "nt" and motion_window.compiler_available(), "the window needs Windows and Cargo")
class RenderTests(unittest.TestCase):
    """One small job of the real window, offscreen: three frames of English and nothing shown on the screen."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        work = Path(cls.folder.name)
        exe = motion_window.compile_window(work)
        frames = [{"index": 0, "locale": "en", "page": "overview", "light": 0},
                  {"index": 1, "locale": "en", "page": "overview", "hover": "page.history", "light": 0},
                  {"index": 2, "locale": "en", "page": "settings", "section": "general", "light": 0,
                   "droplist": {"field": "interface_language", "hover": "en"}},
                  {"index": 3, "locale": "en", "page": "settings", "section": "general", "light": 0,
                   "scroll": {"notches": 1}}]
        job = {"out": str(work / "out"), "theme": "light", "design": "soft",
               "forms": {"en": {"answers": motion_window.answers("en")}},
               "targets": ["page.history", "setting.interface_language", "row.en", "save"], "frames": frames}
        cls.result = motion_window.render(exe, job, work)
        cls.pictures = list(motion_window.pictures(cls.result, work / "out"))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def changed(self, one, other) -> tuple:
        width, height = self.result["client"]
        xs, ys = [], []
        for y in range(height):
            a, b = one[y * width * 3:(y + 1) * width * 3], other[y * width * 3:(y + 1) * width * 3]
            if a == b:
                continue
            ys.append(y)
            xs.extend(x for x in range(width) if a[x * 3:x * 3 + 3] != b[x * 3:x * 3 + 3])
        return (min(xs), min(ys), max(xs), max(ys)) if xs else None

    def test_every_frame_was_drawn_still_and_every_read_answered(self):
        self.assertEqual(self.result["notes"], [])
        self.assertEqual(self.result["misses"], [])
        self.assertEqual(len(self.pictures), 4)
        width, height = self.result["client"]
        scale = self.result["dpi_scale"]
        self.assertEqual(width, round(1000 * scale))
        # v0.6.24: the window opens taller by what its header card grew past its 76 px (SettingsForm.OpeningClient: none in
        # English), never past Windows' title bar and top frame it no longer has (31 px at 100 %), as
        # test_pinned_render_size holds it. 1000 by 618 from v0.6.24 (588 in beta.2, 664 until then).
        self.assertGreaterEqual(height, round(618 * scale))
        self.assertLessEqual(height, round(618 * scale) + int(round(31 * scale)))

    def test_a_hover_changes_only_the_control_hovered(self):
        box = self.changed(self.pictures[0][1], self.pictures[1][1])
        self.assertIsNotNone(box, "the hover drew nothing")
        x, y, wide, tall = self.pictures[1][2]["page.history"]
        self.assertTrue(x <= box[0] and y <= box[1] and box[2] < x + wide and box[3] < y + tall,
                        "%r is outside the History tab %r" % (box, (x, y, wide, tall)))

    def test_the_drop_list_opens_under_its_field_with_its_rows_named(self):
        bounds = self.pictures[2][2]
        field, row = bounds["setting.interface_language"], bounds["row.en"]
        self.assertGreater(row[1], field[1] + field[3], "the list opens under the drop-down")
        self.assertNotIn("row.en", self.pictures[3][2], "a closed list has no rows")

    def test_a_turn_of_the_wheel_scrolls_as_far_as_softpage_scrolls(self):
        before = self.pictures[2][2]["setting.interface_language"][1]
        after = self.pictures[3][2]["setting.interface_language"][1]
        step = motion_window.WHEEL_LINES * round(33 * self.result["dpi_scale"])   # SoftBar.Line, as Soft.Px rounds
        self.assertEqual(before - after, step)


if __name__ == "__main__":
    unittest.main()
