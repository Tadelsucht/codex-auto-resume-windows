r"""Install another version... from the advanced edition to the standard one asks about the saved Codex accounts (v0.6.22).

The setup window's edition change (tests/test_edition_change_accounts.py) says the Codex accounts saved for switching
stay on this PC and offers a box, off, to delete them with the change; install.ps1 takes them with -DeleteSavedAccounts.
The Dashboard's Install another version... is the other way to the same change, and it said only "the advanced features
go, and their code with them" (the v0.6.22 reachability audit, R3): a person who switched there left sealed accounts
behind without a word. It now asks the same question in the same words with the same switch, and the bootstrap's -Pick
passes the switch on to the installer, only for the change it belongs to.

* BootstrapTests - scripts/bootstrap.ps1's Test-DeleteSavedAccounts lifted out and run: which picks pass the switch on.
* SourceTests - the Dashboard's confirmation shows the statement and the box, and the pick passes the switch once.

Nothing here touches a real installation, the registry or a running process; no window is shown.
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

from setup_native import source  # noqa: E402

WINDOWS = os.name == "nt"
POWERSHELL = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BOOTSTRAP = (ROOT / "scripts" / "bootstrap.ps1").read_text(encoding="utf-8")
LINE = "installer.options.saved_accounts"
BOX = "installer.options.delete_saved_accounts"


def function_text(name: str) -> str:
    found = re.search(r"^function %s \{.*?^\}\r?$" % re.escape(name), BOOTSTRAP, re.M | re.S)
    if found is None:
        raise AssertionError("bootstrap.ps1 has no function %s" % name)
    return found.group(0)


def since() -> str:
    found = re.search(r"^\$DeleteAccountsSince = '([^']+)'", BOOTSTRAP, re.M)
    if found is None:
        raise AssertionError("bootstrap.ps1 does not define $DeleteAccountsSince")
    return found.group(1)


@unittest.skipUnless(WINDOWS and POWERSHELL.is_file(), "the bootstrap is Windows PowerShell")
class BootstrapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cases = [  # pick, verdict, edition, target
            ("pick_change_to_standard", True, "change", "standard", "0.6.22"),
            ("the_first_version_that_has_it", True, "change", "standard", since()),
            ("a_later_beta", True, "change", "standard", "0.6.22-beta.2"),
            ("before_the_switch_existed", True, "change", "standard", "0.6.21"),
            ("an_older_alpha", True, "change", "standard", "0.6.22-alpha"),
            ("to_the_advanced_edition", True, "change", "advanced", "0.6.22"),
            ("no_change_of_edition", True, "same", "standard", "0.6.22"),
            ("not_a_pick", False, "change", "standard", "0.6.22"),
        ]
        lines = ["Set-StrictMode -Version 2.0", "$ErrorActionPreference = 'Stop'",
                 "$DeleteAccountsSince = '%s'" % since(),
                 function_text("Get-VersionParts"), function_text("Compare-ProductVersion"),
                 function_text("Test-DeleteSavedAccounts"), "$out = [ordered]@{}"]
        for name, pick, verdict, edition, target in cases:
            lines.append("$out['%s'] = [bool](Test-DeleteSavedAccounts -Pick $%s -Verdict '%s' -Edition '%s' -Target '%s')"
                         % (name, "true" if pick else "false", verdict, edition, target))
        lines.append("$out | ConvertTo-Json -Compress")
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        probe = Path(folder.name) / "probe.ps1"
        probe.write_text("\n".join(lines), encoding="utf-8-sig")
        done = subprocess.run([str(POWERSHELL), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                               "-File", str(probe)], capture_output=True, encoding="locale", errors="replace", timeout=180, creationflags=NO_WINDOW)
        if done.returncode != 0:
            raise AssertionError(done.stdout[-1500:] + done.stderr[-1500:])
        cls.answer = json.loads(done.stdout.strip().splitlines()[-1])

    def test_only_a_pick_that_changes_to_the_standard_edition_in_a_version_that_has_the_switch_passes_it_on(self):
        self.assertEqual({name for name, passed in self.answer.items() if passed},
                         {"pick_change_to_standard", "the_first_version_that_has_it", "a_later_beta"}, self.answer)

    def test_the_switch_is_a_parameter_forwarded_once_and_only_through_that_rule(self):
        params = BOOTSTRAP[BOOTSTRAP.index("[CmdletBinding()]"):]
        self.assertIn("[switch]$DeleteSavedAccounts", params[:params.index("\n)")])
        self.assertEqual(BOOTSTRAP.count("$arguments['DeleteSavedAccounts'] = $true"), 1)
        at = BOOTSTRAP.index("$arguments['DeleteSavedAccounts'] = $true")
        self.assertIn("if (Test-DeleteSavedAccounts -Pick ([bool]$Pick) -Verdict $plan.Verdict -Edition $targetEdition -Target $target)",
                      BOOTSTRAP[at - 300:at])
        # The one -Pick check that lists what it goes with names the switch, or the bootstrap would refuse its own flag.
        self.assertIn("goes with -Edition, -Force, -NoStartup and -DeleteSavedAccounts alone.", BOOTSTRAP)

    def test_the_first_version_is_the_one_whose_installer_has_the_switch_and_the_window_agrees(self):
        self.assertEqual(since(), "0.6.22-beta")
        self.assertIn('pub const DELETE_SINCE: &str = "%s";' % since(), source("flow"))
        installer = (ROOT / "src" / "setup" / "python" / "install.ps1").read_text(encoding="utf-8")
        self.assertIn("[switch]$DeleteSavedAccounts", installer)


class SourceTests(unittest.TestCase):
    def test_the_confirmation_says_what_becomes_of_the_accounts_and_offers_the_box_in_the_setup_windows_words(self):
        confirm = source("versions", "window")
        self.assertIn('w.s("%s")' % BOX, confirm)
        self.assertIn("offer.deletion(self.accounts).then_some(Choice {", confirm)
        offer = source("versions/parse", "window")
        self.assertIn('&& self.has("edition")', offer)
        self.assertIn('&& self.package.edition == "standard"', offer)
        self.assertIn("version(&self.package.version) >= version(car_installer::DELETE_SINCE)", offer)
        self.assertNotIn("pick.confirm.saved_accounts", confirm)

    def test_the_pick_passes_the_switch_the_setup_window_passes_once_and_only_for_the_change(self):
        self.assertIn("r.flags(self.accounts && checked == Some(true))", source("versions", "window"))
        pick = source("versions/parse", "window")
        self.assertEqual(pick.count('"-DeleteSavedAccounts"'), 1)
        self.assertIn('args.push("-DeleteSavedAccounts".into())', pick.split("if self.deletion(delete) {")[1].split("}")[0])
        flow = source("flow")
        self.assertIn('out.push("-DeleteSavedAccounts")',
                      flow.split("if self.offers_deletion() && self.answers.delete_accounts {")[1].split("}")[0])

    def test_the_flow_offers_it_to_a_pick_as_to_the_setup_windows_change(self):
        body = source("flow").split("pub fn offers_deletion(")[1].split("}")[0]
        for part in ("(self.mode == Mode::Install || self.another)", "&& self.facts.edition == Edition::Standard",
                     "&& self.facts.installed == Some(Edition::Advanced)", "&& self.facts.accounts"):
            self.assertIn(part, body)

    def test_the_words_are_the_catalogs_own(self):
        from codex_auto_resume import l10n
        english = l10n.catalog("en")
        self.assertIn(LINE, english)
        self.assertIn(BOX, english)
