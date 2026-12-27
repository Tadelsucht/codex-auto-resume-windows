"""Installer handover with a bundled tool still running. No real process lookup."""
import unittest

from test_standards_boundaries import INSTALL, POWERSHELL, run_ps


def part(start, end):
    at = INSTALL.index(start)
    return INSTALL[at:INSTALL.index(end, at)]


PROBE = r"""
$ErrorActionPreference = 'Stop'
$OwnedHome = $InstallHome = $AppDir = $RunDir = $ChosenRuntimes = $env:CODEX_HOME
$Core = 'StubCore'
$upgrade = $true
$script:asked = 0
function StubCore { $global:LASTEXITCODE = 2; $script:asked++ }
function Test-Path { return $true }
function Test-PathInside { return $true }
function Get-OwnedMcpProcess { return ,@() }
function Get-CimInstance {
    param($Class, $Filter, $Property)
    if (!$Property -or $Property -contains 'CommandLine') { throw 'unrestricted query' }
    $exe = Join-Path $OwnedHome 'runtime\python.exe'
    if ($env:CAR_CASE -eq 'unknown') { $exe = $null }
    [pscustomobject]@{ProcessId=47; ParentProcessId=0; Name='python.exe'; ExecutablePath=$exe}
}
function Start-Sleep { throw 'waited on a tool' }
function Step {}
function Ok {}
function Warn { throw 'false watcher warning' }
function Invoke-InstalledEngine { if ($args[0] -eq 'watcher-running') { return 2 }; return 0 }
""" + part("function Get-OwnedWatcherProcess {", "function Get-DashboardPage {")


@unittest.skipUnless(POWERSHELL.is_file(), "Windows PowerShell required")
class InstallerHolders(unittest.TestCase):
    def check(self, body, wanted, case="tool"):
        result = run_ps(PROBE + body, CAR_CASE=case)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), wanted, result.stderr)

    def test_holder(self):
        holder = part("function Get-InstallationHolder {", "function Test-FileFree {")
        for case in ("tool", "unknown"):
            with self.subTest(case):
                self.check(holder + "\n(Get-InstallationHolder -Seconds 0).Count", "1", case)

    def test_update(self):
        before = part("    $candidates = Get-OwnedWatcherProcess", "    $watcherWasRunning =")
        stop = part("    $previousWatcherStillRunning = $false", "    # The Dashboard, as the watcher")
        self.check(before + stop + "\n$previousWatcherStillRunning", "False")

    def test_legacy_verification_is_spaced_out_during_a_slow_stop(self):
        stop = part("    $previousWatcherStillRunning = $false", "    # The Dashboard, as the watcher")
        clock = r"""
$candidates = Get-OwnedWatcherProcess
$timer = [pscustomobject]@{ElapsedMilliseconds=0}
$runningNow = $true
function Start-Sleep([int]$Milliseconds) { $timer.ElapsedMilliseconds += $Milliseconds }
function Invoke-InstalledEngine {
    if ($args[0] -eq 'watcher-running') {
        $script:asked++
        if ($timer.ElapsedMilliseconds -lt 45000) { return 0 }
        return 2
    }
    return 0
}
"""
        verify = r"""
if ($asked -gt 16 -or $timer.ElapsedMilliseconds -lt 45000 -or $timer.ElapsedMilliseconds -ge 60000) {
    throw "elapsed $($timer.ElapsedMilliseconds), launched $asked checks"
}
$script:WatcherStoppedForUpdate
"""
        self.check(clock + stop.replace("[Diagnostics.Stopwatch]::StartNew()", "$timer") + verify, "True")

    def test_rollback(self):
        wait = part("function Wait-WatcherEnded {", "function Remove-LeftLauncher {")
        self.check(wait + "\nWait-WatcherEnded\n$asked", "True\n1")
