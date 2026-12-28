r"""v0.6.11: the Dashboard for a screen reader and at Windows' text size, and the Overview's line under Waiting.

* **A name for everything a person can act on.** The layout audit (src/gui/WindowAudit.cs, AuditSpoken) asks every
  button, tab, switch, check box, choice, drop-down, text box, number and list on every page, Settings section
  and dialog for the name a screen reader says, in every language at every scaling - LayoutAuditTests carries
  its findings with every other; here it is shown one control with no name, so a quiet report is the audit
  having asked.
* **Windows' text size.** "Make text bigger" (TextScale) draws the window that many times larger, its words and
  everything that holds them alike, as far as the screen it opens on holds the window at its narrowest and its
  tallest dialog - so nothing is cut at any text size: the audit runs at 150% and 225% here, in every language.
* **Keeping this PC awake shares the usage line.** It is said first on the Overview's one line under Waiting,
  the usage reading after it; a line longer than the card ends in an ellipsis, its whole text its tooltip and a
  fact on Diagnostics - and the card has no line more than it had.

Built and never shown, as every window test here is; nothing is asked of a bridge, a watcher or Windows' own
settings, which are read and never written.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest

import guiscan
from codex_auto_resume import l10n, settings
from test_gui_layout import fullest_snapshot

CSC = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
POWERSHELL = (Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
              / "WindowsPowerShell" / "v1.0" / "powershell.exe")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def compile_window(work: Path) -> Path:
    exe = work / "CodexAutoResumeSettings.exe"
    subprocess.run([str(CSC), "/nologo", "/target:winexe", "/platform:x64", "/out:" + str(exe),
                    "/reference:System.dll", "/reference:System.Drawing.dll", "/reference:System.Windows.Forms.dll",
                    *[str(path) for path in guiscan.sources()]],
                   check=True, capture_output=True, timeout=300, creationflags=NO_WINDOW)
    return exe


def reply(locale: str) -> dict:
    return {"ok": True, "language": locale, "strings": l10n.catalog(locale), "endonyms": dict(l10n.ENDONYMS),
            "preference": locale, "system_language": locale}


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


AUDIT = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
[Windows.Forms.Application]::EnableVisualStyles()
[Windows.Forms.Application]::SetCompatibleTextRenderingDefault($false)
$assembly = [Reflection.Assembly]::LoadFile($env:CAR_EXE)
$static = [Reflection.BindingFlags]'Static,NonPublic,Public'
$form = $assembly.GetType('CodexAutoResume.SettingsForm', $true)
$audit = $form.GetMethod('LayoutAuditAt', $static)
$spoken = $form.GetField('AuditedSpoken', $static)
$utf8 = New-Object Text.UTF8Encoding $false
$work = [string]$env:CAR_WORK
$schema = [IO.File]::ReadAllText((Join-Path $work 'schema.json'), $utf8)
$current = [IO.File]::ReadAllText((Join-Path $work 'settings.json'), $utf8)
$snapshot = [IO.File]::ReadAllText((Join-Path $work 'snapshot.json'), $utf8)
$out = @{ audit = @{}; spoken = @{} }
foreach ($locale in (ConvertFrom-Json $env:CAR_LOCALES)) {
  $catalog = [IO.File]::ReadAllText((Join-Path $work ('strings-' + $locale + '.json')), $utf8)
  $out.audit[$locale] = @{}
  $out.spoken[$locale] = @{}
  foreach ($case in (ConvertFrom-Json $env:CAR_CASES)) {
    $key = ([double]$case[0]).ToString('0.00', [Globalization.CultureInfo]::InvariantCulture) + 'x' +
           ([double]$case[1]).ToString('0.00', [Globalization.CultureInfo]::InvariantCulture)
    $out.audit[$locale][$key] = [string]$audit.Invoke($null, [object[]]@($schema, $current, $catalog, $snapshot, [double]$case[0], [double]$case[1]))
    $out.spoken[$locale][$key] = [int]$spoken.GetValue($null)
  }
}
[IO.File]::WriteAllText((Join-Path $work 'result.json'), ($out | ConvertTo-Json -Depth 5 -Compress), $utf8)
"""

# (display scaling, text size): the largest text size at the smallest and the largest scaling, and one between.
TEXT_CASES = ((1.0, 2.25), (1.25, 1.5), (2.0, 2.25))


# The languages' text-size audits (3 cases a language) are dealt over this module and TEXT_AUDIT_MODULES - 1 modules of their
# own, tests/test_gui_text_size_audit_<n>.py, as test_gui_layout.py deals the layout audit (AUDIT_MODULES): one probe
# auditing all 22 languages was the slowest file of every lane (514 to 695 s on CI), and scripts/test_parts.py deals whole
# files, so no number of parts went below it (CI-SPEED-PLAN step 6). The modules together audit every language once.
TEXT_AUDIT_MODULES = 4


def text_audit_share(module: int) -> tuple:
    """The languages the text-size audit module `module` (1-based; 1 is this one) audits: every TEXT_AUDIT_MODULES-th of
    l10n.LOCALES from its own, in that order. Each language is in exactly one share, and every share audits some."""
    return tuple(str(locale) for index, locale in enumerate(l10n.LOCALES) if index % TEXT_AUDIT_MODULES == module - 1)


class TextSizeAuditShare:
    """Every page, Settings section and dialog of the real window at Windows' text size, in this share's languages
    (AUDITED), with the most the pages ever show - held to everything LayoutAuditTests holds it to at the usual size.

    A mixin: TextSizeAuditTests below is the first share, and tests/test_gui_text_size_audit_<n>.py the others."""

    AUDITED = text_audit_share(1)

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        work = Path(cls.folder.name)
        exe = compile_window(work)
        current = dict(settings.defaults(), continuation_style="custom", custom_message_mode="per_reason")
        (work / "schema.json").write_text(json.dumps(settings.describe(), ensure_ascii=False), encoding="utf-8")
        (work / "settings.json").write_text(json.dumps(current, ensure_ascii=False), encoding="utf-8")
        (work / "snapshot.json").write_text(json.dumps(fullest_snapshot(time.time()), ensure_ascii=False),
                                            encoding="utf-8")
        for locale in cls.AUDITED:
            (work / ("strings-%s.json" % locale)).write_text(json.dumps(reply(locale), ensure_ascii=False),
                                                             encoding="utf-8")
        cls.answer = run_probe(AUDIT, work, 1500, CAR_EXE=str(exe), CAR_LOCALES=json.dumps(list(cls.AUDITED)),
                               CAR_CASES=json.dumps(TEXT_CASES))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_nothing_is_cut_off_at_any_text_size_in_any_language(self):
        self.assertEqual(sorted(self.answer["audit"]), sorted(self.AUDITED))
        for locale in self.AUDITED:
            for scale, text in TEXT_CASES:
                report = self.answer["audit"][locale]["%.2fx%.2f" % (scale, text)]
                with self.subTest(locale=locale, scale=scale, text=text):
                    self.assertEqual(report, "", "\n" + "\n".join(report.splitlines()[:40]))

    def test_every_control_a_person_can_act_on_was_asked_its_name(self):
        for locale in self.AUDITED:
            for scale, text in TEXT_CASES:
                with self.subTest(locale=locale, scale=scale, text=text):
                    self.assertGreater(self.answer["spoken"][locale]["%.2fx%.2f" % (scale, text)], 150)


@unittest.skipUnless(CSC.is_file() and POWERSHELL.is_file(), "needs the in-box compiler and PowerShell")
class TextSizeAuditTests(TextSizeAuditShare, unittest.TestCase):
    """The text-size audit over the first share of the languages (text_audit_share(1)); test_gui_text_size_audit_<n> audit
    the others with the same two tests."""

    def test_the_text_size_audit_modules_together_audit_every_language_once(self):
        """No language is left out of the deal, none is audited twice, and each share module runs the same two tests over
        its share alone (CI-SPEED-PLAN step 6: the audit split over modules must still cover all 22). It needs no window."""
        import importlib
        import importlib.util
        shares = [text_audit_share(module) for module in range(1, TEXT_AUDIT_MODULES + 1)]
        self.assertEqual(sorted(locale for share in shares for locale in share), sorted(l10n.LOCALES))
        self.assertTrue(all(shares), shares)
        mine = sorted(name for name in vars(TextSizeAuditShare) if name.startswith("test_"))
        self.assertEqual(len(mine), 2, mine)
        for module in range(2, TEXT_AUDIT_MODULES + 1):
            with self.subTest(module=module):
                made = importlib.import_module("test_gui_text_size_audit_%d" % module).TextSizeAuditShareTests
                self.assertEqual(made.AUDITED, shares[module - 1])
                self.assertTrue(issubclass(made, TextSizeAuditShare))
                self.assertEqual(sorted(name for name in dir(made) if name.startswith("test_")), mine)
        self.assertFalse(importlib.util.find_spec("test_gui_text_size_audit_%d" % (TEXT_AUDIT_MODULES + 1)),
                         "a text-size audit module past TEXT_AUDIT_MODULES would audit nothing")


if __name__ == "__main__":
    unittest.main()
