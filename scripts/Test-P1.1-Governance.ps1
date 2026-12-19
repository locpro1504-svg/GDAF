param(
    [string]$GdafRoot = "C:\GDAF"
)

$ErrorActionPreference = "Stop"
$doc = Join-Path $GdafRoot "00_Governance\P1.1_Framework_Governance\01_Framework_Governance.md"
$review = Join-Path $GdafRoot "00_Governance\P1.1_Framework_Governance\02_P1.1_Review_Record.md"

$failed = $false
Write-Host "GDAF P1.1 Governance validation" -ForegroundColor Cyan
Write-Host "Root: $GdafRoot"

foreach ($path in @($doc, $review)) {
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        Write-Host "[PASS] Found: $path" -ForegroundColor Green
    } else {
        Write-Host "[FAIL] Missing: $path" -ForegroundColor Red
        $failed = $true
    }
}

if (-not $failed) {
    $content = Get-Content -LiteralPath $doc -Raw
    $required = @(
        "GDAF-GOV-001",
        "Human authority",
        "Least privilege",
        "Evidence-based verification",
        "Framework và Project",
        "Human Project Owner"
    )
    foreach ($term in $required) {
        if ($content.Contains($term)) {
            Write-Host "[PASS] Required governance topic: $term" -ForegroundColor Green
        } else {
            Write-Host "[FAIL] Missing governance topic: $term" -ForegroundColor Red
            $failed = $true
        }
    }
}

if ($failed) {
    Write-Host "[RESULT] P1.1 technical validation: FAIL" -ForegroundColor Red
    exit 1
}

Write-Host "[RESULT] P1.1 technical validation: PASS" -ForegroundColor Green
Write-Host "Note: Technical PASS does not mean human approval. Review record must be completed separately."
exit 0
