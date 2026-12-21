<#
.SYNOPSIS
  GDAF P3 <-> P2 link - end-to-end technical test in a TEMPORARY folder (never writes to the real GDAF root).
.DESCRIPTION
  Uses the real P2 library to build a Task up to HANDED_OFF, then runs the real P3 bridge (export, import, promote),
  lets P2 record G3 and move the Task to IMPORTED, and runs the real P4 validation. Checks that:
    - P3 never changes a P2 file (task.json, manifests, audit.jsonl),
    - P3 writes only its own chain (bridge_audit.jsonl) and it verifies,
    - the P2 audit chain is still valid after P3 ran,
    - P3 refuses once the Task is no longer HANDED_OFF,
    - P4 accepts the package of a P2 Task.
  The gate decisions below are TEST data (approver "Test Owner"), not approvals. Technical PASS is not human approval.
  Compatible with Windows PowerShell 5.1 (ASCII-only source).
.PARAMETER GdafRoot
  Root folder of the real GDAF repo (to find P2/P3/P4 code). Default C:\GDAF
.PARAMETER KeepScratch
  Do not delete the scratch folder (for debugging).
#>
param(
    [string]$GdafRoot = "C:\GDAF",
    [switch]$KeepScratch
)

$ErrorActionPreference = "Stop"
$script:Total = 0
$script:Failed = 0
function Add-Result {
    param([bool]$Ok, [string]$Message)
    $script:Total++
    if ($Ok) { Write-Host "[PASS] $Message" -ForegroundColor Green }
    else { Write-Host "[FAIL] $Message" -ForegroundColor Red; $script:Failed++ }
}

$libPath = Join-Path (Join-Path $GdafRoot "scripts") "lib"
$libPath = Join-Path $libPath "GDAF.Core.ps1"
$claude = Join-Path (Join-Path $GdafRoot "02_AI_Framework") "AI_Connectors"
$claude = Join-Path $claude "Claude"
$p4dir = Join-Path (Join-Path $GdafRoot "02_AI_Framework") "Review_Sandbox"
$tplSrc = Join-Path (Join-Path (Join-Path $GdafRoot "02_AI_Framework") "Templates") "Prompt_Template.md"
foreach ($need in @($libPath, $claude, $p4dir, $tplSrc)) {
    if (-not (Test-Path -LiteralPath $need)) { Write-Host "[FAIL] Missing: $need" -ForegroundColor Red; exit 1 }
}
$python = $null
foreach ($c in @((Join-Path $GdafRoot ".venv\Scripts\python.exe"), (Join-Path $GdafRoot ".venv/bin/python"))) {
    if (Test-Path -LiteralPath $c -PathType Leaf) { $python = $c; break }
}
if (-not $python) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { $python = $cmd.Source }
}
if (-not $python) { Write-Host "[FAIL] Python 3.11+ not found (run Initialize-GDAF.ps1)" -ForegroundColor Red; exit 1 }
. $libPath

Write-Host "GDAF P3 <-> P2 link end-to-end test" -ForegroundColor Cyan
Write-Host "Repo: $GdafRoot"

$env:PYTHONIOENCODING = "utf-8"
$sep = [System.IO.Path]::PathSeparator
function Invoke-Py {
    # Runs python with the given arguments; returns @{ Code; Out }.
    param([string]$PyPath, [string[]]$PyArgs)
    $old = $env:PYTHONPATH
    $env:PYTHONPATH = $PyPath
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $lines = @(& $python @PyArgs 2>&1 | ForEach-Object { "$_" })
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $prev; $env:PYTHONPATH = $old }
    return [pscustomobject]@{ Code = $code; Out = ($lines -join "`n") }
}
function Get-Sha {
    param([string]$Path)
    return (Get-GdafSha256Bytes ([System.IO.File]::ReadAllBytes($Path)))
}

$Scr = Join-Path ([System.IO.Path]::GetTempPath()) ("GDAF_P3P2_TEST_" + [guid]::NewGuid().ToString("N"))
$Proj = Join-Path $Scr "proj"
$utf8 = New-Object System.Text.UTF8Encoding($false)
try {
    foreach ($d in @("03_Task_Manager", "00_Governance", "06_Test_Evidence", "02_AI_Framework/Templates", "proj/src", "proj/docs")) {
        New-Item -ItemType Directory -Path (Join-Path $Scr $d) -Force | Out-Null
    }
    Copy-Item -LiteralPath $tplSrc -Destination (Join-Path $Scr "02_AI_Framework/Templates/Prompt_Template.md")
    [System.IO.File]::WriteAllText((Join-Path $Scr "00_Governance/policy.md"), "policy v1", $utf8)
    [System.IO.File]::WriteAllText((Join-Path $Proj "src/inventory.gd"), "extends Node`nfunc add_item(): pass`n", $utf8)
    [System.IO.File]::WriteAllText((Join-Path $Proj "docs/design.md"), "# Design`nInventory holds items.`n", $utf8)

    # ---------------------------------------------------------------- 1. P2 builds the Task up to HANDED_OFF (real P2 code)
    Write-Host ""
    Write-Host "--- 1. P2 prepares a Task up to HANDED_OFF" -ForegroundColor Cyan
    $t = New-GdafTask -GdafRoot $Scr -Title "Inventory" -Objective "Add inventory" -ProjectId "TEST" -TaskType "CODE" -Requester "tester" -Owner "Human Project Owner" -ScopeIn @("src/inventory.gd") -ScopeOut @("UI") -Dependencies @() -AcceptanceCriteria @("add works", "remove missing does not crash") -ContextRefs @("src/inventory.gd", "docs/design.md") -Agent "Gameplay Programmer" -Provider "Claude_Manual" -PermissionLevel "P3" -DataClass "PROJECT" -Risk "LOW" -ChangeClass "CODE" -Actor "tester"
    $id = $t.id
    $tdir = Join-Path (Join-Path $Scr "03_Task_Manager") $id
    [void](Add-GdafGateDecision -GdafRoot $Scr -TaskId $id -Gate "G1" -Decision "APPROVED" -Approver "Test Owner" -ScopeRef "scope v1" -Notes "" -HumanConfirmed)
    [void](Invoke-GdafTransition -GdafRoot $Scr -TaskId $id -To "APPROVED" -Actor "tester")
    [void](New-GdafManifest -GdafRoot $Scr -TaskId $id -ProjectRoot $Proj -Paths @("src/inventory.gd", "docs/design.md") -ExpectedTarget "src/" -Actor "tester")
    [void](Invoke-GdafTransition -GdafRoot $Scr -TaskId $id -To "PREPARED" -Actor "tester")

    $r = Invoke-Py $claude @("-m", "gdaf_bridge", "--root", $Scr, "export", "--task-id", $id)
    Add-Result (($r.Code -eq 2) -and ($r.Out -match "HANDED_OFF")) "NEG: P3 refuses to export while the Task is PREPARED (G2 not yet recorded)"

    [void](Add-GdafGateDecision -GdafRoot $Scr -TaskId $id -Gate "G2" -Decision "APPROVED" -Approver "Test Owner" -ScopeRef "Claude_Manual, PROJECT, manifest M001" -Notes "" -HumanConfirmed)
    [void](Invoke-GdafTransition -GdafRoot $Scr -TaskId $id -To "HANDED_OFF" -Actor "tester")
    Add-Result ([string](Read-GdafTask $Scr $id).state -eq "HANDED_OFF") "P2 moved the Task to HANDED_OFF"

    $p2files = @((Join-Path $tdir "task.json"), (Join-Path $tdir "audit.jsonl"), (Join-Path (Join-Path $tdir "manifests") "M001.json"))
    $before = @{}
    foreach ($f in $p2files) { $before[$f] = Get-Sha $f }

    # ---------------------------------------------------------------- 2. P3 export
    Write-Host ""
    Write-Host "--- 2. P3 export (P2 mode)" -ForegroundColor Cyan
    $r = Invoke-Py $claude @("-m", "gdaf_bridge", "--root", $Scr, "export", "--task-id", $id)
    Add-Result ($r.Code -eq 0) "export exit code 0"
    if ($r.Code -ne 0) { Write-Host $r.Out }
    $prompt = Join-Path (Join-Path (Join-Path (Join-Path $Scr "04_Workspace") "Prepared") $id) "v001/prompt.md"
    Add-Result (Test-Path -LiteralPath $prompt -PathType Leaf) "prompt.md written to 04_Workspace/Prepared"
    $ptxt = ""
    if (Test-Path -LiteralPath $prompt) { $ptxt = [System.IO.File]::ReadAllText($prompt, $utf8) }
    Add-Result (($ptxt -match $id) -and ($ptxt -match "func add_item") -and ($ptxt -match "GDAF-RESULT v1") -and ($ptxt -notmatch "\{\{")) "prompt has Task ID, context file and the GDAF-RESULT v1 format; no unfilled placeholder"
    $mf = Read-GdafManifest $Scr $id "M001.json"
    Add-Result ($ptxt -match [regex]::Escape([string]$mf.context_hash)) "prompt carries the P2 context hash"

    # ---------------------------------------------------------------- 3. import (the human pasted Claude's answer into a file)
    Write-Host ""
    Write-Host "--- 3. P3 import and promote (G3 decision of the human)" -ForegroundColor Cyan
    $resFile = Join-Path $Scr "result.txt"
    $resText = "GDAF-RESULT v1`ntask_id: $id`nprovider: claude-free-manual`nsummary: test`n`n-----FILE: src/inventory.gd-----`nextends Node`nfunc add_item(): print(1)`n-----END FILE-----`n"
    [System.IO.File]::WriteAllText($resFile, $resText, $utf8)
    $r = Invoke-Py $claude @("-m", "gdaf_bridge", "--root", $Scr, "import", "--task-id", $id, "--file", $resFile)
    Add-Result (($r.Code -eq 0) -and ($r.Out -match "\[VALIDATED\]")) "import VALIDATED"
    $imp = ""
    $conf = ""
    if ($r.Out -match "import_id=(imp-\S+)") { $imp = $Matches[1] }
    if ($r.Out -match "package hash\): (\w+)") { $conf = $Matches[1] }
    Add-Result (($imp -ne "") -and ($conf -ne "")) "import_id and confirm hash printed"

    $outScope = Join-Path $Scr "bad_result.txt"
    [System.IO.File]::WriteAllText($outScope, ($resText -replace "src/inventory.gd", "src/other.gd"), $utf8)
    $r2 = Invoke-Py $claude @("-m", "gdaf_bridge", "--root", $Scr, "import", "--task-id", $id, "--file", $outScope)
    Add-Result (($r2.Code -eq 1) -and ($r2.Out -match "allowed_paths")) "NEG: a file outside the P2 scope_in is rejected and quarantined"

    $r = Invoke-Py $claude @("-m", "gdaf_bridge", "--root", $Scr, "promote", "--task-id", $id, "--import-id", $imp, "--approver", "Test Owner", "--confirm", $conf)
    Add-Result (($r.Code -eq 0) -and ($r.Out -match "Set-GDAFTaskGate.ps1") -and ($r.Out -match "-To IMPORTED")) "promote OK and prints the P2 commands to run next"
    Add-Result ((Read-GdafTask $Scr $id).state -eq "HANDED_OFF") "P3 did not change the P2 state (still HANDED_OFF)"

    $same = $true
    foreach ($f in $p2files) { if ((Get-Sha $f) -ne $before[$f]) { $same = $false; Write-Host "  changed: $f" } }
    Add-Result $same "P3 changed no P2 file (task.json, audit.jsonl, manifest M001)"
    Add-Result ((Test-GdafAudit $Scr $id).Ok) "P2 audit chain still valid after P3 ran"
    $bridgeLog = Join-Path $tdir "bridge_audit.jsonl"
    Add-Result (Test-Path -LiteralPath $bridgeLog -PathType Leaf) "P3 wrote its own chain: bridge_audit.jsonl in the Task folder"
    Add-Result (-not (Test-Path -LiteralPath (Join-Path (Join-Path $Scr "07_Logs") "audit.jsonl"))) "nothing written to 07_Logs (standalone log not used for P2 Tasks)"
    $r = Invoke-Py $claude @("-m", "gdaf_bridge", "--root", $Scr, "verify-audit", "--task-id", $id)
    Add-Result (($r.Code -eq 0) -and ($r.Out -match "chain intact")) "bridge_audit.jsonl verifies"

    # ---------------------------------------------------------------- 4. P2 records G3 and moves to IMPORTED
    Write-Host ""
    Write-Host "--- 4. P2 records G3 and moves to IMPORTED; P4 validates" -ForegroundColor Cyan
    [void](Add-GdafGateDecision -GdafRoot $Scr -TaskId $id -Gate "G3" -Decision "APPROVED" -Approver "Test Owner" -ScopeRef ("P3 import " + $imp + ", package " + $conf) -Notes "" -HumanConfirmed)
    [void](Invoke-GdafTransition -GdafRoot $Scr -TaskId $id -To "IMPORTED" -Actor "tester")
    Add-Result ((Read-GdafTask $Scr $id).state -eq "IMPORTED") "P2 accepted HANDED_OFF -> IMPORTED after the P3 promote"

    $r = Invoke-Py $claude @("-m", "gdaf_bridge", "--root", $Scr, "export", "--task-id", $id)
    Add-Result (($r.Code -eq 2) -and ($r.Out -match "HANDED_OFF")) "NEG: P3 export refused once the Task is IMPORTED"
    $r = Invoke-Py $claude @("-m", "gdaf_bridge", "--root", $Scr, "import", "--task-id", $id, "--file", $resFile)
    Add-Result ($r.Code -eq 2) "NEG: P3 import refused once the Task is IMPORTED"

    $r = Invoke-Py ($p4dir + $sep + $claude) @("-m", "gdaf_p4", "--root", $Scr, "validate", "--task", $id, "--import-id", $imp)
    Add-Result (($r.Code -eq 0) -and ($r.Out -match "validate: PASS")) "P4 validate PASS on the package of a P2 Task (scope and baseline from task.json)"
    if ($r.Code -ne 0) { Write-Host $r.Out }
    Add-Result (-not ($r.Out -match "P2_TASK_MISSING")) "P4 found the P2 record (no P2_TASK_MISSING warning)"
    $rep = "04_Workspace/Review/" + $id + "/" + $imp + "/p4_report.json"
    [void](Invoke-GdafTransition -GdafRoot $Scr -TaskId $id -To "VALIDATED" -Actor "tester" -ValidationRef $rep)
    Add-Result ((Read-GdafTask $Scr $id).state -eq "VALIDATED") "P2 accepted IMPORTED -> VALIDATED with the P4 report"
    Add-Result ((Test-GdafAudit $Scr $id).Ok) "P2 audit chain valid at the end"
} catch {
    Write-Host "[FAIL] Unexpected error: $($_.Exception.Message)" -ForegroundColor Red
    $script:Failed++
    $script:Total++
} finally {
    if ($KeepScratch) { Write-Host "Scratch kept: $Scr" }
    else { Remove-Item -LiteralPath $Scr -Recurse -Force -ErrorAction SilentlyContinue }
}

Write-Host ""
if ($script:Failed -eq 0) {
    Write-Host "[RESULT] PASS (P3-P2 link: $($script:Total) checks, 0 failed)" -ForegroundColor Green
    Write-Host "Technical PASS is not human approval."
    exit 0
}
Write-Host "[RESULT] FAIL (P3-P2 link: $($script:Failed) of $($script:Total) checks failed)" -ForegroundColor Red
exit 1
