<#
.SYNOPSIS
  GDAF P2 - Task pipeline technical test (positive + negative tests).
.DESCRIPTION
  1. Static checks on the real GDAF root (READ-ONLY): files present, ASCII-only, parse OK,
     no Windows PowerShell 5.1-incompatible syntax, no network/browser automation, no git write commands.
  2. Functional tests inside a TEMPORARY scratch folder (created under %TEMP%, deleted at the end):
     task creation, state machine, gates, manifest rules, pause/resume, audit tamper detection.
  It never writes to the real GDAF root. Technical PASS is not human approval.
  Compatible with Windows PowerShell 5.1 (ASCII-only source).
.PARAMETER GdafRoot
  Root folder of GDAF (used for the static checks only). Default C:\GDAF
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
$script:Skipped = 0

function Add-Result {
    param([bool]$Ok, [string]$Message)
    $script:Total++
    if ($Ok) { Write-Host "[PASS] $Message" -ForegroundColor Green }
    else { Write-Host "[FAIL] $Message" -ForegroundColor Red; $script:Failed++ }
}
function Add-Skip {
    param([string]$Message)
    $script:Skipped++
    Write-Host "[SKIP] $Message" -ForegroundColor Yellow
}
function Test-Throws {
    # True when the block throws and the message matches the pattern (negative test).
    param([scriptblock]$Block, [string]$Pattern)
    try { & $Block | Out-Null } catch { return ($_.Exception.Message -match $Pattern) }
    return $false
}

$libPath = Join-Path (Join-Path $PSScriptRoot "lib") "GDAF.Core.ps1"
if (-not (Test-Path -LiteralPath $libPath -PathType Leaf)) {
    Write-Host "[FAIL] Missing library: $libPath" -ForegroundColor Red
    exit 1
}
. $libPath

Write-Host "GDAF P2 task pipeline test" -ForegroundColor Cyan
Write-Host "Root (static checks): $GdafRoot"

# ======================================================================== 1. static checks
Write-Host ""
Write-Host "--- 1. Static checks (read-only)" -ForegroundColor Cyan
$p2Scripts = @("New-GDAFTask.ps1", "Get-GDAFTask.ps1", "Set-GDAFTaskGate.ps1", "Set-GDAFTaskState.ps1", "Set-GDAFTaskPause.ps1", "New-GDAFManifest.ps1", "Close-GDAFTask.ps1", "Test-P2-TaskPipeline.ps1")
$p2Files = @()
foreach ($s in $p2Scripts) { $p2Files += (Join-Path $PSScriptRoot $s) }
$p2Files += $libPath
$missing = @($p2Files | Where-Object { -not (Test-Path -LiteralPath $_ -PathType Leaf) })
Add-Result ($missing.Count -eq 0) ("P2 scripts present (" + $p2Files.Count + " files)")
$tpl = @("02_AI_Framework/Templates/Task_Record_Schema.md", "02_AI_Framework/Templates/Prompt_Template.md")
foreach ($t in $tpl) {
    $tp = Join-Path $GdafRoot $t
    Add-Result (Test-Path -LiteralPath $tp -PathType Leaf) "Template present: $t"
}
$promptPath = Join-Path $GdafRoot "02_AI_Framework/Templates/Prompt_Template.md"
if (Test-Path -LiteralPath $promptPath) {
    $pt = Read-GdafTextFile $promptPath
    $needed = @("{{TASK_ID}}", "{{OBJECTIVE}}", "{{SCOPE_IN}}", "{{ACCEPTANCE_CRITERIA}}", "{{CONTEXT_FILES}}")
    $lack = @($needed | Where-Object { $pt.IndexOf($_) -lt 0 })
    Add-Result ($lack.Count -eq 0) "Prompt template has required placeholders"
    Add-Result ($pt -match '(?i)untrusted') "Prompt template treats provided content as untrusted data"
}
$nonAscii = @()
$noParse = @()
$badSyntax = @()
$netCalls = @()
$gitWrites = @()
$selfName = "Test-P2-TaskPipeline.ps1"
foreach ($f in $p2Files) {
    if (-not (Test-Path -LiteralPath $f -PathType Leaf)) { continue }
    $bytes = [System.IO.File]::ReadAllBytes($f)
    foreach ($b in $bytes) { if ($b -gt 127) { $nonAscii += (Split-Path $f -Leaf); break } }
    $err = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile($f, [ref]$null, [ref]$err)
    if ($err) { $noParse += (Split-Path $f -Leaf) }
    if ((Split-Path $f -Leaf) -eq $selfName) { continue }   # this file holds the patterns below
    $text = [System.Text.Encoding]::ASCII.GetString($bytes)
    $codeOnly = [regex]::Replace($text, '(?s)<#.*?#>', '')
    $codeOnly = [regex]::Replace($codeOnly, '(?m)^\s*#.*$', '')
    foreach ($rx in @('\?\?', '\?\.', '-AsHashtable', '-Parallel', '\s&&\s', 'GetRelativePath', '-AsByteStream', '\$IsWindows', '\$IsLinux', '-SkipHttpErrorCheck', 'ConvertFrom-Json\s+-Depth')) {
        if ([regex]::IsMatch($codeOnly, $rx)) { $badSyntax += ((Split-Path $f -Leaf) + ": " + $rx) }
    }
    foreach ($rx in @('Invoke-WebRequest', 'Invoke-RestMethod', 'Start-Process', 'Net\.WebClient', 'HttpClient', 'Selenium', 'Playwright', 'SendKeys', 'InternetExplorer', 'AutoHotkey')) {
        if ([regex]::IsMatch($codeOnly, $rx)) { $netCalls += ((Split-Path $f -Leaf) + ": " + $rx) }
    }
    foreach ($rx in @('\bgit\s+(commit|push|merge|tag|reset|checkout|rebase)\b', '&\s*git\b')) {
        if ([regex]::IsMatch($codeOnly, $rx)) { $gitWrites += ((Split-Path $f -Leaf) + ": " + $rx) }
    }
}
Add-Result ($nonAscii.Count -eq 0) ("P2 sources are ASCII-only" + $(if ($nonAscii.Count -gt 0) { ": " + ($nonAscii -join ", ") } else { "" }))
Add-Result ($noParse.Count -eq 0) ("P2 sources parse without syntax errors" + $(if ($noParse.Count -gt 0) { ": " + ($noParse -join ", ") } else { "" }))
Add-Result ($badSyntax.Count -eq 0) ("No syntax unsupported by Windows PowerShell 5.1" + $(if ($badSyntax.Count -gt 0) { ": " + ($badSyntax -join "; ") } else { "" }))
Add-Result ($netCalls.Count -eq 0) ("No network, browser or UI automation in P2 code (GDAF-GOV-002 section 6)" + $(if ($netCalls.Count -gt 0) { ": " + ($netCalls -join "; ") } else { "" }))
Add-Result ($gitWrites.Count -eq 0) ("P2 code never runs git write commands (commit/push/merge/tag)" + $(if ($gitWrites.Count -gt 0) { ": " + ($gitWrites -join "; ") } else { "" }))

# ======================================================================== 2. scratch environment
Write-Host ""
Write-Host "--- 2. Functional tests (scratch folder)" -ForegroundColor Cyan
$Scr = Join-Path ([System.IO.Path]::GetTempPath()) ("GDAF_P2_TEST_" + [guid]::NewGuid().ToString("N"))
$Proj = Join-Path $Scr "proj"
$today = Get-GdafToday
try {
    foreach ($d in @("03_Task_Manager", "00_Governance", "06_Test_Evidence", "proj/src", "proj/docs", "proj/keys", "proj/config", "proj/assets", "proj/.git", "proj/node_modules")) {
        New-Item -ItemType Directory -Path (Join-Path $Scr $d) -Force | Out-Null
    }
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText((Join-Path $Scr "00_Governance/Legacy_Task_Record.md"), ("legacy GDAF-" + $today + "-0001 and GDAF-CHG-" + $today + "-0001"), $utf8)
    [System.IO.File]::WriteAllText((Join-Path $Scr "00_Governance/policy.md"), "policy v1", $utf8)
    [System.IO.File]::WriteAllText((Join-Path $Proj "src/inventory.gd"), "extends Node`nfunc add_item(): pass`n", $utf8)
    [System.IO.File]::WriteAllText((Join-Path $Proj "docs/design.md"), "# Design`nInventory holds items.`n", $utf8)
    [System.IO.File]::WriteAllText((Join-Path $Proj ".env"), "A=1", $utf8)
    [System.IO.File]::WriteAllText((Join-Path $Proj "keys/server.pem"), "not a real key", $utf8)
    [System.IO.File]::WriteAllText((Join-Path $Proj "config/api_token.txt"), "x", $utf8)
    $fakeAws = "AKIA" + "ABCDEFGHIJKLMNOP"
    [System.IO.File]::WriteAllText((Join-Path $Proj "src/leak.gd"), ("var k = `"" + $fakeAws + "`"`n"), $utf8)
    $fakePw = "pass" + "word = Sup3r" + "S3cretValue99"
    [System.IO.File]::WriteAllText((Join-Path $Proj "docs/notes.txt"), ($fakePw + "`n"), $utf8)
    [System.IO.File]::WriteAllBytes((Join-Path $Proj "assets/logo.bin"), [byte[]](1, 2, 0, 3, 4, 0, 5))
    [System.IO.File]::WriteAllText((Join-Path $Proj "docs/big.txt"), ("a" * (300 * 1024)), $utf8)
    [System.IO.File]::WriteAllText((Join-Path $Proj ".git/config"), "[core]", $utf8)
    [System.IO.File]::WriteAllText((Join-Path $Proj "node_modules/x.js"), "x", $utf8)

    function New-TestTask {
        param([string]$Title = "Test task", [string]$TaskType = "CODE", [string]$Agent = "Gameplay Programmer", [string]$Perm = "P3", [string]$Data = "PROJECT", [string]$Provider = "Claude_Manual", [string]$ChangeClass = "CODE", [string]$Risk = "LOW", [string[]]$Refs = @("src/inventory.gd", "docs/design.md"))
        return (New-GdafTask -GdafRoot $Scr -Title $Title -Objective "Test objective" -ProjectId "TEST" -TaskType $TaskType -Requester "tester" -Owner "Human Project Owner" -ScopeIn @("src/inventory.gd") -ScopeOut @("everything else") -Dependencies @() -AcceptanceCriteria @("works") -ContextRefs $Refs -Agent $Agent -Provider $Provider -PermissionLevel $Perm -DataClass $Data -Risk $Risk -ChangeClass $ChangeClass -Actor "tester")
    }
    function Set-TestGate {
        param([string]$Id, [string]$Gate, [string]$Decision = "APPROVED", [string]$Ref = "test scope")
        return (Add-GdafGateDecision -GdafRoot $Scr -TaskId $Id -Gate $Gate -Decision $Decision -Approver "Test Owner" -ScopeRef $Ref -Notes "" -HumanConfirmed)
    }
    function Move-TestTask {
        param([string]$Id, [string]$To, [string]$Reason = "", [string]$Evidence = "", [string]$Change = "", [string]$Validation = "", [switch]$Human)
        if ($Human) { return (Invoke-GdafTransition -GdafRoot $Scr -TaskId $Id -To $To -Actor "tester" -Reason $Reason -Approver "Test Owner" -HumanConfirmed) }
        return (Invoke-GdafTransition -GdafRoot $Scr -TaskId $Id -To $To -Actor "tester" -Reason $Reason -EvidenceRef $Evidence -ChangeRef $Change -ValidationRef $Validation)
    }
    function Build-TestManifest {
        param([string]$Id)
        return (New-GdafManifest -GdafRoot $Scr -TaskId $Id -ProjectRoot $Proj -Paths @("src/inventory.gd", "docs/design.md") -ExpectedTarget "src/" -Actor "tester")
    }
    function Get-State { param([string]$Id) return ([string](Read-GdafTask $Scr $Id).state) }

    # ---------------------------------------------------------------- 2.1 task creation (G0)
    Write-Host ""
    Write-Host "  2.1 Task creation" -ForegroundColor Cyan
    $t1 = New-TestTask -Title "Inventory"
    Add-Result ($t1.id -eq ("GDAF-" + $today + "-0002")) "Task ID skips IDs already used in governance task records ($($t1.id))"
    Add-Result ($t1.change_id -eq ("GDAF-CHG-" + $today + "-0002")) "Change ID generated and unique ($($t1.change_id))"
    Add-Result ($t1.state -eq "PROPOSED") "New task starts in PROPOSED"
    Add-Result ((Test-Path -LiteralPath (Join-Path $Scr ("03_Task_Manager/" + $t1.id + "/TASK.md"))) -and (Test-Path -LiteralPath (Join-Path $Scr ("03_Task_Manager/" + $t1.id + "/audit.jsonl")))) "task.json, TASK.md and audit.jsonl created"
    Add-Result ((Test-GdafAudit $Scr $t1.id).Ok) "Audit chain valid after creation"
    $t2 = New-TestTask -Title "Second"
    Add-Result ($t2.id -eq ("GDAF-" + $today + "-0003")) "Second task gets the next number"
    Add-Result (Test-Throws { New-TestTask -Data "SECRET" } "SECRET") "NEG: data class SECRET refused"
    Add-Result (Test-Throws { New-GdafTask -GdafRoot $Scr -Title ("Use token " + "sk-" + ("a" * 30)) -Objective "o" -ProjectId "T" -TaskType "CODE" -Requester "r" -Owner "o" -ScopeIn @("a") -ScopeOut @() -Dependencies @() -AcceptanceCriteria @("c") -ContextRefs @() -Agent "Orchestrator" -Provider "None" -PermissionLevel "P2" -DataClass "PROJECT" -Risk "LOW" -ChangeClass "" -Actor "t" } "credential") "NEG: credential in task text refused"
    Add-Result (Test-Throws { New-TestTask -Refs @("../outside.txt") } "traversal") "NEG: context ref with .. refused at intake"
    Add-Result (Test-Throws { New-TestTask -Refs @("C:\Windows/win.ini") } "absolute|drive") "NEG: absolute context ref refused at intake"
    Add-Result (Test-Throws { New-TestTask -Agent "Code Reviewer" -Perm "P3" } "at most P2") "NEG: agent cannot exceed its maximum permission (GOV-003)"
    Add-Result (Test-Throws { New-TestTask -ChangeClass "RELEASE" -Perm "P2" } "human-only") "NEG: RELEASE is human-only"
    Add-Result (Test-Throws { New-TestTask -ChangeClass "GOV" -Perm "P3" } "only propose") "NEG: GOV change limited to propose (P2)"
    Add-Result (Test-Throws { New-GdafTask -GdafRoot $Scr -Title "x" -Objective "o" -ProjectId "T" -TaskType "CODE" -Requester "r" -Owner "o" -ScopeIn @() -ScopeOut @() -Dependencies @() -AcceptanceCriteria @("c") -ContextRefs @() -Agent "Orchestrator" -Provider "None" -PermissionLevel "P2" -DataClass "PROJECT" -Risk "LOW" -ChangeClass "" -Actor "t" } "ScopeIn") "NEG: task without scope refused"

    # ---------------------------------------------------------------- 2.2 gates and state machine
    Write-Host ""
    Write-Host "  2.2 Gates and state machine (happy path)" -ForegroundColor Cyan
    $id = $t1.id
    Add-Result (Test-Throws { Move-TestTask $id "VERIFIED" } "not allowed") "NEG: PROPOSED -> VERIFIED (skipping states) refused"
    Add-Result (Test-Throws { Move-TestTask $id "APPROVED" } "no open decision") "NEG: PROPOSED -> APPROVED without G1 refused"
    Add-Result (Test-Throws { Add-GdafGateDecision -GdafRoot $Scr -TaskId $id -Gate "G1" -Decision "APPROVED" -Approver "Test Owner" -ScopeRef "x" -Notes "" } "human confirmation") "NEG: gate decision without human confirmation refused"
    Add-Result (Test-Throws { Add-GdafGateDecision -GdafRoot $Scr -TaskId $id -Gate "G1" -Decision "APPROVED" -Approver "Claude" -ScopeRef "x" -Notes "" -HumanConfirmed } "human name") "NEG: AI identity cannot approve (no self-approval)"
    Add-Result (Test-Throws { Add-GdafGateDecision -GdafRoot $Scr -TaskId $id -Gate "G1" -Decision "APPROVED" -Approver "Test Owner" -ScopeRef "" -Notes "" -HumanConfirmed } "ScopeRef") "NEG: approval without scope/artifact reference refused"
    Add-Result (Test-Throws { Set-TestGate $id "G4" } "can only be recorded") "NEG: G4 cannot be recorded while PROPOSED"
    Add-Result (Test-Throws { Add-GdafGateDecision -GdafRoot $Scr -TaskId $id -Gate "G1" -Decision "FAILED" -Approver "Test Owner" -ScopeRef "x" -Notes "" -HumanConfirmed } "accepts") "NEG: G1 does not accept decision FAILED"
    [void](Set-TestGate $id "G1" "APPROVED" "scope in TASK.md v1")
    [void](Move-TestTask $id "APPROVED")
    Add-Result ((Get-State $id) -eq "APPROVED") "G1 recorded, PROPOSED -> APPROVED"
    $a = @((Read-GdafTask $Scr $id).approvals)[0]
    Add-Result (($a.outcome -eq "USED") -and ($null -ne $a.consumed_by_seq)) "G1 decision marked USED by the transition"
    Add-Result (Test-Throws { Move-TestTask $id "PREPARED" } "No context manifest") "NEG: APPROVED -> PREPARED without manifest refused"
    $m1 = Build-TestManifest $id
    Add-Result (($m1.Included -eq 2) -and ($m1.Manifest -eq "M001.json")) "Manifest M001 built with the 2 requested files"
    [void](Move-TestTask $id "PREPARED")
    Add-Result (((Get-State $id) -eq "PREPARED") -and (Test-Path -LiteralPath (Join-Path $Scr ("05_Sandbox/" + $id)) -PathType Container)) "APPROVED -> PREPARED creates the sandbox folder"
    Add-Result (Test-Throws { Move-TestTask $id "HANDED_OFF" } "G2") "NEG: PREPARED -> HANDED_OFF without G2 refused"
    [void](Set-TestGate $id "G2" "APPROVED" "provider Claude_Manual, data PROJECT, manifest M001")
    [System.IO.File]::WriteAllText((Join-Path $Proj "src/inventory.gd"), "extends Node`nfunc add_item(): print(1)`n", $utf8)
    Add-Result (Test-Throws { Move-TestTask $id "HANDED_OFF" } "Context changed") "NEG: context file changed after the manifest -> handoff refused"
    $m2 = Build-TestManifest $id
    Add-Result ($m2.Manifest -eq "M002.json" -and (Test-Path -LiteralPath (Join-Path $Scr ("03_Task_Manager/" + $id + "/manifests/M001.json")))) "Rebuilt manifest is M002 and M001 is kept (audit trail)"
    Add-Result (Test-Throws { Move-TestTask $id "HANDED_OFF" } "different context") "NEG: G2 bound to the old context is not valid for the new one"
    [void](Set-TestGate $id "G2" "APPROVED" "provider Claude_Manual, manifest M002")
    [void](Move-TestTask $id "HANDED_OFF")
    Add-Result ((Get-State $id) -eq "HANDED_OFF") "PREPARED -> HANDED_OFF after a fresh G2"
    Add-Result (Test-Throws { Move-TestTask $id "IMPORTED" } "G3") "NEG: HANDED_OFF -> IMPORTED without G3 refused"
    [void](Set-TestGate $id "G3" "APPROVED" "artifact: result.md sha 1234")
    [void](Move-TestTask $id "IMPORTED")
    Add-Result (Test-Throws { Move-TestTask $id "VALIDATED" } "ValidationRef") "NEG: IMPORTED -> VALIDATED without validation reference refused"
    [void](Move-TestTask $id "VALIDATED" -Validation "validation-report-1")
    [void](Move-TestTask $id "REVIEW_REQUIRED")
    Add-Result ((Get-State $id) -eq "REVIEW_REQUIRED") "IMPORTED -> VALIDATED -> REVIEW_REQUIRED"
    [void](Set-TestGate $id "G4" "APPROVED" "review of diff D1")
    Add-Result (Test-Throws { Move-TestTask $id "APPROVED_FOR_TEST" } "G5") "NEG: review approval alone does not allow tests (G4 != G5)"
    [void](Set-TestGate $id "G5" "APPROVED" "test plan TP1")
    [void](Move-TestTask $id "APPROVED_FOR_TEST")
    Add-Result ((Get-State $id) -eq "APPROVED_FOR_TEST") "G4 + G5 -> APPROVED_FOR_TEST"
    [void](Set-TestGate $id "G6" "APPROVED" "criteria 1 PASS")
    Add-Result (Test-Throws { Move-TestTask $id "VERIFIED" } "EvidenceRef") "NEG: VERIFIED without evidence refused"
    Add-Result (Test-Throws { Move-TestTask $id "VERIFIED" -Evidence "../../outside.txt" } "traversal") "NEG: evidence path with .. refused"
    Add-Result (Test-Throws { Move-TestTask $id "VERIFIED" -Evidence "missing.txt" } "not found") "NEG: evidence file that does not exist refused"
    $evDir = Join-Path $Scr ("06_Test_Evidence/" + $id)
    New-Item -ItemType Directory -Path $evDir -Force | Out-Null
    [System.IO.File]::WriteAllText((Join-Path $evDir "run1.txt"), "exit 0", $utf8)
    [void](Move-TestTask $id "VERIFIED" -Evidence ($id + "/run1.txt"))
    $tv = Read-GdafTask $Scr $id
    Add-Result (($tv.state -eq "VERIFIED") -and (@($tv.test_evidence).Count -eq 1) -and (([string]$tv.test_evidence[0].sha256).Length -eq 64)) "VERIFIED with evidence file and SHA-256 recorded"
    Add-Result (Test-Throws { Move-TestTask $id "INTEGRATED" -Change "abc1234" } "G7") "NEG: VERIFIED -> INTEGRATED without G7 refused"
    [void](Set-TestGate $id "G7" "APPROVED" "main branch, rollback plan R1")
    Add-Result (Test-Throws { Move-TestTask $id "INTEGRATED" -Change "not a hash" } "ChangeRef") "NEG: INTEGRATED without a valid commit/PR reference refused"
    [void](Move-TestTask $id "INTEGRATED" -Change "abc1234")
    Add-Result ((Get-State $id) -eq "INTEGRATED") "VERIFIED -> INTEGRATED with change reference"
    Add-Result (Test-Throws { Move-TestTask $id "CANCELLED" -Reason "x" -Human } "final") "NEG: INTEGRATED is a final state"
    Add-Result (Test-Throws { Close-GdafTask -GdafRoot $Scr -TaskId $id -Actor "tester" } "G8") "NEG: close without G8 refused"
    [void](Set-TestGate $id "G8" "APPROVED" "closure record")
    [void](Close-GdafTask -GdafRoot $Scr -TaskId $id -Actor "tester")
    $tc = Read-GdafTask $Scr $id
    Add-Result (($tc.closed -eq $true) -and ($tc.state -eq "INTEGRATED")) "G8 -> TASK_CLOSED (state unchanged)"
    Add-Result (Test-Throws { Close-GdafTask -GdafRoot $Scr -TaskId $id -Actor "tester" } "already closed") "NEG: closing twice refused"
    Add-Result (Test-Throws { Set-TestGate $id "G8" } "closed") "NEG: closed task accepts no more decisions"
    $au = Test-GdafAudit $Scr $id
    Add-Result $au.Ok ("Audit chain valid after the full lifecycle (" + $au.Events + " events)")

    # ---------------------------------------------------------------- 2.3 loops, rejection, human-only
    Write-Host ""
    Write-Host "  2.3 Revision loop, rejection, block/cancel" -ForegroundColor Cyan
    $r = New-TestTask -Title "Revision loop"
    $rid = $r.id
    [void](Set-TestGate $rid "G1"); [void](Move-TestTask $rid "APPROVED"); [void](Build-TestManifest $rid); [void](Move-TestTask $rid "PREPARED")
    [void](Set-TestGate $rid "G2"); [void](Move-TestTask $rid "HANDED_OFF"); [void](Set-TestGate $rid "G3"); [void](Move-TestTask $rid "IMPORTED")
    [void](Move-TestTask $rid "VALIDATED" -Validation "v1"); [void](Move-TestTask $rid "REVIEW_REQUIRED")
    [void](Set-TestGate $rid "G4" "REVISION_REQUIRED" "findings F1")
    [void](Move-TestTask $rid "REVISION_REQUIRED" -Reason "fix F1")
    Add-Result ((Get-State $rid) -eq "REVISION_REQUIRED") "G4 REVISION_REQUIRED -> REVISION_REQUIRED (findings kept)"
    Add-Result (Test-Throws { Move-TestTask $rid "PREPARED" } "G1") "NEG: REVISION_REQUIRED -> PREPARED without a new G1 refused"
    [void](Set-TestGate $rid "G1" "APPROVED" "revision scope")
    Add-Result (Test-Throws { Move-TestTask $rid "PREPARED" } "older than the current state") "NEG: revision without a rebuilt manifest refused (stale context)"
    [void](Build-TestManifest $rid)
    [void](Move-TestTask $rid "PREPARED")
    Add-Result ((Get-State $rid) -eq "PREPARED") "Revision approved, manifest rebuilt, back to PREPARED"

    $j = New-TestTask -Title "Reject"
    [void](Set-TestGate $j.id "G1" "REJECTED" "out of scope")
    Add-Result (Test-Throws { Move-TestTask $j.id "APPROVED" } "needs APPROVED") "NEG: a REJECTED G1 cannot approve"
    [void](Move-TestTask $j.id "REJECTED" -Reason "out of scope")
    [void](Move-TestTask $j.id "REVISION_REQUIRED" -Reason "requester wants rework")
    Add-Result ((Get-State $j.id) -eq "REVISION_REQUIRED") "PROPOSED -> REJECTED -> REVISION_REQUIRED"

    $b = New-TestTask -Title "Block"
    [void](Set-TestGate $b.id "G1" "APPROVED" "scope")
    Add-Result (Test-Throws { Move-TestTask $b.id "BLOCKED" -Reason "waiting" } "human decisions") "NEG: BLOCKED without human confirmation refused"
    [void](Move-TestTask $b.id "BLOCKED" -Reason "waiting for design" -Human)
    $tb = Read-GdafTask $Scr $b.id
    Add-Result (($tb.state -eq "BLOCKED") -and ($tb.blocked_from -eq "PROPOSED")) "Human BLOCKED remembers the previous state"
    Add-Result (@($tb.approvals)[0].outcome -eq "EXPIRED") "Open approval EXPIRES when the state changes (no carry-over)"
    Add-Result (Test-Throws { Move-TestTask $b.id "APPROVED" -Human } "only to PROPOSED") "NEG: BLOCKED can only return to the previous state"
    [void](Move-TestTask $b.id "PROPOSED" -Reason "design ready" -Human)
    Add-Result (Test-Throws { Move-TestTask $b.id "APPROVED" } "no open decision") "NEG: expired G1 cannot be reused after unblock"
    [void](Move-TestTask $b.id "CANCELLED" -Reason "dropped" -Human)
    Add-Result ((Get-State $b.id) -eq "CANCELLED") "Human CANCELLED"

    $c = New-TestTask -Title "Confidential" -Data "CONFIDENTIAL" -Provider "Claude_Manual"
    [void](Set-TestGate $c.id "G1"); [void](Move-TestTask $c.id "APPROVED"); [void](Build-TestManifest $c.id); [void](Move-TestTask $c.id "PREPARED"); [void](Set-TestGate $c.id "G2")
    Add-Result (Test-Throws { Move-TestTask $c.id "HANDED_OFF" } "CONFIDENTIAL") "NEG: CONFIDENTIAL data to an external provider refused (GOV-004)"
    $n = New-TestTask -Title "No provider" -Provider "None"
    [void](Set-TestGate $n.id "G1"); [void](Move-TestTask $n.id "APPROVED"); [void](Build-TestManifest $n.id); [void](Move-TestTask $n.id "PREPARED"); [void](Set-TestGate $n.id "G2")
    Add-Result (Test-Throws { Move-TestTask $n.id "HANDED_OFF" } "Provider None") "NEG: handoff with Provider None refused"

    # ---------------------------------------------------------------- 2.4 manifest rules
    Write-Host ""
    Write-Host "  2.4 Context manifest rules" -ForegroundColor Cyan
    $mt = New-TestTask -Title "Manifest rules" -Refs @("src", "docs", "keys", "config", "assets", ".env")
    [void](Set-TestGate $mt.id "G1"); [void](Move-TestTask $mt.id "APPROVED")
    $mr = New-GdafManifest -GdafRoot $Scr -TaskId $mt.id -ProjectRoot $Proj -Paths @("src", "docs", "keys", "config", "assets", ".env", ".git", "node_modules") -ExpectedTarget "" -Actor "tester"
    $incl = @((Read-GdafManifest $Scr $mt.id $mr.Manifest).files | ForEach-Object { $_.path })
    $excl = @((Read-GdafManifest $Scr $mt.id $mr.Manifest).excluded)
    $exPaths = @($excl | ForEach-Object { $_.path })
    Add-Result (($incl -contains "src/inventory.gd") -and ($incl -contains "docs/design.md")) "Normal source and design files are included"
    Add-Result ($exPaths -contains ".env") "Excluded: .env"
    Add-Result ($exPaths -contains "keys/server.pem") "Excluded: private key file (.pem)"
    Add-Result ($exPaths -contains "config/api_token.txt") "Excluded: file name containing 'token'"
    Add-Result (@($excl | Where-Object { $_.path -eq "src/leak.gd" -and $_.reason -like "SECRET_SUSPECTED*" }).Count -eq 1) "Excluded: file whose content looks like an access key"
    Add-Result (@($excl | Where-Object { $_.path -eq "docs/notes.txt" -and $_.reason -like "SECRET_SUSPECTED*" }).Count -eq 1) "Excluded: file with a 'password = value' line"
    Add-Result (@($excl | Where-Object { $_.path -eq "assets/logo.bin" -and $_.reason -like "binary*" }).Count -eq 1) "Excluded: binary file (needs asset review)"
    Add-Result (@($excl | Where-Object { $_.path -eq "docs/big.txt" -and $_.reason -like "larger than*" }).Count -eq 1) "Excluded: file over the size limit"
    Add-Result (($exPaths -contains ".git/") -and ($exPaths -contains "node_modules/")) "Excluded: .git and node_modules folders"
    Add-Result ($mr.Status -eq "NEEDS_REVIEW" -and $mr.SecretSuspected -eq 2) "Manifest flagged NEEDS_REVIEW when secrets are suspected"
    $leakFound = @(Get-ChildItem -LiteralPath (Join-Path $Scr "03_Task_Manager") -Recurse -File | Where-Object { (Read-GdafTextFile $_.FullName).Contains("ABCDEFGHIJKLMNOP") -or (Read-GdafTextFile $_.FullName).Contains("Sup3rS3cretValue99") })
    Add-Result ($leakFound.Count -eq 0) "Secret values never appear in task, manifest or audit files"
    $ev = @(Read-GdafEvents $Scr $mt.id | Where-Object { $_.event -eq "SECRET_SUSPECTED" })
    Add-Result ($ev.Count -eq 1) "SECRET_SUSPECTED recorded in the audit log (paths only)"
    $mr2 = New-GdafManifest -GdafRoot $Scr -TaskId $mt.id -ProjectRoot $Proj -Paths @("src", "docs", "keys", "config", "assets", ".env", ".git", "node_modules") -ExpectedTarget "" -Actor "tester"
    Add-Result ($mr2.ContextHash -eq $mr.ContextHash) "Same files -> same context hash (deterministic)"
    Add-Result (Test-Throws { New-GdafManifest -GdafRoot $Scr -TaskId $mt.id -ProjectRoot $Proj -Paths @("../outside.txt") -Actor "tester" } "traversal") "NEG: path traversal (..) rejects the manifest"
    Add-Result (@(Read-GdafEvents $Scr $mt.id | Where-Object { $_.event -eq "PATH_VIOLATION" }).Count -eq 1) "Path violation recorded in the audit log (CC-003)"
    Add-Result (Test-Throws { New-GdafManifest -GdafRoot $Scr -TaskId $mt.id -ProjectRoot $Proj -Paths @((Join-Path $Scr "03_Task_Manager")) -Actor "tester" } "absolute|drive|UNC") "NEG: absolute path rejected (Windows reports drive-letter path)"
    Add-Result (Test-Throws { New-GdafManifest -GdafRoot $Scr -TaskId $mt.id -ProjectRoot $Proj -Paths @("src/missing.gd") -Actor "tester" } "does not exist") "NEG: missing file rejected"
    $linkOk = $false
    try {
        New-Item -ItemType SymbolicLink -Path (Join-Path $Proj "linkdir") -Target (Join-Path $Scr "03_Task_Manager") -ErrorAction Stop | Out-Null
        $linkOk = $true
    } catch { $linkOk = $false }
    if ($linkOk) {
        Add-Result (Test-Throws { New-GdafManifest -GdafRoot $Scr -TaskId $mt.id -ProjectRoot $Proj -Paths @("linkdir") -Actor "tester" } "symlink") "NEG: path through a symlink rejected"
    } else { Add-Skip "Symlink test (creating symlinks needs Developer Mode or Administrator)" }
    $stateOnly = New-TestTask -Title "Wrong state manifest"
    Add-Result (Test-Throws { Build-TestManifest $stateOnly.id } "can be built in") "NEG: manifest cannot be built while PROPOSED"

    # ---------------------------------------------------------------- 2.5 pause / resume
    Write-Host ""
    Write-Host "  2.5 Pause and resume" -ForegroundColor Cyan
    $pz = New-TestTask -Title "Pause me"
    [void](Set-TestGate $pz.id "G1"); [void](Move-TestTask $pz.id "APPROVED"); [void](Build-TestManifest $pz.id)
    Add-Result (Test-Throws { Set-GdafTaskPause -GdafRoot $Scr -TaskId $pz.id -Action "Pause" -Actor "tester" -Reason "limit" } "ResumeCondition") "NEG: pause without a resume condition refused"
    [void](Set-GdafTaskPause -GdafRoot $Scr -TaskId $pz.id -Action "Pause" -Actor "tester" -Reason "Claude Free limit reached" -ResumeCondition "limit resets tomorrow")
    Add-Result ((Read-GdafTask $Scr $pz.id).pause.active -eq $true) "Task paused with reason and resume condition"
    Add-Result (Test-Throws { Move-TestTask $pz.id "PREPARED" } "paused") "NEG: a paused task cannot change state"
    Add-Result (Test-Throws { Set-TestGate $pz.id "G2" } "paused") "NEG: a paused task accepts no gate decisions"
    Add-Result (Test-Throws { Set-GdafTaskPause -GdafRoot $Scr -TaskId $pz.id -Action "Resume" -Actor "tester" } "ResumeNotes") "NEG: resume without notes refused"
    [System.IO.File]::WriteAllText((Join-Path $Scr "00_Governance/policy.md"), "policy v2", $utf8)
    Add-Result (Test-Throws { Set-GdafTaskPause -GdafRoot $Scr -TaskId $pz.id -Action "Resume" -Actor "tester" -ResumeNotes "checked" } "Governance documents changed") "NEG: resume refused when governance changed while paused"
    [System.IO.File]::WriteAllText((Join-Path $Proj "docs/design.md"), "# Design changed`n", $utf8)
    Add-Result (Test-Throws { Set-GdafTaskPause -GdafRoot $Scr -TaskId $pz.id -Action "Resume" -Actor "tester" -ResumeNotes "checked" -AcknowledgePolicyChange } "Context files changed") "NEG: resume refused when context files changed while paused"
    [void](Set-GdafTaskPause -GdafRoot $Scr -TaskId $pz.id -Action "Resume" -Actor "tester" -ResumeNotes "reviewed policy and context diff" -AcknowledgePolicyChange -AcknowledgeContextChange)
    Add-Result ((Read-GdafTask $Scr $pz.id).pause.active -eq $false) "Resume succeeds after the changes are acknowledged"

    # ---------------------------------------------------------------- 2.6 audit integrity
    Write-Host ""
    Write-Host "  2.6 Audit integrity (tamper evidence)" -ForegroundColor Cyan
    Add-Result (Test-Throws { Write-GdafEvent -GdafRoot $Scr -Task (Read-GdafTask $Scr $pz.id) -EventName "NOTE" -Actor "x" -Detail ("token = " + "abcdefghijklmnop1234") } "credential") "NEG: a credential cannot be written to the audit log"
    $tt = New-TestTask -Title "Tamper"
    [void](Set-TestGate $tt.id "G1"); [void](Move-TestTask $tt.id "APPROVED")
    Add-Result ((Test-GdafAudit $Scr $tt.id).Ok) "Audit valid before tampering"
    $ap = Join-Path $Scr ("03_Task_Manager/" + $tt.id + "/audit.jsonl")
    $orig = [System.IO.File]::ReadAllText($ap, $utf8)
    [System.IO.File]::WriteAllText($ap, ($orig -replace "G1", "GX"), $utf8)
    Add-Result (-not (Test-GdafAudit $Scr $tt.id).Ok) "NEG: editing an audit event is detected (hash mismatch)"
    [System.IO.File]::WriteAllText($ap, $orig, $utf8)
    $lines = [System.IO.File]::ReadAllLines($ap, $utf8)
    [System.IO.File]::WriteAllText($ap, (($lines[0..($lines.Count - 2)]) -join "`n") + "`n", $utf8)
    Add-Result (-not (Test-GdafAudit $Scr $tt.id).Ok) "NEG: deleting the last audit event is detected (audit_head)"
    [System.IO.File]::WriteAllText($ap, $orig, $utf8)
    $tp = Join-Path $Scr ("03_Task_Manager/" + $tt.id + "/task.json")
    $tj = [System.IO.File]::ReadAllText($tp, $utf8)
    [System.IO.File]::WriteAllText($tp, ($tj -replace '"state":\s*"APPROVED"', '"state": "VERIFIED"'), $utf8)
    Add-Result (-not (Test-GdafAudit $Scr $tt.id).Ok) "NEG: hand-editing the task state is detected (state replay)"
    [System.IO.File]::WriteAllText($tp, $tj, $utf8)
    Add-Result ((Test-GdafAudit $Scr $tt.id).Ok) "Audit valid again after restoring the files"

    # ---------------------------------------------------------------- 2.7 command-line wrappers
    Write-Host ""
    Write-Host "  2.7 Command-line scripts" -ForegroundColor Cyan
    $exe = (Get-Process -Id $PID).Path
    $newOut = & $exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "New-GDAFTask.ps1") -Title "CLI task" -Objective "obj" -TaskType PLANNING -Agent "Project Planner" -ScopeIn "scope" -AcceptanceCriteria "ok" -GdafRoot $Scr 2>&1
    Add-Result ($LASTEXITCODE -eq 0) "New-GDAFTask.ps1 runs and exits 0"
    $cliId = ""
    foreach ($line in @($newOut)) { $m = [regex]::Match([string]$line, 'GDAF-\d{8}-\d{4}'); if ($m.Success) { $cliId = $m.Value; break } }
    Add-Result ($cliId -ne "") "New-GDAFTask.ps1 prints the new Task ID"
    $gateOut = "" | & $exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "Set-GDAFTaskGate.ps1") -TaskId $cliId -Gate G1 -Decision APPROVED -Approver "Test Owner" -ScopeRef "x" -GdafRoot $Scr 2>&1
    Add-Result ($LASTEXITCODE -eq 1) "NEG: Set-GDAFTaskGate.ps1 refuses redirected input (no scripted approvals)"
    Add-Result ((Read-GdafTask $Scr $cliId).approvals.Count -eq 0) "NEG: nothing was recorded by the refused approval"
    $null = & $exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "Get-GDAFTask.ps1") -Verify -GdafRoot $Scr 2>&1
    Add-Result ($LASTEXITCODE -eq 0 -or $LASTEXITCODE -eq 1) "Get-GDAFTask.ps1 -Verify runs"
    $null = & $exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "Get-GDAFTask.ps1") -Queue -GdafRoot $Scr 2>&1
    Add-Result ($LASTEXITCODE -eq 0) "Get-GDAFTask.ps1 -Queue lists open tasks"
    $null = & $exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "Set-GDAFTaskState.ps1") -TaskId $cliId -To VERIFIED -GdafRoot $Scr 2>&1
    Add-Result ($LASTEXITCODE -eq 1) "NEG: Set-GDAFTaskState.ps1 exits 1 on an illegal transition"
}
finally {
    if (-not $KeepScratch) {
        $tmpRoot = [System.IO.Path]::GetTempPath()
        if ($Scr -and $Scr.StartsWith($tmpRoot, [System.StringComparison]::OrdinalIgnoreCase) -and ($Scr -like "*GDAF_P2_TEST_*") -and (Test-Path -LiteralPath $Scr)) {
            Remove-Item -LiteralPath $Scr -Recurse -Force -ErrorAction SilentlyContinue
        }
    } else { Write-Host "Scratch kept at: $Scr" }
}

# ======================================================================== result
Write-Host ""
$summary = "P2 task pipeline: " + $script:Total + " checks, " + $script:Failed + " failed, " + $script:Skipped + " skipped"
if ($script:Failed -eq 0) {
    Write-Host "[RESULT] PASS ($summary)" -ForegroundColor Green
    Write-Host "Technical PASS is not human approval. The Human Project Owner decides in the P2 task record."
    exit 0
}
Write-Host "[RESULT] FAIL ($summary)" -ForegroundColor Red
exit 1
