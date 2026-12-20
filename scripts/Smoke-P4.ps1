<#
.SYNOPSIS
  GDAF P4 - end-to-end smoke test through the real command line (TEMP folder only).
.DESCRIPTION
  Builds a throwaway GDAF root with a package in P3 format, runs "python -m gdaf_p4 validate" for five
  cases (pass, blocked, tampered, secret-like value, wrong P2 state) and checks exit codes and results.
  Never writes to the real GDAF repository. Windows PowerShell 5.1 compatible (ASCII-only source).
.PARAMETER GdafRoot
  Root folder of GDAF. Default C:\GDAF
#>
param([string]$GdafRoot = "C:\GDAF")
$ErrorActionPreference = "Stop"
Write-Host "GDAF P4 smoke test" -ForegroundColor Cyan
$mod = Join-Path $GdafRoot "02_AI_Framework\Review_Sandbox"
$smoke = Join-Path $mod "tests\smoke_e2e.py"
if (-not (Test-Path -LiteralPath $smoke -PathType Leaf)) {
    Write-Host "[FAIL] Missing: $smoke" -ForegroundColor Red
    exit 1
}
$py = Join-Path $GdafRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $py -PathType Leaf)) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $cmd) { Write-Host "[FAIL] Python not found" -ForegroundColor Red; exit 1 }
    $py = $cmd.Source
}
$p = Start-Process -FilePath $py -ArgumentList ('"' + $smoke + '"') -WorkingDirectory $mod -NoNewWindow -Wait -PassThru
if ($p.ExitCode -ne 0) {
    Write-Host "[RESULT] P4 smoke test: FAIL" -ForegroundColor Red
    exit 1
}
Write-Host "[RESULT] P4 smoke test: PASS" -ForegroundColor Green
exit 0
