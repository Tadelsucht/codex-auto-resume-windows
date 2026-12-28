"""First-frame or desktop observations for the screen run, and native checks."""
from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from test_gui_v0611_access import CSC, POWERSHELL, compile_window, run_probe

ROOT = Path(__file__).resolve().parents[1]

PROBE = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.Application]::SetUnhandledExceptionMode('ThrowException')
[Windows.Forms.Application]::EnableVisualStyles()
[Windows.Forms.Application]::SetCompatibleTextRenderingDefault($false)
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public static class CarFixesUser {
    [DllImport("user32.dll", EntryPoint = "SendMessageW")] public static extern IntPtr Send(IntPtr h, int message, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] public static extern IntPtr GetCursor();
}
'@
$assembly = [Reflection.Assembly]::LoadFile($env:CAR_EXE)
$static = [Reflection.BindingFlags]'Static,NonPublic,Public'
function T([string]$name) { return $assembly.GetType('CodexAutoResume.' + $name, $true) }
function Bare([object[]]$items) { $bare = New-Object 'object[]' $items.Length; for ($i = 0; $i -lt $items.Length; $i++) { $one = $items[$i]; if ($one -is [Management.Automation.PSObject]) { $one = $one.PSObject.BaseObject }; $bare[$i] = $one }; return ,$bare }
function S([string]$type, [string]$name, [object[]]$arguments) {
    $m = @((T $type).GetMethods($static) | Where-Object { $_.Name -eq $name -and $_.GetParameters().Count -eq $arguments.Count })[0]
    return $m.Invoke($null, (Bare $arguments))
}
$utf8 = New-Object Text.UTF8Encoding $false
$out = @{}
$null = S 'Palette' 'Adopt' @('light')
(T 'SettingsForm').GetField('dpiScale', $static).SetValue($null, [double]1.0)

function Dialog([string]$title, [string]$border) {
    $dialog = [Activator]::CreateInstance((T 'SoftDialog'), $true)
    $dialog.Text = $title
    $dialog.BackColor = (T 'Palette').GetField('Canvas', $static).GetValue($null)
    $null = S 'Soft' 'DialogBar' @($dialog)
    $dialog.FormBorderStyle = $border
    $dialog.MinimizeBox = $false
    $dialog.MaximizeBox = $false
    $dialog.ShowInTaskbar = $false
    $dialog.StartPosition = 'Manual'
    $dialog.Location = New-Object Drawing.Point -30000, -30000
    $dialog.ClientSize = New-Object Drawing.Size 600, 400
    return $dialog
}

# G1: the cursor the dialog sets, waiting, for the pointer over each part of it as Windows asks (WM_SETCURSOR, a move).
$cursors = @{}
foreach ($name in 'WaitCursor', 'Default', 'SizeNWSE', 'SizeWE', 'SizeNS', 'SizeNESW') {
    $cursors[[string][Windows.Forms.Cursors]::$name.Handle] = $name
}
$dialog = Dialog 'A dialog that waits' 'Sizable'
$null = $dialog.Handle
$dialog.UseWaitCursor = $true
$out.cursor = @{}
foreach ($hit in @(1, 2, 10, 12, 14, 17, -2)) {
    [Windows.Forms.Cursor]::Current = [Windows.Forms.Cursors]::IBeam
    $null = [CarFixesUser]::Send($dialog.Handle, 0x0020, $dialog.Handle, [IntPtr]((0x0200 -shl 16) -bor ($hit -band 0xFFFF)))
    $now = [string][CarFixesUser]::GetCursor()
    $out.cursor[[string]$hit] = $(if ($cursors.ContainsKey($now)) { $cursors[$now] } else { 'other' })
}
$dialog.Dispose()

# G4: a wait ended gives the cursor back at once; the pointer over none of ours (every window here is off the screen),
# the arrow.
$back = (T 'ChromeHost').GetMethod('PointerBack', $static)
$out.pointer_back = $null -ne $back
if ($back) {
    [Windows.Forms.Cursor]::Current = [Windows.Forms.Cursors]::WaitCursor
    $null = $back.Invoke($null, @())
    $now = [string][CarFixesUser]::GetCursor()
    $out.pointer_after = $(if ($cursors.ContainsKey($now)) { $cursors[$now] } else { 'other' })
}

[IO.File]::WriteAllText((Join-Path $env:CAR_WORK 'result.json'), ($out | ConvertTo-Json -Depth 6 -Compress), $utf8)
"""

@unittest.skipUnless(CSC.is_file() and POWERSHELL.is_file(), "needs the in-box compiler and PowerShell")
class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        work = Path(cls.folder.name)
        exe = compile_window(work)
        cls.answer = run_probe(PROBE, work, 300, CAR_EXE=str(exe))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_a_waiting_window_keeps_windows_size_arrows_and_waits_elsewhere(self):
        seen = self.answer["cursor"]
        self.assertEqual({hit: seen[hit] for hit in ("10", "12", "14", "17")},
                         {"10": "SizeWE", "12": "SizeNS", "14": "SizeNESW", "17": "SizeNWSE"})
        self.assertEqual({hit: seen[hit] for hit in ("1", "2", "-2")},
                         {"1": "WaitCursor", "2": "WaitCursor", "-2": "WaitCursor"})

    def test_a_wait_that_ended_gives_the_cursor_back_at_once(self):
        self.assertTrue(self.answer["pointer_back"], "ChromeHost.PointerBack")
        self.assertEqual(self.answer["pointer_after"], "Default")


class SourceTests(unittest.TestCase):
    def test_windows_handles_a_disabled_hit_before_the_busy_pointer(self):
        source = (ROOT / "src/rust/crates/car-platform/src/ui/window/input.rs").read_text(encoding="utf-8")
        self.assertIn('if Hit::resizes(over) || (!busy && over != Hit::Client.code()) {', source)
        self.assertIn('if over == NO_INPUT {\n            default(window, message, w, l);', source)

    def test_title_ink_is_cached(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog/measure.rs").read_text(encoding="utf-8")
        self.assertIn('if let Some(Measurement(old, value)) = &*self.ink_cache.saved.borrow()', source)
        self.assertIn('self.ink_cache.saved.replace(Some(Measurement(key, result)));', source)

    def test_the_veil_follows_the_fade_and_clips_the_corner(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn('(full * f64::from(alpha) / 255.).round_ties_even() as u8,', source)
        self.assertIn('let rim = (corner == Corner::Squircle)', source)
