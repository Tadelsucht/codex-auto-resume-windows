"""car-window/src/overview/states.rs exercises the native layout matrix. Native assertions and shared fixtures."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import unittest

CSC = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
POWERSHELL = (Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
              / "WindowsPowerShell" / "v1.0" / "powershell.exe")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def run_probe(script: str, work: Path, timeout: int, **env) -> dict:
    """Runs `script` in Windows PowerShell and returns the result.json it writes into `work`.

    Its output goes to files, never to pipes (v0.6.18): a process the probe started that outlived it - a stand-in
    for the watcher, which nothing may end (ChildTree.Spared) - held the inherited pipe open, and reading the pipe to
    its end waited for that process, past the timeout too (subprocess.run reads the pipes again after it kills the
    probe). Dev CI hung two hours on every lane that way on 2026-10-22. With files, `timeout` is the longest a probe
    can take."""
    probe = work / "probe.ps1"
    probe.write_text(script, encoding="utf-8")
    said, errors = work / "probe.out", work / "probe.err"
    try:
        with open(said, "wb") as out, open(errors, "wb") as err:
            done = subprocess.run([str(POWERSHELL), "-STA", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                   "-File", str(probe)], stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                  timeout=timeout, creationflags=NO_WINDOW,
                                  env=dict(os.environ, CAR_WORK=str(work), **env))
        returncode = done.returncode
    except subprocess.TimeoutExpired:
        returncode = None
    text = lambda path: path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    answer = work / "result.json"
    if returncode is None:
        raise AssertionError("the probe did not finish in %d s: %s" % (timeout, (text(errors) or text(said))[-3000:]))
    if returncode != 0 or not answer.is_file():
        raise AssertionError("the probe did not run: " + (text(errors) or text(said))[-3000:])
    return json.loads(answer.read_text(encoding="utf-8-sig"))


class WindowTests(unittest.TestCase):
    """The native window reads the same percentage as the popup and applies it once."""

    def test_the_window_fits_the_text_size_from_the_shared_windows_reader(self):
        crates = Path(__file__).resolve().parents[1] / "src/rust/crates"
        reader = (crates / "car-platform/src/registry_reads.rs").read_text(encoding="utf-8")
        self.assertIn(r'"Software\\Microsoft\\Accessibility"', reader)
        self.assertIn('"TextScaleFactor"', reader)
        self.assertIn("(100..=225).contains(&percent)", reader)
        prefs = (crates / "car-window/src/app/preferences.rs").read_text(encoding="utf-8")
        self.assertIn("car_platform::registry_reads::text_size(reg)", prefs)
        self.assertIn(".fitting((m.dpi.dips(m.work.w), m.dpi.dips(m.work.h)), (816., 599.))", prefs)
        main = (crates / "car-window/src/app.rs").read_text(encoding="utf-8")
        self.assertEqual(main.count("prefs.text.dashboard()"), 1)

    def test_the_usage_fact_and_overview_share_one_line(self):
        window = Path(__file__).resolve().parents[1] / "src/rust/crates/car-window/src"
        model = (window / "overview/model.rs").read_text(encoding="utf-8")
        self.assertIn('model.lines[3] = w.waiting_line(watcher, yes(status, "watcher_running"))', model)
        health = (window / "diagnostics/health.rs").read_text(encoding="utf-8")
        self.assertIn('*waiting = w.waiting_line(details, yes(status, "watcher_running"))', health)
        cards = (window / "overview/cards.rs").read_text(encoding="utf-8")
        self.assertIn('v.nodes.name("overview.usage", lines[3])', cards)
        self.assertIn("v.tip(id, self.usage.clone()", cards)

ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    def test_native_matrix_keeps_its_coverage(self):
        source = (ROOT / "src/rust/crates/car-window/src/overview/states.rs").read_text(encoding="utf-8")
        self.assertIn('for &locale in l10n::LOCALES {', source)
        self.assertIn('for scale in [1., 1.25, 1.5, 1.75, 2.] {', source)
