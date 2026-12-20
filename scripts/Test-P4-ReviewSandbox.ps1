<#
.SYNOPSIS
  GDAF P4 - runs the Review & Sandbox unit tests (READ-ONLY on the repository; tests use a temp folder).
.PARAMETER GdafRoot
  Root folder of GDAF. Default C:\GDAF
#>
param([string]$GdafRoot = "C:\GDAF")
$ErrorActionPreference = "Stop"
Write-Host "GDAF P4 Review & Sandbox validation" -ForegroundColor Cyan
$mod = Join-Path $GdafRoot "02_AI_Framework\Review_Sandbox"
if (-not (Test-Path -LiteralPath (Join-Path $mod "gdaf_p4") -PathType Container)) {
    Write-Host "[FAIL] Missing: $mod\gdaf_p4" -ForegroundColor Red
    exit 1
}
$py = Join-Path $GdafRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $py -PathType Leaf)) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $cmd) { Write-Host "[FAIL] Python not found" -ForegroundColor Red; exit 1 }
    $py = $cmd.Source
}
$p = Start-Process -FilePath $py -ArgumentList "-m unittest discover -s tests -v" -WorkingDirectory $mod -NoNewWindow -Wait -PassThru
if ($p.ExitCode -ne 0) {
    Write-Host "[RESULT] P4 technical validation: FAIL" -ForegroundColor Red
    exit 1
}
Write-Host "[RESULT] P4 technical validation: PASS" -ForegroundColor Green
Write-Host "Technical PASS is not human approval."
exit 0
