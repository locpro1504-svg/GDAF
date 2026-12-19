param([string]$GdafRoot = "C:\GDAF")
$ErrorActionPreference = "Stop"
$folder = Join-Path $GdafRoot "00_Governance\P1.2_AI_Governance"
$files = @("01_AI_Governance_Policy.md","02_AI_Permission_Matrix.md","03_AI_Data_and_Security_Rules.md","04_P1.2_Review_Record.md")
$failed = $false
Write-Host "GDAF P1.2 AI Governance validation" -ForegroundColor Cyan
foreach ($name in $files) {
  $path = Join-Path $folder $name
  if (Test-Path -LiteralPath $path -PathType Leaf) { Write-Host "[PASS] Found: $path" -ForegroundColor Green }
  else { Write-Host "[FAIL] Missing: $path" -ForegroundColor Red; $failed = $true }
}
$checks = @(
  @{File="01_AI_Governance_Policy.md"; Terms=@("Human authority","No self-approval","Claude Free","Free-first","sandbox")},
  @{File="02_AI_Permission_Matrix.md"; Terms=@("P0 — DENY","P3 — SANDBOX_WRITE","P4 — REVIEWED_IMPORT","P5 — HUMAN_INTEGRATION","Human Project Owner")},
  @{File="03_AI_Data_and_Security_Rules.md"; Terms=@("SECRET","Context minimization","Prompt injection","Incident response")}
)
foreach ($check in $checks) {
  $path = Join-Path $folder $check.File
  if (Test-Path -LiteralPath $path -PathType Leaf) {
    $body = Get-Content -LiteralPath $path -Raw
    foreach ($term in $check.Terms) {
      if ($body.Contains($term)) { Write-Host "[PASS] $($check.File): $term" -ForegroundColor Green }
      else { Write-Host "[FAIL] $($check.File): missing $term" -ForegroundColor Red; $failed = $true }
    }
  }
}
if ($failed) { Write-Host "[RESULT] P1.2 technical validation: FAIL" -ForegroundColor Red; exit 1 }
Write-Host "[RESULT] P1.2 technical validation: PASS" -ForegroundColor Green
Write-Host "Technical PASS is not human approval."
exit 0
