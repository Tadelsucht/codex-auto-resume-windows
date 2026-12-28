# ADVANCED-EDITION-CODE: in the advanced edition's tree, never the standard one's.
"""v0.6.24 final (live re-check 3, L5): Schedule a message... opens its editor as quickly as the Timeline opens.

The live re-check found the editor's window first on the screen about 2.5 s after Pending > Schedule... was pressed, with
no sign meanwhile that the press was taken; the Timeline faded in in 0.14 s on the same PC. Here the page's own button is
pressed through its hook (AdvancedPageRun's "editor_shown") with the real bridge's answers and a picker of many
conversations, and the editor is shown as ShowDialog shows a person's - made, held off the screen until painted, faded in
- but 30000 px off every screen and never activated, and timed from the press: built, made, first seen, opaque.

Where the time went, on this PC (Stopwatch marks and a sampler of the window's thread; the PC busy with other work, the
Timeline opening in 0.13 to 0.7 s the same way): BuildEditor laid the whole card out again for every row, line and value
put in it (BuildEditor took 1.2 to 3.3 s; 0.3 to 1.0 s laid out once); as the dialog was shown each of its five drop-downs handed its items to
its window with redrawing on (0.5 to 2.2 s for the five, 0.3 to 0.75 s with it off: SoftCombo.OnHandleCreated); and
each control that holds others laid itself out on being made visible, and the card, its body and its page with it,
eight times each (LayoutOnceShown). Pressed to on the screen, 4 rounds of 4 opens each way, interleaved: before 2.4 to
7.6 s, median 3.5 s (the live re-check's 2.5 s on a quiet PC); after 0.84 to 2.9 s, median 1.3 s. The rest is the
making of its hundred-odd windows, which must come first; the window's wait cursor shows from the press that it was
taken (OpenEditor).

The opening is held to SEEN_MEDIAN_MOST_MS, on the median of its opens (one open can meet a busy moment of the PC):
after, the medians of a round were 1.1 to 1.8 s; before, 2.8 to 4.3 s.

GUI test module: compiles real executables and shows a window off the screen, so it runs on its own (gui_lock.sh, one
module at a time).

    CODEX_AR_EDITION=advanced PYTHONPATH=src;src/advanced/src;tests python -m unittest src/advanced/tests/test_advanced_editor_opens.py
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
import tempfile
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from advancedcase import ROOT  # noqa: E402
from pagecase import Bridge, PageCase, snapshot, ended, probe  # noqa: E402
from codex_auto_resume import l10n  # noqa: E402
import guiscan  # noqa: E402
from codex_auto_resume_advanced import surfaces  # noqa: E402

CSC = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
POWERSHELL = (Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
              / "WindowsPowerShell" / "v1.0" / "powershell.exe")
OVERLAY = ROOT / "src" / "advanced" / "gui" / "window.sources"
WINDOW = "CodexAutoResumeSettings.exe"


def overlay_sources() -> list:
    sources = []
    for line in OVERLAY.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line and not line.startswith("["):
            sources.append(ROOT / line)
    return sources


def compile_window(folder: Path) -> Path:
    """The advanced window, as scripts/build/make_gui.ps1 -Edition advanced compiles it (less its version resource)."""
    exe = folder / WINDOW
    subprocess.run([str(CSC), "/nologo", "/target:winexe", "/platform:x64", "/out:" + str(exe),
                    "/reference:System.dll", "/reference:System.Drawing.dll", "/reference:System.Windows.Forms.dll",
                    *[str(path) for path in guiscan.sources()], *[str(path) for path in overlay_sources()]],
                   creationflags=subprocess.CREATE_NO_WINDOW, check=True, capture_output=True, timeout=300)
    return exe


def strings(locale: str, catalog=None) -> dict:
    """A strings reply, as the window is handed one."""
    return {"ok": True, "language": locale, "strings": catalog or l10n.catalog(locale),
            "endonyms": dict(l10n.ENDONYMS), "preference": locale, "system_language": locale}


PROBE = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
[Windows.Forms.Application]::SetUnhandledExceptionMode('ThrowException')
[Windows.Forms.Application]::EnableVisualStyles()
[Windows.Forms.Application]::SetCompatibleTextRenderingDefault($false)
$assembly = [Reflection.Assembly]::LoadFile($env:CAR_EXE)
$static = [Reflection.BindingFlags]'Static,NonPublic,Public'
$form = $assembly.GetType('CodexAutoResume.SettingsForm', $true)
$run = $form.GetMethod('AdvancedPageRun', $static)
if (-not $run) { throw 'SettingsForm has no AdvancedPageRun' }
$work = [string]$env:CAR_WORK
$utf8 = New-Object Text.UTF8Encoding $false
function Text([string]$name) { [IO.File]::ReadAllText((Join-Path $work $name), $utf8) }
$jobs = ConvertFrom-Json ([IO.File]::ReadAllText($env:CAR_JOBS, $utf8))
$out = @{}
foreach ($job in $jobs) {
    try {
        if ($job.kind -ne 'run') { throw 'Unknown editor job' }
        $out[$job.name] = [string]$run.Invoke($null, [object[]]@((Text $job.strings), (Text $job.scenario)))
    } catch {
        # What the window threw, whole, for the one job it threw in; the others still run.
        $thrown = $_.Exception
        while ($thrown.InnerException) { $thrown = $thrown.InnerException }
        $out[$job.name] = @{ error = $thrown.ToString() }
    }
}
[IO.File]::WriteAllText($env:CAR_RESULT, (ConvertTo-Json $out -Depth 6 -Compress), $utf8)
"""


class EditorCase(PageCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        work = Path(cls.folder.name)
        cls.exe = compile_window(work)
        cls.scenarios, cls.expected, jobs = {}, {}, []
        for name in sorted(dir(cls)):
            if name.startswith("scenario_"):
                bridge = Bridge(work / "homes" / name)
                try:
                    locale, scenario, expected = getattr(cls, name)(bridge)
                finally:
                    bridge.close()
                cls.expected[name] = expected
                (work / (name + ".json")).write_text(json.dumps(scenario, ensure_ascii=False), encoding="utf-8")
                strings_name = "strings-%s.json" % locale
                if not (work / strings_name).is_file():
                    (work / strings_name).write_text(json.dumps(strings(locale), ensure_ascii=False), encoding="utf-8")
                jobs.append({"kind": "run", "name": name, "strings": strings_name, "scenario": name + ".json"})
        script = work / "probe.ps1"
        script.write_text(PROBE, encoding="utf-8")
        command = [str(POWERSHELL), "-STA", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                   "Bypass", "-File", str(script)]
        cls.run_, answers = probe(work, cls.exe, jobs, timeout=600, command=command)
        cls.results = {name: json.loads(found) if isinstance(found, str) else found for name, found in answers.items()}

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def setUp(self):
        if not self.results:
            self.fail(ended(self.run_))

    def of(self, name) -> tuple:
        """What the page did in one scenario, and what the bridge said while it was made."""
        found = self.results.get(name)
        if found is None or "error" in found:
            self.fail("%s did not run: %s" % (name, (found or {}).get("error")))
        return found, self.expected[name]

# Conversations in the picker: the Dashboard's fullest lists and this many more in History, each its own conversation.
MORE_CONVERSATIONS = 60
# How long after the press the editor may first be on the screen (DWM no longer holding it off), in ms, on the median
# of its opens - after 1.1 to 1.8 s on this PC busy with other work, before 2.8 to 4.3 s (the docstring).
SEEN_MEDIAN_MOST_MS = 2200
# Opens: runs of the same press, the first one included (a window's first dialog builds what later ones reuse).
OPENS = 4


@unittest.skipUnless(CSC.is_file() and POWERSHELL.is_file(), "needs the in-box compiler and PowerShell")
class EditorOpensTests(EditorCase):
    @classmethod
    def scenario_opens(cls, bridge):
        cls.watched(bridge, "prompt_queue", state="armed")
        reply = snapshot(on=1)
        base = reply["history"][0]
        for n in range(MORE_CONVERSATIONS):
            row = copy.deepcopy(base)
            row["thread_id"] = "%08x-0000-7000-8000-%012x" % (0x100 + n, n)
            row["interruption_id"] = "%064x" % (0x1000 + n)
            row["name"] = "conversation number %d about the release and its tests" % n
            reply["history"].append(row)
        reply["status"]["advanced"].update(surfaces.status(bridge.plug.runtime))
        script = cls.opening(bridge, "en")
        script["advanced-resets"] = [bridge("advanced-resets", {})]
        script["advanced-prompts"] = [bridge("advanced-prompts", {})]
        steps = [{"do": "snapshot", "reply": reply}, {"do": "page", "name": "pending"}]
        for _ in range(OPENS):
            steps += [{"do": "timeline_shown"}, {"do": "editor_shown"}]
        return "en", {"script": script, "steps": steps}, {"conversations": len(reply["pending"]) + len(reply["history"])}

    def opens(self):
        found, _expected = self.of("scenario_opens")
        shown = [record for record in found["dialogs"] if "seen" in record and record.get("kind") != "timeline"]
        self.assertEqual(len(shown), OPENS, found.get("disabled"))
        return shown

    def timelines(self):
        found, _expected = self.of("scenario_opens")
        shown = [record for record in found["dialogs"] if record.get("kind") == "timeline"]
        self.assertEqual(len(shown), OPENS, found.get("disabled"))
        return shown

    def test_print_the_opening_times(self):
        for n, record in enumerate(self.timelines()):
            print("\n[timeline %d] built %.0f, shown %.0f, seen %.0f, opaque %.0f ms"
                  % (n, record["built"], record["shown"], record["seen"], record["whole"]), end="")
        for n, record in enumerate(self.opens()):
            print("\n[editor %d] built %.0f, shown %.0f, seen %.0f, opaque %.0f ms (fades: %s)"
                  % (n, record["built"], record.get("shown", -1), record["seen"], record["whole"], record["fades"]), end="")
            print(" arrow lead %.0f ms" % record.get("arrowLead", 0), end="")

    def test_it_is_on_the_screen_within_its_budget_of_the_press(self):
        opens = self.opens()
        for n, record in enumerate(opens):
            with self.subTest(open=n):
                self.assertGreater(record["seen"], 0, "the editor came on the screen")
        seen = sorted(record["seen"] for record in opens)
        median = (seen[len(seen) // 2 - 1] + seen[len(seen) // 2]) / 2.0
        self.assertLessEqual(median, SEEN_MEDIAN_MOST_MS, "on the screen a median %.0f ms after the press: %s"
                             % (median, ", ".join("%.0f (built %.0f)" % (r["seen"], r["built"]) for r in opens)))

    def test_the_press_shows_at_once_that_it_was_taken(self):
        for n, record in enumerate(self.opens()):
            with self.subTest(open=n):
                self.assertTrue(record["waiting"], "the window's wait cursor from the press while the editor is made")
                # Live re-check 4 (M3): the arrow came back as the editor was shown, still held off the screen.
                self.assertEqual(record["heldCursors"], [True, True, True],
                                 "the wait cursor over the window held disabled, its caption and the editor's title row "
                                 "until the editor is on the screen")
                self.assertEqual(record["seenCursors"], [False, False, False], "and the pointer given back once it is")
                if record["fades"]:
                    # Live re-check 5: given back as it was uncloaked, still clear - 0.12 to 0.15 s before its first frame.
                    self.assertEqual(record["arrowWhileClear"], 0,
                                     "the wait cursor on while the editor, uncloaked, is still clear (alpha 0)")
                    self.assertIs(record["waitAtFirstFrame"], False, "and given back at its first frame above clear")


if __name__ == "__main__":
    unittest.main()
