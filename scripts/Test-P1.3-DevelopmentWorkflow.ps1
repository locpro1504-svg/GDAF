param([string]$GdafRoot = "C:\GDAF")
$ErrorActionPreference="Stop"
$folder=Join-Path $GdafRoot "00_Governance\P1.3_Development_Workflow"
$files=@("01_Development_Lifecycle.md","02_Task_Lifecycle.md","03_Workflow_Execution_Rules.md","04_Task_Approval_Gates.md","05_P1.3_Review_Record.md")
$failed=$false
Write-Host "GDAF P1.3 Development Workflow validation" -ForegroundColor Cyan
foreach($name in $files){$p=Join-Path $folder $name;if(Test-Path -LiteralPath $p -PathType Leaf){Write-Host "[PASS] Found: $p" -ForegroundColor Green}else{Write-Host "[FAIL] Missing: $p" -ForegroundColor Red;$failed=$true}}
$checks=@(
@{File="02_Task_Lifecycle.md";Terms=@("PROPOSED","APPROVED","PREPARED","HANDED_OFF","IMPORTED","VALIDATED","REVIEW_REQUIRED","APPROVED_FOR_TEST","VERIFIED","INTEGRATED","FAILED_VALIDATION","IMPORT_REJECTED","FAILED_VERIFICATION","FIX_REQUIRED")},
@{File="03_Workflow_Execution_Rules.md";Terms=@("Claude Free","sandbox","allowlist","evidence")},
@{File="04_Task_Approval_Gates.md";Terms=@("G1 Task approval","G3 Import approval","G5 Test approval","G7 Integration approval","Human Project Owner")}
)
foreach($c in $checks){$p=Join-Path $folder $c.File;if(Test-Path -LiteralPath $p){$body=Get-Content -LiteralPath $p -Raw;foreach($term in $c.Terms){if($body.Contains($term)){Write-Host "[PASS] $($c.File): $term" -ForegroundColor Green}else{Write-Host "[FAIL] $($c.File): missing $term" -ForegroundColor Red;$failed=$true}}}}
if($failed){Write-Host "[RESULT] P1.3 technical validation: FAIL" -ForegroundColor Red;exit 1}
Write-Host "[RESULT] P1.3 technical validation: PASS" -ForegroundColor Green
Write-Host "Technical PASS is not human approval."
exit 0
