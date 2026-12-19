param([string]$GdafRoot = "C:\GDAF")
$ErrorActionPreference = "Stop"
$folder = Join-Path $GdafRoot "00_Governance\P1.4_Code_Change_Control"
$files = @(
 "01_Code_Change_Control_Policy.md",
 "02_Change_Request_and_Approval.md",
 "03_Diff_Manifest_and_Review.md",
 "04_Integration_Rollback_and_Versioning.md",
 "05_P1.4_Review_Record.md"
)
$failed = $false
Write-Host "GDAF P1.4 Code Change Control validation" -ForegroundColor Cyan
foreach ($name in $files) {
    $path = Join-Path $folder $name
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        Write-Host "[PASS] Found: $path" -ForegroundColor Green
    } else {
        Write-Host "[FAIL] Missing: $path" -ForegroundColor Red
        $failed = $true
    }
}
$checks = @(
 @{File="01_Code_Change_Control_Policy.md"; Terms=@("Human Project Owner","sandbox","AI must not","RELEASE")},
 @{File="02_Change_Request_and_Approval.md"; Terms=@("G1 Task approval","G3 Import approval","G7 Integration approval","PENDING")},
 @{File="03_Diff_Manifest_and_Review.md"; Terms=@("SHA-256","path traversal","REVISION_REQUIRED","BLOCKED")},
 @{File="04_Integration_Rollback_and_Versioning.md"; Terms=@("Human-only integration","rollback","commit hash","VERIFIED")}
)
foreach ($check in $checks) {
    $path = Join-Path $folder $check.File
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        $body = Get-Content -LiteralPath $path -Raw
        foreach ($term in $check.Terms) {
            if ($body.Contains($term)) {
                Write-Host "[PASS] $($check.File): $term" -ForegroundColor Green
            } else {
                Write-Host "[FAIL] $($check.File): missing $term" -ForegroundColor Red
                $failed = $true
            }
        }
    }
}
if ($failed) {
    Write-Host "[RESULT] P1.4 technical validation: FAIL" -ForegroundColor Red
    exit 1
}
Write-Host "[RESULT] P1.4 technical validation: PASS" -ForegroundColor Green
Write-Host "Technical PASS is not human approval."
exit 0
