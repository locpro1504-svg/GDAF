<#
.SYNOPSIS
  GDAF P5/P6 contract check - validates contract.json, the example report and runs the contract unit tests.
  Optional: -CheckDiff P5|P6 also checks that the current branch only changed files allowed for that task.
.PARAMETER GdafRoot
  Root folder of GDAF. Default C:\GDAF
.PARAMETER CheckDiff
  P5 or P6 (optional). Compares HEAD with -Base.
.PARAMETER Base
  Base branch for -CheckDiff. Default main
#>
param([string]$GdafRoot = "C:\GDAF", [ValidateSet("", "P5", "P6")][string]$CheckDiff = "", [string]$Base = "main")
$ErrorActionPreference = "Stop"
Write-Host "GDAF P5/P6 contract validation" -ForegroundColor Cyan
$dir = Join-Path $GdafRoot "00_Governance\P5_P6_Contract"
if (-not (Test-Path -LiteralPath (Join-Path $dir "contract.json") -PathType Leaf)) {
    Write-Host "[FAIL] Missing: $dir\contract.json" -ForegroundColor Red
    exit 1
}
$py = Join-Path $GdafRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $py -PathType Leaf)) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $cmd) { Write-Host "[FAIL] Python not found" -ForegroundColor Red; exit 1 }
    $py = $cmd.Source
}
$fail = $false
$steps = @(
    "validate_contract.py check-contract",
    "validate_contract.py check-report p5_report.example.json",
    "-m unittest test_contract -v"
)
if ($CheckDiff -ne "") { $steps += "validate_contract.py check-diff --task $CheckDiff --base $Base --root `"$GdafRoot`"" }
foreach ($s in $steps) {
    $p = Start-Process -FilePath $py -ArgumentList $s -WorkingDirectory $dir -NoNewWindow -Wait -PassThru
    if ($p.ExitCode -ne 0) { $fail = $true }
}
if ($fail) {
    Write-Host "[RESULT] P5/P6 contract validation: FAIL" -ForegroundColor Red
    exit 1
}
Write-Host "[RESULT] P5/P6 contract validation: PASS" -ForegroundColor Green
Write-Host "Technical PASS is not human approval."
exit 0
