<#
.SYNOPSIS
  GDAF P1.5 - Governance Validation (READ-ONLY).
.DESCRIPTION
  1. Runs the existing Test-P1.1 .. Test-P1.4 scripts and collects their exit codes.
  2. Cross-checks the 12 governance documents: metadata, references, review records,
     task state machine, approval gates, prohibited-action consistency.
  The script never modifies any file. Technical PASS is not human approval.
  Compatible with Windows PowerShell 5.1 (ASCII-only source).
.PARAMETER GdafRoot
  Root folder of GDAF. Default C:\GDAF
.PARAMETER SkipChildTests
  Do not run Test-P1.1 .. Test-P1.4 (cross-checks only).
.PARAMETER ShowChildOutput
  Show the full output of the child scripts.
#>
param(
    [string]$GdafRoot = "C:\GDAF",
    [switch]$SkipChildTests,
    [switch]$ShowChildOutput
)

$ErrorActionPreference = "Stop"
$script:Total = 0
$script:Failed = 0
$script:Warned = 0
$script:Undecided = 0

function Add-Result {
    param([bool]$Ok, [string]$Message)
    $script:Total++
    if ($Ok) { Write-Host "[PASS] $Message" -ForegroundColor Green }
    else { Write-Host "[FAIL] $Message" -ForegroundColor Red; $script:Failed++ }
}
function Add-Warn {
    param([string]$Message)
    $script:Warned++
    Write-Host "[WARN] $Message" -ForegroundColor Yellow
}
function Get-DocPath {
    param([string]$Folder, [string]$Name)
    $a = Join-Path $GdafRoot "00_Governance"
    $b = Join-Path $a $Folder
    return (Join-Path $b $Name)
}
function Read-Doc {
    param([string]$Path)
    return (Get-Content -LiteralPath $Path -Raw -Encoding UTF8)
}
function Get-Field {
    param([string]$Text, [string[]]$Names)
    # Returns the EARLIEST occurrence in the file (document header), in table or bullet format.
    $bestIdx = [int]::MaxValue
    $best = $null
    foreach ($n in $Names) {
        $m = [regex]::Match($Text, '(?m)^\|\s*' + [regex]::Escape($n) + '\s*\|\s*([^|\r\n]+?)\s*\|\s*$')
        if ($m.Success -and ($m.Index -lt $bestIdx)) { $bestIdx = $m.Index; $best = $m.Groups[1].Value }
        $m = [regex]::Match($Text, '(?m)^-\s*' + [regex]::Escape($n) + ':\s*(.+?)\s*$')
        if ($m.Success -and ($m.Index -lt $bestIdx)) { $bestIdx = $m.Index; $best = $m.Groups[1].Value }
    }
    return $best
}
function Get-Section {
    param([string]$Text, [string]$StartPattern, [string]$EndPattern)
    $opt = [System.Text.RegularExpressions.RegexOptions]::Singleline
    $m = [regex]::Match($Text, $StartPattern + '(.*?)(?=' + $EndPattern + '|\z)', $opt)
    if ($m.Success) { return $m.Groups[1].Value }
    return ""
}

# ---------------------------------------------------------------- configuration
$validStatus = @("DRAFT", "REVIEW_REQUIRED", "APPROVED", "SUPERSEDED", "ARCHIVED", "TEMPLATE")
$docs = @(
    @{ Id = "GDAF-GOV-001"; Folder = "P1.1_Framework_Governance"; File = "01_Framework_Governance.md" },
    @{ Id = "GDAF-GOV-002"; Folder = "P1.2_AI_Governance"; File = "01_AI_Governance_Policy.md" },
    @{ Id = "GDAF-GOV-003"; Folder = "P1.2_AI_Governance"; File = "02_AI_Permission_Matrix.md" },
    @{ Id = "GDAF-GOV-004"; Folder = "P1.2_AI_Governance"; File = "03_AI_Data_and_Security_Rules.md" },
    @{ Id = "GDAF-WF-001"; Folder = "P1.3_Development_Workflow"; File = "01_Development_Lifecycle.md" },
    @{ Id = "GDAF-WF-002"; Folder = "P1.3_Development_Workflow"; File = "02_Task_Lifecycle.md" },
    @{ Id = "GDAF-WF-003"; Folder = "P1.3_Development_Workflow"; File = "03_Workflow_Execution_Rules.md" },
    @{ Id = "GDAF-WF-004"; Folder = "P1.3_Development_Workflow"; File = "04_Task_Approval_Gates.md" },
    @{ Id = "GDAF-CC-001"; Folder = "P1.4_Code_Change_Control"; File = "01_Code_Change_Control_Policy.md" },
    @{ Id = "GDAF-CC-002"; Folder = "P1.4_Code_Change_Control"; File = "02_Change_Request_and_Approval.md" },
    @{ Id = "GDAF-CC-003"; Folder = "P1.4_Code_Change_Control"; File = "03_Diff_Manifest_and_Review.md" },
    @{ Id = "GDAF-CC-004"; Folder = "P1.4_Code_Change_Control"; File = "04_Integration_Rollback_and_Versioning.md" }
)
$records = @(
    @{ Phase = "P1.1"; Folder = "P1.1_Framework_Governance"; File = "02_P1.1_Review_Record.md"; RecordId = "GDAF-REV-P1.1-001"; Ids = @("GDAF-GOV-001") },
    @{ Phase = "P1.2"; Folder = "P1.2_AI_Governance"; File = "04_P1.2_Review_Record.md"; RecordId = "GDAF-REV-P1.2-001"; Ids = @("GDAF-GOV-002", "GDAF-GOV-003", "GDAF-GOV-004") },
    @{ Phase = "P1.3"; Folder = "P1.3_Development_Workflow"; File = "05_P1.3_Review_Record.md"; RecordId = "GDAF-REV-P1.3-001"; Ids = @("GDAF-WF-001", "GDAF-WF-002", "GDAF-WF-003", "GDAF-WF-004") },
    @{ Phase = "P1.4"; Folder = "P1.4_Code_Change_Control"; File = "05_P1.4_Review_Record.md"; RecordId = "GDAF-REV-P1.4-001"; Ids = @("GDAF-CC-001", "GDAF-CC-002", "GDAF-CC-003", "GDAF-CC-004") }
)
$children = @("Test-P1.1-Governance.ps1", "Test-P1.2-AIGovernance.ps1", "Test-P1.3-DevelopmentWorkflow.ps1", "Test-P1.4-CodeChangeControl.ps1")
$ids = @($docs | ForEach-Object { $_.Id })

Write-Host "GDAF P1.5 Governance validation" -ForegroundColor Cyan
Write-Host "Root: $GdafRoot"

# ---------------------------------------------------------------- 1. child tests
Write-Host ""
Write-Host "--- 1. Existing P1.1-P1.4 technical tests" -ForegroundColor Cyan
foreach ($c in $children) {
    if ($SkipChildTests) { Write-Host "[SKIP] $c"; continue }
    $p = Join-Path (Join-Path $GdafRoot "scripts") $c
    if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { Add-Result $false "Script missing: $p"; continue }
    $code = 1
    try {
        $global:LASTEXITCODE = 0
        if ($ShowChildOutput) { & $p -GdafRoot $GdafRoot } else { & $p -GdafRoot $GdafRoot 6>$null }
        $code = $global:LASTEXITCODE
    } catch { $code = 1 }
    Add-Result ($code -eq 0) "$c exit code $code"
}

# ---------------------------------------------------------------- 2. load documents
Write-Host ""
Write-Host "--- 2. Document files" -ForegroundColor Cyan
$text = @{}
$missing = $false
foreach ($d in $docs) {
    $p = Get-DocPath $d.Folder $d.File
    if (Test-Path -LiteralPath $p -PathType Leaf) { $text[$d.Id] = Read-Doc $p }
    else { Add-Result $false "Missing document: $p"; $missing = $true }
}
$recText = @{}
foreach ($r in $records) {
    $p = Get-DocPath $r.Folder $r.File
    if (Test-Path -LiteralPath $p -PathType Leaf) { $recText[$r.Phase] = Read-Doc $p }
    else { Add-Result $false "Missing review record: $p"; $missing = $true }
}
if ($missing) {
    Write-Host "[RESULT] P1.5 governance validation: FAIL (files missing, cross-checks skipped)" -ForegroundColor Red
    exit 1
}
Add-Result $true ("All " + $docs.Count + " governance documents and " + $records.Count + " review records found")

# ---------------------------------------------------------------- 3. metadata
Write-Host ""
Write-Host "--- 3. Metadata (GDAF-GOV-001 section 6)" -ForegroundColor Cyan
$ver = @{}
$status = @{}
foreach ($d in $docs) {
    $t = $text[$d.Id]
    $problems = @()
    $id = Get-Field $t @("Document ID")
    $v = Get-Field $t @("Version")
    $st = Get-Field $t @("Status")
    $ow = Get-Field $t @("Owner")
    $dt = Get-Field $t @("Date", "Last updated")
    $dep = Get-Field $t @("Depends on")
    if ($id -cne $d.Id) { $problems += "Document ID is '$id', expected '$($d.Id)'" }
    if (-not $v -or $v -notmatch '^\d+\.\d+\.\d+$') { $problems += "Version missing or invalid" }
    if (-not $st -or ($validStatus -cnotcontains $st)) { $problems += "Status '$st' is not a valid document status" }
    if (-not $ow) { $problems += "Owner missing" }
    if (-not $dt -or $dt -notmatch '^\d{4}-\d{2}-\d{2}$') { $problems += "Date missing or not YYYY-MM-DD" }
    if (-not $dep) { $problems += "Depends on missing" }
    if ($t -notmatch 'Version history|L\u1ECBch s\u1EED phi\u00EAn b\u1EA3n') { $problems += "Version history section missing" }
    elseif ($v -and ($t -notmatch ('(?m)^\|\s*' + [regex]::Escape($v) + '\s*\|\s*\d{4}-\d{2}-\d{2}\s*\|'))) { $problems += "Version history has no row for $v" }
    $ver[$d.Id] = $v
    $status[$d.Id] = $st
    $msg = "$($d.Id) metadata (v$v, $st)"
    if ($problems.Count -gt 0) { $msg = $msg + ": " + ($problems -join "; ") }
    Add-Result ($problems.Count -eq 0) $msg
}

# ---------------------------------------------------------------- 4. references
Write-Host ""
Write-Host "--- 4. References and dependencies" -ForegroundColor Cyan
foreach ($d in $docs) {
    $t = $text[$d.Id]
    $problems = @()
    foreach ($m in [regex]::Matches($t, 'GDAF-(?:GOV|WF|CC)-\d{3}')) {
        if ($ids -cnotcontains $m.Value) { $problems += "unknown ID $($m.Value)" }
    }
    $dep = Get-Field $t @("Depends on")
    if ($dep) {
        foreach ($m in [regex]::Matches($dep, '(GDAF-(?:GOV|WF|CC)-\d{3})(?:\s+v(\d+\.\d+\.\d+))?')) {
            $target = $m.Groups[1].Value
            if ($target -ceq $d.Id) { $problems += "depends on itself" }
            elseif ($ids -cnotcontains $target) { $problems += "dependency $target does not exist" }
            elseif ($m.Groups[2].Success -and ($m.Groups[2].Value -ne $ver[$target])) {
                $problems += "dependency $target pinned to v$($m.Groups[2].Value) but current is v$($ver[$target])"
            }
        }
    }
    $msg = "$($d.Id) references"
    if ($problems.Count -gt 0) { $msg = $msg + ": " + (($problems | Select-Object -Unique) -join "; ") }
    Add-Result ($problems.Count -eq 0) $msg
}

# ---------------------------------------------------------------- 5. review records
Write-Host ""
Write-Host "--- 5. Review records" -ForegroundColor Cyan
foreach ($r in $records) {
    $t = $recText[$r.Phase]
    $problems = @()
    $rid = Get-Field $t @("Record ID")
    if ($rid -cne $r.RecordId) { $problems += "Record ID is '$rid', expected '$($r.RecordId)'" }
    if (-not (Get-Field $t @("Record version"))) { $problems += "Record version missing" }
    $line = Get-Field $t @("Documents under review", "Documents")
    if (-not $line) { $problems += "Documents under review line missing" }
    else {
        foreach ($id in $r.Ids) {
            if ($line -notmatch [regex]::Escape($id)) { $problems += "$id not listed" }
            elseif ($line -notmatch [regex]::Escape("v" + $ver[$id])) { $problems += "$id current version v$($ver[$id]) not referenced" }
        }
    }
    $msg = "$($r.Phase) review record"
    if ($problems.Count -gt 0) { $msg = $msg + ": " + ($problems -join "; ") }
    Add-Result ($problems.Count -eq 0) $msg

    $dm = [regex]::Match($t, '(?m)^-?\s*Decision:\s*(\S+)')
    $decision = "UNKNOWN"
    if ($dm.Success) { $decision = $dm.Groups[1].Value }
    $approvedDocs = @($r.Ids | Where-Object { $status[$_] -ceq "APPROVED" })
    $humanApproved = ($decision -ceq "APPROVED") -or ($decision -ceq "APPROVED_WITH_CONDITIONS")
    if (-not $humanApproved) { $script:Undecided++ }
    if ($approvedDocs.Count -gt 0) {
        Add-Result $humanApproved ("$($r.Phase): documents with Status APPROVED require a recorded human Decision (found: $decision)")
    }
    elseif ($humanApproved) {
        Add-Warn "$($r.Phase): Decision is $decision but document Status is not APPROVED yet - update Status and Version history"
    }
    else {
        Write-Host "[INFO] $($r.Phase): Decision = $decision (human review pending)"
    }
}

# ---------------------------------------------------------------- 6. state machine
Write-Host ""
Write-Host "--- 6. Task state machine (GDAF-WF-002)" -ForegroundColor Cyan
$wf2 = $text["GDAF-WF-002"]
$arrow = '\u2192'
$expected = @("PROPOSED", "APPROVED", "PREPARED", "HANDED_OFF", "IMPORTED", "VALIDATED", "REVIEW_REQUIRED", "APPROVED_FOR_TEST", "VERIFIED", "INTEGRATED")
$cm = [regex]::Match($wf2, '`(PROPOSED(?:\s*' + $arrow + '\s*[A-Z_]+)+)`')
if ($cm.Success) {
    $chain = [regex]::Split($cm.Groups[1].Value, '\s*' + $arrow + '\s*')
    Add-Result (($chain -join ",") -ceq ($expected -join ",")) "Primary lifecycle chain has the 10 agreed states in order"
} else { Add-Result $false "Primary lifecycle chain not found" }

$edges = New-Object System.Collections.ArrayList
foreach ($m in [regex]::Matches($wf2, '`([^`]*' + $arrow + '[^`]*)`')) {
    $toks = [regex]::Split($m.Groups[1].Value, '\s*' + $arrow + '\s*')
    for ($i = 0; $i -lt ($toks.Count - 1); $i++) {
        $a = $toks[$i].Trim()
        $b = $toks[$i + 1].Trim()
        if (($a -cmatch '^[A-Z_]+$') -and ($b -cmatch '^[A-Z_]+$')) { [void]$edges.Add($a + ">" + $b) }
    }
}
$from = @{}
$to = @{}
foreach ($e in $edges) { $pp = $e.Split('>'); $from[$pp[0]] = 1; $to[$pp[1]] = 1 }
$nodes = @(@($from.Keys) + @($to.Keys) | Select-Object -Unique)
$terminal = @("INTEGRATED", "CANCELLED")
$initial = @("PROPOSED", "BLOCKED")
$noOut = @($nodes | Where-Object { (-not $from.ContainsKey($_)) -and ($terminal -cnotcontains $_) })
$noIn = @($nodes | Where-Object { (-not $to.ContainsKey($_)) -and ($initial -cnotcontains $_) })
Add-Result ($noOut.Count -eq 0) ("Every non-terminal state has an exit transition" + $(if ($noOut.Count -gt 0) { ": dead ends = " + ($noOut -join ", ") } else { "" }))
Add-Result ($noIn.Count -eq 0) ("Every state except PROPOSED/BLOCKED has an entry transition" + $(if ($noIn.Count -gt 0) { ": unreachable = " + ($noIn -join ", ") } else { "" }))

$tableStates = @([regex]::Matches($wf2, '(?m)^\|\s*([A-Z][A-Z_]{2,})\s*\|') | ForEach-Object { $_.Groups[1].Value } | Select-Object -Unique)
$notInGraph = @($tableStates | Where-Object { $nodes -cnotcontains $_ })
Add-Result ($notInGraph.Count -eq 0) ("States listed in the state table appear in the transition graph" + $(if ($notInGraph.Count -gt 0) { ": missing = " + ($notInGraph -join ", ") } else { "" }))

$needed = @("REVIEW_REQUIRED>REJECTED", "REVIEW_REQUIRED>REVISION_REQUIRED", "IMPORT_REJECTED>REVISION_REQUIRED", "BLOCKED>CANCELLED", "REJECTED>REVISION_REQUIRED", "VALIDATED>FAILED_VALIDATION", "APPROVED_FOR_TEST>FAILED_VERIFICATION", "FAILED_VERIFICATION>FIX_REQUIRED", "FIX_REQUIRED>PREPARED")
$absent = @($needed | Where-Object { $edges -cnotcontains $_ })
Add-Result ($absent.Count -eq 0) ("Required failure/revision transitions are defined" + $(if ($absent.Count -gt 0) { ": missing = " + ($absent -join ", ") } else { "" }))
Add-Result (-not ($edges -ccontains "INTEGRATED>PROPOSED") -and -not $from.ContainsKey("INTEGRATED")) "INTEGRATED is terminal (no outgoing transition)"

# ---------------------------------------------------------------- 7. gates
Write-Host ""
Write-Host "--- 7. Approval gates (GDAF-WF-004, GDAF-CC-001, GDAF-CC-002)" -ForegroundColor Cyan
$wf4 = $text["GDAF-WF-004"]
$cc1 = $text["GDAF-CC-001"]
$cc2 = $text["GDAF-CC-002"]
$gw = @{}
foreach ($m in [regex]::Matches($wf4, '(?m)^\|\s*(G\d)\s+([^|\r\n]+?)\s*\|')) { $gw[$m.Groups[1].Value] = $m.Groups[2].Value }
$gc = @{}
foreach ($m in [regex]::Matches($cc2, '(?m)^\|\s*(G\d)\s+([^|\r\n]+?)\s*\|')) { $gc[$m.Groups[1].Value] = $m.Groups[2].Value }
$allGates = @("G0", "G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8")
$lackWf = @($allGates | Where-Object { -not $gw.ContainsKey($_) })
Add-Result ($lackWf.Count -eq 0) ("WF-004 defines G0-G8" + $(if ($lackWf.Count -gt 0) { ": missing = " + ($lackWf -join ", ") } else { "" }))
$mismatch = @()
foreach ($g in @("G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8")) {
    if (-not $gc.ContainsKey($g)) { $mismatch += "$g absent in CC-002" }
    elseif ($gw.ContainsKey($g) -and ($gw[$g] -cne $gc[$g])) { $mismatch += "$g name differs ('$($gw[$g])' vs '$($gc[$g])')" }
}
Add-Result ($mismatch.Count -eq 0) ("CC-002 approval table matches WF-004 gate names G1-G8" + $(if ($mismatch.Count -gt 0) { ": " + ($mismatch -join "; ") } else { "" }))
$mapSec = Get-Section $wf4 '(?m)^## [^\r\n]*Gate \u2194 Task State' '(?m)^## '
$noMap = @($allGates | Where-Object { $mapSec -notmatch ('\|\s*' + $_ + '\s*\|') })
Add-Result ($noMap.Count -eq 0) ("WF-004 Gate <-> Task State mapping covers G0-G8" + $(if ($noMap.Count -gt 0) { ": missing = " + ($noMap -join ", ") } else { "" }))
$noCc1 = @(@("G3", "G4", "G5", "G6", "G7", "G8") | Where-Object { $cc1 -notmatch ('\b' + $_ + '\b') })
Add-Result ($noCc1.Count -eq 0) ("CC-001 change lifecycle references G3-G8" + $(if ($noCc1.Count -gt 0) { ": missing = " + ($noCc1 -join ", ") } else { "" }))

# ---------------------------------------------------------------- 8. prohibited actions
Write-Host ""
Write-Host "--- 8. Prohibited-action consistency (GDAF-GOV-002 section 4 vs GDAF-CC-001 section 5)" -ForegroundColor Cyan
$gov2 = Get-Section $text["GDAF-GOV-002"] '(?m)^## 4\. Prohibited actions' '(?m)^## 5\.'
$cc1s = Get-Section $cc1 '(?m)^## 5\. Prohibited actions' '(?m)^## 6\.'
Add-Result (($gov2.Length -gt 0) -and ($cc1s.Length -gt 0)) "Prohibited-action sections found in GOV-002 and CC-001"
$concepts = @(
    @{ Name = "no self-approval"; Gov = 'self-approv|t\u1EF1 ph\u00EA duy\u1EC7t'; Cc = 'approve or verify its own' },
    @{ Name = "no direct write to main project"; Gov = 'project ch'; Cc = 'write directly to main' },
    @{ Name = "no merge/release"; Gov = 'merge main'; Cc = 'merge/tag/release' },
    @{ Name = "no secrets"; Gov = 'secrets'; Cc = 'include secrets' },
    @{ Name = "no policy/permission change"; Gov = 'policy, permission matrix'; Cc = 'change permissions' },
    @{ Name = "no Claude Free UI automation"; Gov = 'Claude Free'; Cc = 'Claude Free' },
    @{ Name = "no Administrator elevation"; Gov = 'Administrator'; Cc = 'Administrator' },
    @{ Name = "no VERIFIED without evidence"; Gov = 'VERIFIED'; Cc = 'logs/evidence' }
)
foreach ($c in $concepts) {
    $inGov = $gov2 -match $c.Gov
    $inCc = $cc1s -match $c.Cc
    $where = @()
    if (-not $inGov) { $where += "GOV-002 section 4" }
    if (-not $inCc) { $where += "CC-001 section 5" }
    Add-Result ($inGov -and $inCc) ("Prohibition '$($c.Name)'" + $(if ($where.Count -gt 0) { " missing in " + ($where -join " and ") } else { " present in both" }))
}
$grant = @()
foreach ($d in $docs) {
    $en = [regex]::Match($text[$d.Id], '(AI|Agent)[^\r\n.]{0,40}(may|can|is allowed to)[^\r\n.]{0,30}(merge|release|approve)')
    $vi = [regex]::Match($text[$d.Id], '(AI|Agent)[^\r\n.]{0,40}\u0111\u01B0\u1EE3c ph\u00E9p[^\r\n.]{0,30}(merge|release|approve)')
    if ($en.Success) { $grant += "$($d.Id): $($en.Value)" }
    if ($vi.Success) { $grant += "$($d.Id): $($vi.Value)" }
}
Add-Result ($grant.Count -eq 0) ("No sentence grants AI permission to merge, release or approve" + $(if ($grant.Count -gt 0) { ": " + ($grant -join " | ") } else { "" }))

# ---------------------------------------------------------------- result
Write-Host ""
$summary = "($($script:Total) checks, $($script:Failed) failed, $($script:Warned) warnings)"
if ($script:Failed -gt 0) {
    Write-Host "[RESULT] P1.5 governance validation: FAIL $summary" -ForegroundColor Red
    exit 1
}
Write-Host "[RESULT] P1.5 governance validation: PASS $summary" -ForegroundColor Green
if ($script:Undecided -gt 0) {
    Write-Host "Technical PASS is not human approval. $($script:Undecided) review record(s) still have no human Decision."
}
else {
    Write-Host "All P1.1-P1.4 review records contain a human Decision. This script checks structure and consistency only."
}
exit 0
