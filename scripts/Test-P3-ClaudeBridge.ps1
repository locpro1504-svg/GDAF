<#
.SYNOPSIS
  GDAF P3 - Claude Manual Bridge technical test (runs the Python unit tests; READ-ONLY on the repo).
.PARAMETER GdafRoot
  Root folder of GDAF. Default C:\GDAF
#>
param(
    [string]$GdafRoot = "C:\GDAF"
)

$ErrorActionPreference = "Continue"
$claude = Join-Path $GdafRoot "02_AI_Framework\AI_Connectors\Claude"
Write-Host "GDAF P3 Claude Manual Bridge technical test" -ForegroundColor Cyan
Write-Host "Root: $GdafRoot"

$python = $null
foreach ($c in @((Join-Path $GdafRoot ".venv\Scripts\python.exe"), (Join-Path $GdafRoot ".venv/bin/python"))) {
    if (Test-Path -LiteralPath $c -PathType Leaf) { $python = $c; break }
}
if (-not $python) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { $python = $cmd.Source }
}
if (-not $python) { Write-Host "[FAIL] Python 3.11+ not found (run Initialize-GDAF.ps1)" -ForegroundColor Red; exit 1 }
if (-not (Test-Path -LiteralPath (Join-Path $claude "tests\test_bridge.py"))) {
    Write-Host "[FAIL] tests\test_bridge.py not found under $claude" -ForegroundColor Red; exit 1
}

$required = @("Manual_Handoff.md", "Result_Import_Spec.md", "Prompt_Template.md", "README.md",
              "Result_Format.md",
              "gdaf_bridge\exporter.py", "gdaf_bridge\importer.py", "gdaf_bridge\safety.py", "gdaf_bridge\audit.py", "gdaf_bridge\p2link.py")
$missing = 0
foreach ($r in $required) {
    if (Test-Path -LiteralPath (Join-Path $claude $r)) { Write-Host "[PASS] File: $r" }
    else { Write-Host "[FAIL] Missing: $r"; $missing++ }
}

Push-Location $claude
try {
    & $python -m unittest discover -s tests -v 2>&1 | ForEach-Object { Write-Host $_ }
    $code = $LASTEXITCODE
} finally { Pop-Location }

Write-Host ""
if ($code -eq 0 -and $missing -eq 0) {
    Write-Host "[RESULT] P3 technical tests: PASS" -ForegroundColor Green
    Write-Host "Technical PASS is not human approval."
    exit 0
}
Write-Host "[RESULT] P3 technical tests: FAIL (unit tests exit $code, missing files $missing)" -ForegroundColor Red
exit 1
