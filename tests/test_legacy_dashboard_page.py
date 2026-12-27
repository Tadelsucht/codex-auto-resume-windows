"""Page recovery against a synthetic window and process inventory."""
import unittest

from test_standards_boundaries import INSTALL, POWERSHELL, run_ps


@unittest.skipUnless(POWERSHELL.is_file(), "Windows PowerShell required")
class LegacyDashboard(unittest.TestCase):
    def test_only_an_owned_selected_tab_can_supply_a_page(self):
        start = INSTALL.index("function Get-DashboardPage {")
        read = INSTALL[start:INSTALL.index("function Test-DashboardAnswered {", start)]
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
    throw 'unexpected process query'
}
"""
        checks = r"""
Get-DashboardPage $window
$tabs = @()
'[' + (Get-DashboardPage $window) + ']'
$tabs = @($tab)
$items[1].Selected = $true
'[' + (Get-DashboardPage $window) + ']'
$items[1].Selected = $false
$live.MainWindowHandle = [IntPtr]::Zero
'[' + (Get-DashboardPage $window) + ']'
$live.MainWindowHandle = [IntPtr]1
$root.Current.ProcessId = 48
'[' + (Get-DashboardPage $window) + ']'
$root.Current.ProcessId = 47
$live.Path = 'elsewhere'
'[' + (Get-DashboardPage $window) + ']'
$live.Path = $exe
$Uninstall = $true
'[' + (Get-DashboardPage $window) + ']'
$queries.Count
"""
        result = run_ps(fake + read + checks)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.split(), ["history"] + ["[]"] * 6 + ["0"])
