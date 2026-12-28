"""The native update handshake connects the installer lock, finish page and deferred answer.

The lock, including abandonment, runs in car-platform sync tests. car-window app/update
and app/setup exercise the requests, user dismissal and the later installer.
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import unittest

# Shared exclusively with test_gui_finished_page until its live probe moves.
ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT / "src"), str(ROOT / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import guiscan  # noqa: E402

CSC = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
POWERSHELL = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def run_probe(probe: Path, arguments: list, timeout: int, **env) -> subprocess.CompletedProcess:
    """`probe` in Windows PowerShell, its output in files beside it, never in pipes (tests/test_probe_never_waits.py);
    one that has not ended in `timeout` seconds is ended and answers code None."""
    said, errors = probe.with_suffix(".out"), probe.with_suffix(".err")
    try:
        with open(said, "wb") as out, open(errors, "wb") as err:
            code = subprocess.run([str(POWERSHELL), "-STA", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                   "-File", str(probe), *arguments], stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                  timeout=timeout, creationflags=NO_WINDOW, env=dict(os.environ, **env)).returncode
    except subprocess.TimeoutExpired:
        code = None
    text = lambda path: path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    if code is None:
        return subprocess.CompletedProcess([], None, text(said), "the probe did not end within %d s: %s" % (timeout, text(errors)))
    return subprocess.CompletedProcess([], code, text(said), text(errors))


def build(folder: Path) -> tuple[Path, subprocess.CompletedProcess]:
    exe = folder / "CodexAutoResumeSettings.exe"
    built = subprocess.run([str(CSC), "/nologo", "/target:winexe", "/platform:x64", "/out:" + str(exe),
                            "/reference:System.dll", "/reference:System.Drawing.dll", "/reference:System.Windows.Forms.dll",
                            *[str(path) for path in guiscan.sources()]],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
                           creationflags=NO_WINDOW)
    return exe, built


CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"


class SourceTests(unittest.TestCase):
    def test_only_a_live_installer_can_trigger_the_answer(self):
        sync = (CRATES / "car-platform/src/sync.rs").read_text(encoding="utf-8")
        self.assertIn("Self::running_at(&KeptMutex::new(names::INSTALL_LOCK))", sync)
        self.assertRegex(sync, r"match win::wait\(handle, 0\) \{\s*WAIT_TIMEOUT => true,")
        self.assertRegex(sync, r"WAIT_ABANDONED \| WAIT_OBJECT_0 => \{\s*gate.give\(\);\s*false")
        watch = (CRATES / "car-window/src/app/update.rs").read_text(encoding="utf-8")
        self.assertIn("UpdateNotice::install_running,", watch)
        self.assertRegex(watch, r"if first && own == Installation::Finished && other_install\(\) \{"
                                r"\s*self.after_own = true;\s*return DismissFinish;")
        self.assertRegex(watch, r"Decision::DismissFinish => \{\s*book.dismiss_finish\(\);\s*false")

    def test_no_second_dashboard_is_started_after_a_handover(self):
        versions = (CRATES / "car-window/src/versions.rs").read_text(encoding="utf-8")
        self.assertIn("if ended.dashboard && self.runner.open_dashboard(", versions)
        live = (CRATES / "car-installer/src/live.rs").read_text(encoding="utf-8")
        self.assertIn("dashboard: s.window.open_dashboard()", live)


if __name__ == "__main__":
    unittest.main()
