<#
.SYNOPSIS
  GDAF P6 - Pre-flight check before the Inventory pilot. Read-only; changes nothing.
#>
param(
    [string]$GdafRoot = "C:\GDAF_P6",
    [string]$GameRoot = "C:\GDAF_P6_Game"
)

$script:failed = 0
function Check([bool]$Ok, [string]$Label) {
    if ($Ok) { Write-Host "[PASS] $Label" }
    else { Write-Host "[FAIL] $Label"; $script:failed++ }
}
function Has([string]$Root, [string]$Rel) { return (Test-Path -LiteralPath (Join-Path $Root $Rel)) }

foreach ($rel in @("scripts\New-GDAFTask.ps1", "02_AI_Framework\AI_Connectors\Claude\gdaf_bridge",
        "02_AI_Framework\Review_Sandbox\gdaf_p4", "02_AI_Framework\Verification\gdaf_p5")) {
    Check (Has $GdafRoot $rel) "GDAF: $rel"
}
foreach ($rel in @("project.godot", "docs\inventory_design.md", "tests\test_inventory.gd",
        "tests\test_inventory_contract.py")) {
    Check (Has $GameRoot $rel) "Game: $rel"
}
$full = [System.IO.Path]::GetFullPath($GameRoot)
$gdaf = [System.IO.Path]::GetFullPath($GdafRoot).TrimEnd('\') + '\'
Check (-not (($full + '\').StartsWith($gdaf, [System.StringComparison]::OrdinalIgnoreCase))) "Game project is outside GDAF"

$py = Get-Command python -ErrorAction SilentlyContinue
$pyOk = $false
if ($py) { & python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"; $pyOk = ($LASTEXITCODE -eq 0) }
Check $pyOk "Python 3.11+"
Check ([bool](Get-Command gdlint -ErrorAction SilentlyContinue)) "gdlint (pip install gdtoolkit)"
$godot = $env:GDAF_GODOT
if (-not $godot) {
    $hit = Get-ChildItem -Path (Join-Path $GdafRoot "tools") -Recurse -Filter "*odot*.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($hit) { $godot = $hit.FullName }
}
if (-not $godot) { $cmd = Get-Command godot -ErrorAction SilentlyContinue; if ($cmd) { $godot = $cmd.Source } }
Check ([bool]($godot -and (Test-Path -LiteralPath $godot))) "Godot 4.3+ (GDAF_GODOT, <root>\tools or PATH)"

if ($script:failed -gt 0) { Write-Host "[RESULT] FAIL ($($script:failed))"; exit 1 }
Write-Host "[RESULT] PASS"
exit 0
