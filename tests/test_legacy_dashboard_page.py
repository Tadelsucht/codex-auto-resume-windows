"""Page recovery against a synthetic window and process inventory."""
import unittest

from test_standards_boundaries import INSTALL, POWERSHELL, run_ps


@unittest.skipUnless(POWERSHELL.is_file(), "Windows PowerShell required")
class LegacyDashboard(unittest.TestCase):
    def test_selected_tab_then_owned_launch_page(self):
        close = INSTALL[INSTALL.index("function Close-OwnedDashboard {"):INSTALL.index("function Get-InstallationHolder {")]
        self.assertIn("$readPage = {", close)
        read = close[close.index("$readPage = {"):close.index("    $result =")]
        parser = INSTALL[INSTALL.index("function Get-DashboardPage {"):INSTALL.index("function Test-DashboardAnswered {")]
        read = read.replace("[Windows.Automation.AutomationElement]::FromHandle($handle)", "$root")
        fake = r"""
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2
$OwnedHome = $env:CODEX_HOME
$Uninstall = $false
$exe = Join-Path $OwnedHome 'CodexAutoResumeSettings.exe'
$window = [pscustomobject]@{ProcessId=47; ExecutablePath=$exe}
$live = [pscustomobject]@{Path=$exe; MainWindowHandle=[IntPtr]1; Responding=$true}
$live | Add-Member ScriptMethod Dispose {}
function Get-Process { $live }
$root = [pscustomobject]@{Current=@{ProcessId=47}}
$root | Add-Member ScriptMethod FindAll { $tabs }
$tab = New-Object PSObject
$tab | Add-Member ScriptMethod FindAll { $items }
$tabs = @($tab)
$items = @(0..5 | ForEach-Object {
    $item = [pscustomobject]@{Selected=($_ -eq 2)}
    $item | Add-Member ScriptMethod GetCurrentPropertyValue { $this.Selected }
    $item
})
$script:queries = @()
function Get-CimInstance {
    param($Query)
    $script:queries += $Query
    [pscustomobject]@{CommandLine='app --page=pending --unrelated=private'}
}
"""
        checks = r"""
& $readPage $window
$queries.Count
$tabs = @()
& $readPage $window
$queries.Count
$queries[0] -ceq ('SELECT CommandLine FROM Win32_Process WHERE ProcessId=47 AND ExecutablePath="' + $exe.Replace('\','\\') + '"')
$live.MainWindowHandle = [IntPtr]::Zero
'[' + (& $readPage $window) + ']'
$live.MainWindowHandle = [IntPtr]1
$root.Current.ProcessId = 48
'[' + (& $readPage $window) + ']'
$root.Current.ProcessId = 47
$live.Path = 'elsewhere'
'[' + (& $readPage $window) + ']'
$live.Path = $exe
$Uninstall = $true
'[' + (& $readPage $window) + ']'
$queries.Count
"""
        result = run_ps(parser + fake + read + checks)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.split(), ["history", "0", "pending", "1", "True", "[]", "[]", "[]", "[]", "1"])
