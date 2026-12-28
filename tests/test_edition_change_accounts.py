r"""A change to the standard edition says what becomes of the saved Codex sign-ins, and can delete them (v0.6.22).

The advanced edition keeps sealed copies of Codex's sign-in file in the installation's `accounts` folder. The standard
edition shows no card for them, so after a change to it only an uninstall that deletes the settings could have taken
them. The setup window's edition-change step therefore says they stay, sealed for this Windows user and unused, and
offers a box, off, to delete them with the change; install.ps1 takes them (-DeleteSavedAccounts) the way the purge does,
after the change succeeded.

* ScriptTests - install.ps1's own Remove-SavedAccounts, lifted out and run against a scratch home: the folder goes only
  when asked and only on a change to the standard edition, never through a link, a held file is kept and said.
  Nothing here touches a real installation, the registry or a running process.
* WordsTests - the two sentences in all 18 catalogs, the switch in every list that names the installer's switches, the
  documents.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
_BUILD = str(ROOT / "scripts" / "build")
if _BUILD not in sys.path:
    sys.path.insert(0, _BUILD)

import languages  # noqa: E402
from setup_native import source  # noqa: E402

WINDOWS = os.name == "nt"
POWERSHELL = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
INSTALL_PS1 = (ROOT / "src" / "setup" / "python" / "install.ps1").read_text(encoding="utf-8")
LOCALES = ROOT / "src" / "codex_auto_resume" / "locales"
ENGLISH = json.loads((LOCALES / "en.json").read_text(encoding="utf-8"))
LINE = "installer.options.saved_accounts"
BOX = "installer.options.delete_saved_accounts"
CHANGE = "installer.options.edition_confirm"

# install.ps1's functions, as its own text defines them, run with the installation root a scratch folder.
HARNESS = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($env:CAR_INSTALLER, [ref]$null, [ref]$errors)
if ($errors -and $errors.Count) { throw 'install.ps1 does not parse' }
foreach ($node in $ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $true)) {
    Invoke-Expression $node.Extent.Text
}
$script:Failed = $false
$script:Said = New-Object System.Collections.ArrayList
function Warn { param([string]$m) $null = $script:Said.Add('warn: ' + $m) }
function Ok { param([string]$m) $null = $script:Said.Add('ok: ' + $m) }
function Step { param([string]$m) $null = $script:Said.Add('step: ' + $m) }
$InstallHome = $env:CAR_HOME
$OwnedHome = Resolve-Canonical $InstallHome
$asked = ($env:CAR_ASKED -eq '1'); $change = ($env:CAR_CHANGE -eq '1')
$answer = Remove-SavedAccounts -Asked $asked -EditionChange $change -Edition $env:CAR_EDITION
@{ answer = [bool]@($answer)[-1]; said = @($script:Said) } | ConvertTo-Json -Compress
"""


def sealed_accounts(home: Path) -> Path:
    accounts = home / "accounts"
    accounts.mkdir(parents=True)
    (accounts / ".owned-by-codex-auto-resume").write_text("x", encoding="utf-8")
    (accounts / "one.dat").write_bytes(b"sealed one")
    (accounts / "scratch-0123456789ab").mkdir()
    (accounts / "scratch-0123456789ab" / "auth.json").write_bytes(b"{}")
    return accounts


@unittest.skipUnless(WINDOWS and POWERSHELL.is_file(), "the installer is PowerShell on Windows")
class ScriptTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.home = self.root / "home"
        (self.home / "config").mkdir(parents=True)
        (self.home / "config" / "settings.json").write_text('{"enabled": false}', encoding="utf-8")
        (self.home / "logs").mkdir()
        (self.home / "logs" / "watcher.log").write_text("a line", encoding="utf-8")

    def run_it(self, asked, change, edition):
        done = subprocess.run([str(POWERSHELL), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                               "-Command", HARNESS], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              encoding="utf-8", errors="replace", timeout=300,
                              env=dict(os.environ, CAR_INSTALLER=str(ROOT / "src" / "setup" / "python" / "install.ps1"),
                                       CAR_HOME=str(self.home), CAR_ASKED="1" if asked else "0",
                                       CAR_CHANGE="1" if change else "0", CAR_EDITION=edition))
        self.assertEqual(done.returncode, 0, done.stdout[-1500:])
        return json.loads(done.stdout.strip().splitlines()[-1])

    def assert_others_kept(self):
        self.assertEqual((self.home / "config" / "settings.json").read_text(encoding="utf-8"), '{"enabled": false}')
        self.assertEqual((self.home / "logs" / "watcher.log").read_text(encoding="utf-8"), "a line")

    def test_asked_on_a_change_to_the_standard_edition_the_folder_goes_and_nothing_else(self):
        accounts = sealed_accounts(self.home)
        answer = self.run_it(True, True, "standard")
        self.assertIs(answer["answer"], True)
        self.assertFalse(accounts.exists(), "the saved accounts are still there")
        self.assert_others_kept()
        self.assertTrue(any(line.startswith("ok: Deleted the Codex accounts") for line in answer["said"]), answer)

    def test_not_asked_they_stay_whatever_the_change(self):
        accounts = sealed_accounts(self.home)
        for change, edition in ((True, "standard"), (True, "advanced"), (False, "standard"), (False, "advanced")):
            with self.subTest(change=change, edition=edition):
                answer = self.run_it(False, change, edition)
                self.assertEqual(answer["said"], [])
                self.assertTrue((accounts / "one.dat").is_file())
                self.assertTrue((accounts / "scratch-0123456789ab" / "auth.json").is_file())

    def test_asked_where_it_is_no_change_to_the_standard_edition_nothing_is_deleted_and_it_says_so(self):
        """A standard-only installation, an update, a repair and a change to the advanced edition: the switch means
        nothing there."""
        accounts = sealed_accounts(self.home)
        for change, edition in ((False, "standard"), (False, "advanced"), (True, "advanced")):
            with self.subTest(change=change, edition=edition):
                answer = self.run_it(True, change, edition)
                self.assertIs(answer["answer"], True)
                self.assertTrue((accounts / "one.dat").is_file())
                self.assertTrue(any("only goes with a change to the standard edition" in line for line in answer["said"]))
        self.assert_others_kept()

    def test_a_standard_installation_with_no_folder_is_untouched(self):
        before = sorted(path.relative_to(self.home).as_posix() for path in self.home.rglob("*"))
        for asked in (True, False):
            answer = self.run_it(asked, True, "standard")
            self.assertIs(answer["answer"], True)
            self.assertEqual(sorted(path.relative_to(self.home).as_posix() for path in self.home.rglob("*")), before)

    def test_a_junction_at_the_folder_is_never_followed(self):
        import _winapi
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "precious.txt").write_text("not ours", encoding="utf-8")
        _winapi.CreateJunction(str(outside), str(self.home / "accounts"))
        answer = self.run_it(True, True, "standard")
        self.assertIs(answer["answer"], True)
        self.assertEqual((outside / "precious.txt").read_text(encoding="utf-8"), "not ours")
        self.assertTrue((self.home / "accounts").exists(), "a link is left to the person, as the purge leaves it")

    def test_a_held_file_is_kept_and_said(self):
        accounts = sealed_accounts(self.home)
        with open(accounts / "one.dat", "rb"):                    # an open handle without delete sharing
            answer = self.run_it(True, True, "standard")
        self.assertIs(answer["answer"], False)
        self.assertTrue((accounts / "one.dat").is_file())
        self.assertTrue(any(line.startswith("warn: Some of the saved Codex accounts could not be deleted")
                            for line in answer["said"]), answer)

    def test_it_never_deletes_outside_the_verified_installation(self):
        """Remove-OwnedItem is the one door: the folder is joined to the verified root, not read from anywhere."""
        block = INSTALL_PS1[INSTALL_PS1.index("function Remove-SavedAccounts"):]
        block = block[:block.index("\n}\n")]
        self.assertIn("Join-Path $OwnedHome 'accounts'", block)
        self.assertIn("Remove-OwnedItem $dir", block)
        self.assertNotIn("Remove-Item", block)
        self.assertIn("$item.LinkType", block)

    def test_the_switch_is_install_ps1s_and_reaches_a_run_outside_another_app(self):
        self.assertRegex(INSTALL_PS1, r"param\(\s[\s\S]*\[switch\]\$DeleteSavedAccounts\b")
        gate = INSTALL_PS1.index("$outsideCode = Resolve-OutsideRun")
        self.assertIn("'DeleteSavedAccounts'", INSTALL_PS1[INSTALL_PS1.index("$outsideSwitches = @("):gate])

    def test_it_runs_once_after_setup_succeeded_never_in_the_uninstall_or_before_the_change(self):
        call = "Remove-SavedAccounts -Asked ([bool]$DeleteSavedAccounts) -EditionChange $editionChange -Edition $edition"
        self.assertEqual(INSTALL_PS1.count(call), 1)
        at = INSTALL_PS1.index(call)
        self.assertGreater(at, INSTALL_PS1.index("Fail 'Setup did not complete."), "after setup succeeded")
        self.assertGreater(at, INSTALL_PS1.index("Ok ('Replacing the ' + $previousEdition"), "after the change")
        self.assertGreater(at, INSTALL_PS1.index("$code = Invoke-Setup"))
        self.assertLess(at, INSTALL_PS1.index("Step 'Checking the installation'"))
        uninstall = INSTALL_PS1[INSTALL_PS1.index("if ($Uninstall) {"):INSTALL_PS1.index("$upgrade = Test-Path -LiteralPath $AppDir")]
        self.assertNotIn("Remove-SavedAccounts", uninstall)

    def test_silent_with_the_change_and_no_new_switch_keeps_them(self):
        """The call is made with the switch's own value, so a run that was not given it asks for nothing."""
        self.assertIn("-Asked ([bool]$DeleteSavedAccounts)", INSTALL_PS1)
        self.assertEqual(INSTALL_PS1.count("$DeleteSavedAccounts"), 2, "named only in its parameter and at the one call")


class WordsTests(unittest.TestCase):
    def test_both_sentences_are_in_all_22_catalogs_with_the_right_placeholders(self):
        catalogs = sorted(LOCALES.glob("*.json"))
        self.assertEqual(len(catalogs), 22)
        for catalog in catalogs:
            words = json.loads(catalog.read_text(encoding="utf-8"))
            for key in (LINE, BOX):
                with self.subTest(catalog.name, key=key):
                    self.assertTrue(words[key].strip())
                    self.assertEqual(sorted(re.findall(r"\{[a-z_]+\}", words[key])), [])
                    if catalog.stem != "en":
                        self.assertNotEqual(words[key], ENGLISH[key], "translated")
            self.assertIn("Codex", words[LINE])
            self.assertIn("Codex", words[BOX])

    def test_english_says_what_it_must(self):
        self.assertEqual(ENGLISH[LINE], "The Codex accounts you saved for switching stay on this PC, sealed for this Windows "
                                        "user, and the standard edition does not use them.")
        self.assertEqual(ENGLISH[BOX], "Also delete the Codex accounts you saved for switching")

    def test_the_setup_program_presets_the_box_from_its_command_line(self):
        flow = source("flow")
        self.assertIn('f.answers.delete_accounts = has(args, "-DeleteSavedAccounts");', flow)
        self.assertIn('"-DeleteSavedAccounts"', flow.split("let answered = [", 1)[1].split("];", 1)[0])

    @unittest.skipIf(languages.generated_ko_branch(), "the generated ko branch's English pages are the Korean ones")
    def test_the_documents_name_the_change_and_no_advanced_identifier(self):
        for name in ("SECURITY", "PRIVACY"):
            english = (ROOT / "docs" / (name + ".md")).read_text(encoding="utf-8")
            self.assertIn("change to the standard edition", english, name)
            if not languages.both_languages():
                continue  # main and the release carry no Korean documents
            korean = (ROOT / "docs" / (name + ".ko.md")).read_text(encoding="utf-8")
            self.assertIn("표준판", korean[korean.index("accounts"):], name)
