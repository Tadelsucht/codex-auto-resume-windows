"""Checks at the boundary between a published bootstrap and a replacement setup."""
import json
import re
import subprocess

import test_setup_hunt as h


RECORD = ".codex-auto-resume-installing"
CHECK = h.region(h.script, "$edition = Get-Edition -Src (Join-Path $Payload", "$script:SetupClaim = Get-SetupClaim")


class CopyRetry(h.Scratch):
    def prepare(self, engine):
        (self.home / RECORD).write_text("standard stopped on 0.6.28", encoding="ascii")
        app = self.home / "app"
        (app / RECORD).touch()
        (app / ".codex-plugin/plugin.json").unlink()
        if not engine:
            (self.home / "runtime/python.exe").unlink()
        aside = self.home / "app.old-1"
        aside.mkdir()
        (aside / RECORD).touch()
        (aside / "original").touch()
        journal = dict(copied=False, moved=[dict(name="app", target=str(app), movedAside=str(aside))])
        (self.home / ".codex-auto-resume-install-journal.json").write_text(json.dumps(journal), encoding="ascii")

    def hand(self, target):
        start = h.region(h.bootstrap, "$pending = Get-PendingInstall $installHome", "# ---")
        compare = h.region(h.bootstrap, "    $check = ''", "    if ($check -and -not (Confirm-OlderReader")
        hand = h.region(h.bootstrap, "        $mode = 'install'", "        Step ('Handing over")
        self.run_body(h.BOOT, h.Install.prelude + """
$ErrorActionPreference = 'Stop'
$target = $env:TARGET
$unpacked = $OwnedHome
$targetEdition = 'standard'
$Force = $Pick = $NoStartup = $DeleteSavedAccounts = $Update = $Version = $false
$plan = @{ Verdict='same' }
""" + start + compare + hand, TARGET=target)

    def finish(self, changed=False, mode="install"):
        check = """
$ErrorActionPreference = 'Stop'
$Payload = Join-Path $OwnedHome 'payload'
$Journal = Join-Path $OwnedHome '.codex-auto-resume-install-journal.json'
$env:CODEX_AR_HANDOVER_UPDATE = $env:CASE
""" + CHECK + """
$claimedAside = Restore-InterruptedCopy -Path $Journal -Root $OwnedHome
'passed'
"""
        output = self.run_body(h.INSTALL, check, expected=int(changed), CASE=mode)
        self.assertEqual("passed" in output, not changed)
        self.assertEqual((self.home / "app/original").exists(), not changed)

    def test_no_manifest_or_engine_before_numeric_comparison(self):
        self.prepare(False)
        self.hand("0.6.29-beta.4")
        self.finish()

    def test_executable_before_manifest_and_journal_restore(self):
        self.prepare(True)
        self.hand("0.6.29")
        self.finish(mode="update")

    def test_disappearing_record_after_handover_does_not_authorize_repair(self):
        self.prepare(False)
        self.hand("0.6.29")
        (self.home / RECORD).unlink()
        self.finish(changed=True)


class PublishedPick(h.Scratch):
    def test_no_gate_still_checks_the_installation_under_lock(self):
        body = """
$Payload = Join-Path $OwnedHome 'payload'
$env:CODEX_AR_HANDOVER_UPDATE = 'another'
""" + CHECK + "'passed'"
        self.assertIn("passed", self.run_body(h.INSTALL, body))
        # No engine, then no installation at all.
        (self.home / "runtime/python.exe").unlink()
        self.run_body(h.INSTALL, body, expected=1)
        (self.home / "app").rename(self.root / "gone")
        self.run_body(h.INSTALL, body, expected=1)


class StartOwed(h.Scratch):
    success = h.region(h.script, "    # The new setup has run:", "    foreach ($name in @($PickRecord,")
    finish = h.region(h.script, "    Write-Host 'or use Start Menu > Codex Auto Resume.'", "    exit 0\n} finally")
    running = h.Install.prelude + """
$upgrade = $keepStartup = $watcherWasRunning = $SkipStartup = $true
Save-PendingInstall -Version '1' -From standard -Running $true
$watcherUnconfirmed = $false
"""

    def test_restart_during_registration_keeps_a_confirmed_start(self):
        got = self.run_body(h.INSTALL, self.running + """
$previousWatcherStillRunning = $false
""" + self.success + """
# Power goes away before the installation tag does. No watcher on this boot.
$watcherWasRunning = $false
if (-not (Get-PendingInstall $OwnedHome)) { throw 'lost install tag' }
""" + h.Install.decision + h.Install.args + """
$setupArgs -join ' '
""")
        self.assertIn("setup --keep-state --no-startup", got)
        self.assertNotIn("--watcher-was-stopped", got)

    def test_the_old_watcher_cannot_confirm_its_successor(self):
        stop = h.region(h.script, "    $previousWatcherStillRunning = $false", "    # The Dashboard, as the watcher")
        stop = stop.replace("[Diagnostics.Stopwatch]::StartNew()", "[pscustomobject]@{ElapsedMilliseconds=60000}")
        got = self.run_body(h.INSTALL, self.running + """
$candidates = @([pscustomobject]@{Name='CodexAutoResume.exe'})
function Get-OwnedWatcherProcess { return ,$candidates }
function Invoke-InstalledEngine { return 0 }
""" + stop + self.success + self.finish + """
# The previous watcher exits just after setup accepted already-running.
$candidates = @()
if (Get-PendingInstall $OwnedHome) { throw 'setup still pending' }
""" + h.Install.decision + h.Install.args + """
$setupArgs -join ' '
""")
        self.assertIn("setup --keep-state --no-startup", got)
        self.assertNotIn("--watcher-was-stopped", got)


class PendingChoice(h.Scratch):
    def test_old_readers_accept_each_new_choice_and_this_reader_recovers_it(self):
        for choice in ("Fresh", "Keep"):
            with self.subTest(choice=choice):
                got = self.run_body(h.INSTALL, h.Install.prelude + """
Set-StrictMode -Version 2
$SkipStartup = $true
foreach ($pass in 1,2) {
    Save-PendingInstall -From first -Running $false -Version '' -Fresh:($env:CASE -eq 'Fresh') -Keep:($env:CASE -eq 'Keep')
    $pending = Get-PendingInstall $OwnedHome
    Write-Output ([IO.File]::ReadAllText($pendingPath))
    Write-Output "$($pending.Fresh) $($pending.Keep) $($pending.Skip)"
}
""", CASE=choice)
                flags = "True False True" if choice == "Fresh" else "False True True"
                self.assertEqual(got.splitlines(), ["first stopped off ", flags] * 2)

    def test_released_installers_and_bootstraps_read_both_choices(self):
        readers = []
        for beta in ("beta", "beta.2", "beta.3", "beta.4"):
            path = "build/rust_install/install.ps1" if beta in ("beta", "beta.2") else "src/setup/rust/install.ps1"
            for script in ("scripts/bootstrap.ps1", path):
                name = f"v0.6.29-{beta}:{script}"
                result = subprocess.run(["git", "--no-lazy-fetch", "show", name], cwd=h.BOOT.parents[1],
                                        capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
                if result.returncode:
                    self.skipTest(f"{name} is not in this checkout")
                reader = re.search(r"(?ms)^function Get-PendingInstall .*?^}", result.stdout.decode("utf-8"))
                self.assertIsNotNone(reader, name)
                readers.append(reader.group() + f"""
$p = Get-PendingInstall $OwnedHome
if ($p.From -cne 'first' -or $p.Running -or -not $p.Skip -or $p.Version) {{ throw '{name}' }}
'{name}'
""")
        got = self.run_body(h.INSTALL, h.Install.prelude + """
$SkipStartup = $true
foreach ($fresh in $true,$false) {
    Save-PendingInstall -From first -Version '' -Running $false -Fresh:$fresh -Keep:(-not $fresh)
    & {
""" + "\n".join(readers) + """
    }
}
""")
        self.assertEqual(len(got.splitlines()), 16, got)

    def test_the_published_choice_survives_a_held_side_file_and_a_silent_retry(self):
        name = "v0.6.29-beta.4:src/setup/rust/install.ps1"
        result = subprocess.run(["git", "--no-lazy-fetch", "show", name], cwd=h.BOOT.parents[1],
                                capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            self.skipTest(f"{name} is not in this checkout")
        old = result.stdout.decode("utf-8")
        reader = re.search(r"(?ms)^function Get-PendingInstall .*?^}", old).group()
        # Stop just before the first payload file can arrive. A partial database may
        # be there when setup returns. The earlier installer must know or refuse.
        copying = h.region(h.script, "    # Sweep up copies", "    # Hand over from a running watcher")
        (self.home / "app").rename(self.root / "gone")
        for case, expected in (("keep", "setup --keep-state --watcher-was-stopped"),
                               ("on", "setup"), ("off", "setup --no-startup"), ("fresh", "setup")):
            with self.subTest(case=case):
                if case != "fresh":
                    self.db.touch()
                got = self.run_body(h.INSTALL, h.Install.prelude + r"""
$script:SignInAnswered = $env:CASE -in 'on','off'
$SkipStartup = $env:CASE -eq 'off'
$held = [IO.File]::Open(($pendingPath + '.choice'), 'Create', 'ReadWrite', 'None')
function Resolve-MigratingCopies {}
try {
""" + h.Install.decision + copying + r"""
    [IO.File]::WriteAllText((Join-Path $OwnedHome 'config\state.sqlite'), 'partial')
    & {
""" + reader + r"""
        try { $old = Get-PendingInstall $OwnedHome } catch { return }
        if ($env:CASE -ne 'fresh' -or -not $old.Fresh) { throw 'earlier setup can lose the choice' }
    }
    $script:SignInAnswered = $SkipStartup = $false
""" + h.Install.decision + h.Install.args + r"""
    $setupArgs -join ' '
    if ($env:CASE -eq 'fresh' -and -not (Get-PendingInstall $OwnedHome).Fresh) { throw 'lost fresh' }
} finally { $held.Dispose() }
""", CASE=case)
                self.assertEqual(got.strip(), expected)
            for path in (self.home / RECORD, self.db):
                path.unlink(missing_ok=True)

    def test_legacy_suffixes_are_still_read(self):
        got = self.run_body(h.INSTALL, h.Install.prelude + """
Set-InstallTag
foreach ($watch in 'running-new', 'stopped-keep', 'stopped') {
    [IO.File]::WriteAllText($pendingPath, "first $watch on ")
    $p = Get-PendingInstall $OwnedHome
    "$($p.Running) $($p.Fresh) $($p.Keep)"
}
""")
        self.assertEqual(got.splitlines(), ["True True False", "False False True", "False False False"])

    def test_stale_or_unwritable_choice_cannot_override_the_record_or_stop_setup(self):
        got = self.run_body(h.INSTALL, h.Install.prelude + """
$choice = $pendingPath + '.choice'
Save-PendingInstall -From first -Running $false -Version '' -Fresh
[IO.File]::SetLastWriteTimeUtc($pendingPath, [DateTime]::UtcNow.AddDays(-1))
if ((Get-PendingInstall $OwnedHome).Fresh) { throw 'stale fresh choice' }
[IO.File]::Delete($choice)
[void][IO.Directory]::CreateDirectory($choice)
Save-PendingInstall -From first -Running $false -Version '' -Keep
[IO.File]::ReadAllText($pendingPath)
Complete-InstallRecord
if (Test-Path -LiteralPath $pendingPath) { throw 'record not retired' }
""")
        self.assertEqual(got.splitlines(), ["first stopped on "])

    def test_a_silent_retry_does_not_start_a_stopped_watcher_if_the_choice_file_was_denied(self):
        self.db.touch()
        (self.home / (RECORD + ".choice")).mkdir()
        (self.home / "app").rename(self.root / "gone")
        got = self.run_body(h.INSTALL, h.Install.prelude + """
foreach ($pass in 1,2) {
""" + h.Install.decision + h.Install.args + """
    $setupArgs -join ' '
}
""")
        self.assertEqual(got.splitlines(), ["setup --keep-state --watcher-was-stopped"] * 2)

    def test_an_explicit_on_answer_stays_on_after_a_cut_over_retained_data(self):
        self.db.touch()
        (self.home / "app").rename(self.root / "gone")
        got = self.run_body(h.INSTALL, h.Install.prelude + """
foreach ($pass in 1,2) {
    $script:SignInAnswered = $pass -eq 1
""" + h.Install.decision + h.Install.args + """
    $setupArgs -join ' '
}
""")
        self.assertEqual(got.splitlines(), ["setup", "setup"])

    def test_turning_sign_in_off_against_a_saved_on_reaches_the_core(self):
        got = self.run_body(h.INSTALL, h.Install.prelude + """
Save-PendingInstall -From first -Version '' -Running $false -Fresh
[IO.File]::WriteAllText((Join-Path $OwnedHome 'config/state.sqlite'), 'partial')
foreach ($pass in 1,2) {
    $SkipStartup = $script:SignInAnswered = $pass -eq 1
""" + h.Install.decision + h.Install.args + """
    $setupArgs -join ' '
    $saved = Get-PendingInstall $OwnedHome
    if (-not $saved.Skip -or -not $saved.Fresh) { throw 'lost the answer' }
}
""")
        self.assertEqual(got.splitlines(), ["setup --no-startup"] * 2)


class ExistingLocation(h.Scratch):
    def test_removal_counts_a_synced_file_and_skips_links(self):
        check = h.region(h.script, "        $accounts = Join-Path $InstallHome", "        $current = @($rootStamp")
        self.run_body(h.INSTALL, r"""
$folder = [IO.Directory]::CreateDirectory((Join-Path $InstallHome 'accounts')).FullName
[IO.File]::WriteAllText((Join-Path $folder 'sample.DAT'), 'sample')
function Get-Item {
    [pscustomobject]@{ Attributes = 'ReparsePoint'; LinkType = $folderKind }
}
function Get-ChildItem {
    if ($folderKind) { throw 'followed a junction' }
    [pscustomobject]@{ Extension = '.DAT'; Attributes = 'ReparsePoint'; LinkType = $fileKind }
}
foreach ($folderKind in $null, 'Junction') {
    foreach ($fileKind in $null, 'SymbolicLink') {
""" + check + """
        if ($saved -ne (-not ($fileKind -or $folderKind))) { throw "wrong: $fileKind $folderKind" }
    }
}
""")

    def test_appdata_is_only_a_barrier_to_a_new_home(self):
        self.run_body(h.INSTALL, r"""
foreach ($folder in @($env:LOCALAPPDATA, $env:APPDATA, (Join-Path $OwnedHome 'AppData'))) {
    $copy = Join-Path $folder 'copy'
    [void][IO.Directory]::CreateDirectory($copy)
    if (Test-InstallationLocation $copy) { throw 'empty new destination' }
    [IO.File]::WriteAllText((Join-Path $copy $OwnerMarker), 'ours')
    if (-not (Test-InstallationLocation $copy)) { throw 'existing installation' }
}
""", APPDATA=str(self.root / "roaming"))

    def test_a_placeholder_is_its_own_file_but_a_link_is_not(self):
        self.run_body(h.INSTALL, r"""
$marker = Join-Path $OwnedHome $OwnerMarker
[IO.File]::WriteAllText($marker, 'existing')
function Get-Item {
    param($LiteralPath, [switch]$Force, $ErrorAction)
    [pscustomobject]@{ FullName = $LiteralPath; PSIsContainer = $false
        Attributes = [IO.FileAttributes]::ReparsePoint; LinkType = $script:kind }
}
foreach ($kind in 'SymbolicLink','Junction',$null) {
    if ((Test-OrdinaryFile $marker) -ne (-not $kind)) { throw "wrong answer for '$kind'" }
}
""")


class PickEvidence(h.Scratch):
    def test_both_header_fields_are_required_before_conversion(self):
        self.db.touch()
        body = h.Outgoing.reader(self).replace("$Pick = $true", """
$handover = $Pick = $true
$script:reads = 0
function Get-StateForm {
    param($Path, [switch]$Change)
    $script:reads++
    if ($script:reads -eq [int]$env:FAIL_READ) { return $null }
    if ($Change) { return 13 }
    return 6
}
function Convert-StateForOlder { Write-Host 'CONVERT'; return 'converted 1' }
""")
        for version, field in (("0.6.28", 1), ("0.6.28", 2), ("0.6.28", 3), ("0.6.29-beta.4", 1)):
            with self.subTest(version=version, read=field):
                route = body.replace("'0.6.28'", repr(version))
                out = self.run_body(h.BOOT, route, 15, WAS="off", CODE="0", FAIL_READ=str(field))
                self.assertIn("pick: refused state", out)
                self.assertNotIn("CONVERT", out)
                self.assertNotIn("REPLACE", out)
                self.assertFalse((self.home / h.pick.RECORD).exists())


class BootstrapStart(h.Scratch):
    def interrupted(self, timeout):
        with h.closing(h.sqlite3.connect(self.db)) as db:
            db.execute("PRAGMA user_version=5")
        body = h.Outgoing.reader(self).replace("$NoStartup = $false", "$NoStartup = $true")
        stop = h.region(h.bootstrap, "function Stop-WatcherBeforeConversion", "# Released beta.4")
        stop = stop.replace("$WaitSeconds = 60", "$WaitSeconds = 0")
        body = body.replace("function Stop-WatcherBeforeConversion { Write-Host 'STOP'; return $true }", stop + r"""
function Invoke-InstalledSetup {
    $path = Join-Path $OwnedHome '.codex-auto-resume-installing'
    if (Test-Path -LiteralPath $path) { Write-Host ('before stop: ' + [IO.File]::ReadAllText($path)) }
    if ($env:TIMEOUT -eq 'no') { $env:WAS = 'off' }
    return @{Printed=@('stop requested; watcher still finishing')}
}
""").replace("Write-Host 'START'", "return 'running'")
        if not timeout:
            # End this process after Stop without ever entering bootstrap's restart code.
            body = body[:body.index("    if ((Test-Path variable:ReaderLock)")] + "}\n"
        out = self.run_body(h.BOOT, body, 15 if timeout else 0, TIMEOUT="yes" if timeout else "no",
                            CODE="0", WAS="on")
        self.assertIn("before stop: standard running off 0.6.29", out)
        self.assertEqual("REPLACE" in out, not timeout)
        got = self.run_body(h.INSTALL, h.Install.prelude + """
if (Get-PendingInstall $OwnedHome) { throw 'falsely marked as replacing' }
if (Test-OwedStart '0.6.29') { Write-Host 'still owed' }
""")
        self.assertIn("still owed", got)

    def test_reboot_after_stop_and_retry_with_sign_in_off(self):
        self.interrupted(False)
        body = h.Outgoing.reader(self).replace("Write-Host 'START'", "Write-Host 'START'; $env:WAS = 'on'; return 'started'")
        got = self.run_body(h.BOOT, body, CODE="0", WAS="off")
        self.assertIn("START", got)
        self.assertNotIn("STOP", got)
        self.assertFalse((self.home / ".codex-auto-resume-installing").exists())

    def test_timeout_cannot_confirm_the_outgoing_watcher(self):
        self.interrupted(True)


class ArchivePurge(h.Scratch):
    def test_close_names_survive_with_the_markers(self):
        requests = self.config / "usage-checks"
        requests.mkdir()
        personal = [self.config / name for name in (
            ".owned-by-codex-auto-resume", "state.v6-backup-20261131T235959Z.sqlite",
            "settings.unreadable-20251131T235959Z.json", "usage-answers.sqlite.bak",
            "dashboard-place.txt.bak", "dashboard-place.mine.tmp",
            "default-home.mine.tmp", ".state-mine.tmp", "once-words-mine.spent",
            "once-words-cafe.spent", "once-words-" + "a" * 63 + ".spent", "homes-lost.0.tmp",
            "homes-lost.4294967296.tmp", "default-home.001.tmp", ".state-1.tmp", ".state-4294967296-1.tmp",
            "compatibility.json.unavailable", "settings.mine.json.tmp", "selfcheck.01.json.tmp",
            "edition-left.4294967296.tmp", "compatibility.999999999999999999999999999999.json.tmp")]
        personal.extend(requests / name for name in ("notes", "notes.lock", "notes.tmp", ".tmp", "cafe", "cafe.lock", "1.tmp", "1-18446744073709551616.tmp", "a" * 65))
        for path in personal:
            path.write_bytes(b"mine")
        for path in (requests / "early.lock", self.config / "usage-answers.sqlite", self.config / "homes-lost.42.tmp",
                     self.config / "dashboard-place.txt", self.config / "dashboard-place.tmp",
                     requests / "123-456-0.tmp", requests / ("b" * 64), self.config / ("once-words-" + "b" * 64 + ".spent")):
            path.touch()
        self.run_body(h.INSTALL, """
if (-not (Remove-PurgeRemainder (Get-Item (Join-Path $OwnedHome 'config')))) { throw 'retry' }
""")
        self.assertCountEqual([path for path in self.config.rglob("*") if path.is_file()], personal)
        for path in personal:
            self.assertEqual(path.read_bytes(), b"mine")
