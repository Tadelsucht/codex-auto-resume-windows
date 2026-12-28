"""v0.6.23 acceptance G1: the setup program run over an older installation, with the watcher not running before it.

What the acceptance saw: the advanced setup program, run through explorer over v0.6.23-beta.2 in Korean, offered
업데이트 on its Options page, and then its progress title read "설치 중" and its Finish page "Codex Auto Resume이
설치되었습니다" - a setup program's window is Mode Install over an installation (InstallerFlow.Upgrade), and only the
Dashboard's own update is Mode Update, which the words were chosen by. The watcher, down before the update, was left
stopped by the v0.6.16 rule (setup --watcher-was-stopped), and setup said so mid-log, yet install.ps1's last word ended
"Nothing else to do." and the Finish page said nothing of it.

Held here:

* SetupSaysLeftStoppedTests - setup's EXIT_LEFT_STOPPED, only for a caller that asks for it
  (CODEX_AUTO_RESUME_SETUP_SAYS_LEFT_STOPPED); every other caller (an older install.ps1, the bootstrap's own calls)
  hears 0 as before. Run with the registry, the Start menu, the sign-in start and the watcher patched out
  (test_plugin.BridgeTests' own guards), against a scratch home.
* LastWordTests - install.ps1's setup call and last word, lifted verbatim and run with setup stubbed: the code is read
  as a success, the variable is set for that one call alone, and the last word says the watcher was left stopped and
  how to start it, not "Nothing else to do".
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import test_plugin
from test_installer import VOICE, block
from setup_native import NO_WINDOW, POWERSHELL, source  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
INSTALL = ROOT / "src" / "setup" / "python" / "install.ps1"
LOCALES = ROOT / "src" / "codex_auto_resume" / "locales"


def left_stopped_line() -> str:
    """The prefix the Rust window recognizes in install.ps1 output."""
    marker = 'self.left_stopped |= s.starts_with("'
    lines = source("lines")
    start = lines.index(marker) + len(marker)
    return lines[start:lines.index('")', start)]


class SetupSaysLeftStoppedTests(unittest.TestCase):
    """plugin_setup.py's answer for a watcher it left stopped, by who asks."""

    setUp = test_plugin.BridgeTests.setUp
    _close_log_handlers = staticmethod(test_plugin.BridgeTests._close_log_handlers)
    pretend_installed = test_plugin.BridgeTests.pretend_installed
    started_after_update = test_plugin.BridgeTests.started_after_update

    def run_setup(self, argv, current, asked):
        environment = {self.bridge.ENV_SAYS_LEFT_STOPPED: "1"} if asked else {}
        with patch.dict(os.environ, environment):
            if not asked:
                os.environ.pop(self.bridge.ENV_SAYS_LEFT_STOPPED, None)
            return self.started_after_update(argv, current)

    def test_a_caller_that_asks_hears_that_the_watcher_was_left_stopped(self):
        code, started, _text = self.run_setup(["setup", "--keep-state", "--watcher-was-stopped"], None, asked=True)
        self.assertEqual(code, self.bridge.EXIT_LEFT_STOPPED)
        self.assertFalse(started)
        self.assertNotIn(code, (self.bridge.EXIT_OK, self.bridge.EXIT_ERROR, self.bridge.EXIT_UNCONFIRMED,
                                self.bridge.EXIT_DESKTOP_TAKEN), "one meaning per code")

    def test_a_caller_that_does_not_ask_hears_success_as_before(self):
        """An older install.ps1, and the bootstrap's Start-CurrentWatcher and Restore-AfterFailedPick, which run
        setup --keep-state --watcher-was-stopped and read anything but 0 and 2 as a failure."""
        code, started, _text = self.run_setup(["setup", "--keep-state", "--watcher-was-stopped"], None, asked=False)
        self.assertEqual(code, self.bridge.EXIT_OK)
        self.assertFalse(started)

    def test_a_watcher_that_is_started_is_success_whoever_asks(self):
        ours = self.bridge.watcher_command(self.home)
        for argv, current in ((["setup", "--keep-state", "--watcher-was-stopped"], ours),
                              (["setup", "--keep-state"], None), (["setup"], None)):
            with self.subTest(argv=argv, sign_in=current is not None):
                code, started, _text = self.run_setup(argv, current, asked=True)
                self.assertEqual(code, self.bridge.EXIT_OK)
                self.assertTrue(started)


@unittest.skipUnless(POWERSHELL.is_file(), "Windows PowerShell")
class LastWordTests(unittest.TestCase):
    """install.ps1's setup call and its last word, lifted verbatim, setup stubbed."""

    CALL = ("    $SETUP_UNCONFIRMED = 2", "    # After the change succeeded")
    WORD = ("    Step 'Checking the installation'", "    Write-Host 'To change anything")

    def run_script(self, script):
        with tempfile.TemporaryDirectory() as folder:
            probe = Path(folder) / "probe.ps1"
            probe.write_text(VOICE + script, encoding="utf-8-sig")
            done = subprocess.run([str(POWERSHELL), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                   "-File", str(probe)], capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=120, creationflags=NO_WINDOW)
        return done

    def call(self, setup_code):
        text = INSTALL.read_text(encoding="utf-8")
        stubs = ("function Invoke-Setup { param([string[]]$Arguments)\n"
                 "    $script:heard = [string]$env:CODEX_AUTO_RESUME_SETUP_SAYS_LEFT_STOPPED\n"
                 "    $global:LASTEXITCODE = %d; return %d }\n" % (setup_code, setup_code))
        script = ("$setupArgs = @('setup', '--keep-state', '--watcher-was-stopped')\n$watcherWasRunning = $false\n"
                  + stubs + block(text, *self.CALL)
                  + "Write-Host ('LEFT ' + $watcherLeftStopped + ' UNCONFIRMED ' + $watcherUnconfirmed)\n"
                  + "Write-Host ('HEARD ' + $script:heard + ' AFTER ' + [string]$env:CODEX_AUTO_RESUME_SETUP_SAYS_LEFT_STOPPED + '.')\n")
        return self.run_script(script)

    def test_the_call_asks_for_the_answer_and_reads_it_as_a_success(self):
        done = self.call(4)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertNotIn("Setup did not complete", done.stdout)
        self.assertIn("LEFT True UNCONFIRMED False", done.stdout)
        self.assertIn("HEARD 1 AFTER .", done.stdout, "set for setup's one call, and only for it")

    def test_any_other_failure_is_still_one(self):
        done = self.call(1)
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("Setup did not complete", done.stdout)

    def last_word(self, left_stopped, repair=False):
        text = INSTALL.read_text(encoding="utf-8")
        stubs = ("function Invoke-Setup { param([string[]]$Arguments)\n"
                 "    $global:LASTEXITCODE = 0; return 0 }\n"
                 "function Open-ClosedDashboard { param([switch]$Updated) }\n")
        script = ("$script:Failed = $false\n$upgrade = $true\n$repair = $%s\n$watcherUnconfirmed = $false\n"
                  "$previousWatcherStillRunning = $false\n$watcherLeftStopped = $%s\n"
                  % ("true" if repair else "false", "true" if left_stopped else "false")
                  + stubs + block(text, *self.WORD))
        done = self.run_script(script)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout

    def test_a_watcher_left_stopped_is_the_last_word(self):
        said = self.last_word(True)
        self.assertIn("Updated. Your settings and pending recoveries were kept.", said)
        self.assertIn("The watcher was not running before this update, so it was left stopped; nothing is being watched yet.", said)
        self.assertIn("Open Start Menu > Codex Auto Resume and use Start watcher, or use Start watcher on the Dashboard.", said)
        self.assertNotIn("Nothing else to do.", said)
        # The line the setup window reads for its Finish page.
        self.assertTrue(any(line.strip().startswith(left_stopped_line()) for line in said.splitlines()))

    def test_a_repair_says_repair(self):
        said = self.last_word(True, repair=True)
        self.assertIn("Repaired. Your settings and pending recoveries were kept.", said)
        self.assertIn("The watcher was not running before this repair, so it was left stopped", said)

    def test_a_watcher_that_runs_still_ends_as_before(self):
        said = self.last_word(False)
        self.assertIn("Recommended settings are already on. Nothing else to do.", said)
        self.assertNotIn(left_stopped_line(), said)
