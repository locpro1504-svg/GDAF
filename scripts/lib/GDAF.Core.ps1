<#
.SYNOPSIS
  GDAF P2 core library (dot-source only, do not run directly).
.DESCRIPTION
  Task record, state machine, approval gates, hash-chained audit log, context manifest.
  Rules implemented: GDAF-GOV-002/003/004, GDAF-WF-001..004, GDAF-CC-001..003.
  Compatible with Windows PowerShell 5.1 (ASCII-only source).
  This library is a PROCESS CONTROL and AUDIT aid. It is not a security boundary:
  a human with file access can still edit files. Git history is the final backstop.
#>

$script:GdafSchemaVersion = "1.0"
$script:GdafZeroHash = ("0" * 64)

# ------------------------------------------------------------------ constants
$script:GdafTaskTypes = @("PLANNING", "CODE", "DEBUG", "DOCUMENTATION", "IMPACT_ANALYSIS")
$script:GdafChangeClasses = @("DOC", "CODE", "CONFIG", "ASSET", "GOV", "RELEASE")
$script:GdafRisks = @("LOW", "MEDIUM", "HIGH", "CRITICAL")
$script:GdafDataClasses = @("PUBLIC", "PROJECT", "CONFIDENTIAL", "SECRET")
$script:GdafProviders = @("Claude_Manual", "Local_AI", "Cloud_API_Optional", "Other_Manual", "None")
$script:GdafPermRank = @{ "P0" = 0; "P1" = 1; "P2" = 2; "P3" = 3 }
# Agent logic -> maximum permission at task level (GDAF-GOV-003 section 2)
$script:GdafAgents = @{
    "Project Planner"      = "P2"
    "Task Analyst"         = "P2"
    "Game Designer"        = "P2"
    "Technical Architect"  = "P2"
    "Gameplay Programmer"  = "P3"
    "Code Reviewer"        = "P2"
    "Test Engineer"        = "P2"
    "Impact Analyst"       = "P2"
    "Orchestrator"         = "P2"
}
$script:GdafStates = @(
    "PROPOSED", "APPROVED", "PREPARED", "HANDED_OFF", "IMPORTED", "VALIDATED", "REVIEW_REQUIRED",
    "APPROVED_FOR_TEST", "VERIFIED", "INTEGRATED", "REJECTED", "REVISION_REQUIRED", "FAILED_VALIDATION",
    "IMPORT_REJECTED", "FAILED_VERIFICATION", "FIX_REQUIRED", "BLOCKED", "CANCELLED"
)
$script:GdafTerminalStates = @("INTEGRATED", "CANCELLED")

# Gate -> task states in which a decision may be recorded (GDAF-WF-004 gate/state mapping)
$script:GdafGateStates = @{
    "G1" = @("PROPOSED", "REVISION_REQUIRED", "FIX_REQUIRED")
    "G2" = @("PREPARED")
    "G3" = @("HANDED_OFF")
    "G4" = @("REVIEW_REQUIRED")
    "G5" = @("REVIEW_REQUIRED")
    "G6" = @("APPROVED_FOR_TEST")
    "G7" = @("VERIFIED")
    "G8" = @("INTEGRATED", "CANCELLED")
}
$script:GdafGateDecisions = @{
    "G1" = @("APPROVED", "REJECTED")
    "G2" = @("APPROVED", "REJECTED")
    "G3" = @("APPROVED", "REJECTED")
    "G4" = @("APPROVED", "REVISION_REQUIRED", "REJECTED")
    "G5" = @("APPROVED", "REJECTED")
    "G6" = @("APPROVED", "FAILED")
    "G7" = @("APPROVED", "REJECTED")
    "G8" = @("APPROVED")
}
$script:GdafGateNames = @{
    "G1" = "Task approval"; "G2" = "Execution authorization"; "G3" = "Import approval"
    "G4" = "Review decision"; "G5" = "Test approval"; "G6" = "Verification decision"
    "G7" = "Integration approval"; "G8" = "Closure"
}

# Transition table (GDAF-WF-002). Gates = "Gn=DECISION" that must be recorded and unused.
# Pre = named preconditions checked by Test-GdafPrecondition.
$script:GdafTransitions = @(
    [pscustomobject]@{ From = "PROPOSED";           To = "APPROVED";            Gates = @("G1=APPROVED");                 Pre = @() },
    [pscustomobject]@{ From = "PROPOSED";           To = "REJECTED";            Gates = @("G1=REJECTED");                 Pre = @("reason") },
    [pscustomobject]@{ From = "APPROVED";           To = "PREPARED";            Gates = @();                              Pre = @("context_ready") },
    [pscustomobject]@{ From = "PREPARED";           To = "HANDED_OFF";          Gates = @("G2=APPROVED");                 Pre = @("handoff_ready") },
    [pscustomobject]@{ From = "HANDED_OFF";         To = "IMPORTED";            Gates = @("G3=APPROVED");                 Pre = @() },
    [pscustomobject]@{ From = "IMPORTED";           To = "VALIDATED";           Gates = @();                              Pre = @("validation_ref") },
    [pscustomobject]@{ From = "IMPORTED";           To = "FAILED_VALIDATION";   Gates = @();                              Pre = @("reason") },
    [pscustomobject]@{ From = "VALIDATED";          To = "FAILED_VALIDATION";   Gates = @();                              Pre = @("reason") },
    [pscustomobject]@{ From = "VALIDATED";          To = "REVIEW_REQUIRED";     Gates = @();                              Pre = @() },
    [pscustomobject]@{ From = "REVIEW_REQUIRED";    To = "APPROVED_FOR_TEST";   Gates = @("G4=APPROVED", "G5=APPROVED");  Pre = @() },
    [pscustomobject]@{ From = "REVIEW_REQUIRED";    To = "REVISION_REQUIRED";   Gates = @("G4=REVISION_REQUIRED");        Pre = @("reason") },
    [pscustomobject]@{ From = "REVIEW_REQUIRED";    To = "REJECTED";            Gates = @("G4=REJECTED");                 Pre = @("reason") },
    [pscustomobject]@{ From = "APPROVED_FOR_TEST";  To = "VERIFIED";            Gates = @("G6=APPROVED");                 Pre = @("evidence") },
    [pscustomobject]@{ From = "APPROVED_FOR_TEST";  To = "FAILED_VERIFICATION"; Gates = @("G6=FAILED");                   Pre = @("evidence") },
    [pscustomobject]@{ From = "FAILED_VERIFICATION"; To = "FIX_REQUIRED";       Gates = @();                              Pre = @("reason") },
    [pscustomobject]@{ From = "FIX_REQUIRED";       To = "PREPARED";            Gates = @("G1=APPROVED");                 Pre = @("context_ready") },
    [pscustomobject]@{ From = "REVISION_REQUIRED";  To = "PREPARED";            Gates = @("G1=APPROVED");                 Pre = @("context_ready") },
    [pscustomobject]@{ From = "REJECTED";           To = "REVISION_REQUIRED";   Gates = @();                              Pre = @("reason") },
    [pscustomobject]@{ From = "FAILED_VALIDATION";  To = "IMPORT_REJECTED";     Gates = @();                              Pre = @("reason") },
    [pscustomobject]@{ From = "IMPORT_REJECTED";    To = "REVISION_REQUIRED";   Gates = @();                              Pre = @("reason") },
    [pscustomobject]@{ From = "VERIFIED";           To = "INTEGRATED";          Gates = @("G7=APPROVED");                 Pre = @("change_ref") }
)

$script:GdafNextAction = @{
    "PROPOSED"            = "Review scope, record G1 (Set-GDAFTaskGate), then move to APPROVED"
    "APPROVED"            = "Build context manifest (New-GDAFManifest), then move to PREPARED"
    "PREPARED"            = "Record G2 (provider, data class, sandbox), then move to HANDED_OFF"
    "HANDED_OFF"          = "Human sends the prompt via the official UI and brings the result back; record G3 then IMPORTED (P3)"
    "IMPORTED"            = "Validate the artifact (P3/P4); move to VALIDATED or FAILED_VALIDATION"
    "VALIDATED"           = "Move to REVIEW_REQUIRED"
    "REVIEW_REQUIRED"     = "Reviewer records G4 (and G5 to allow tests), then move on"
    "APPROVED_FOR_TEST"   = "Run approved tests, save evidence in 06_Test_Evidence, record G6"
    "VERIFIED"            = "Record G7; human integrates; then move to INTEGRATED with -ChangeRef"
    "INTEGRATED"          = "Record G8, then run Close-GDAFTask"
    "REJECTED"            = "Requester decides: REVISION_REQUIRED or CANCELLED"
    "REVISION_REQUIRED"   = "Record G1 for the revision, rebuild manifest, move to PREPARED"
    "FAILED_VALIDATION"   = "Quarantine artifact; move to IMPORT_REJECTED"
    "IMPORT_REJECTED"     = "Move to REVISION_REQUIRED or CANCELLED"
    "FAILED_VERIFICATION" = "Move to FIX_REQUIRED (create a fix Task)"
    "FIX_REQUIRED"        = "Record G1 for the fix, rebuild manifest, move to PREPARED"
    "BLOCKED"             = "Human removes the block (return to the previous state) or cancels"
    "CANCELLED"           = "Record G8, then run Close-GDAFTask"
}

$script:GdafSecretPatterns = @(
    @{ Name = "private_key_block";    Rx = '-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----' },
    @{ Name = "aws_access_key";       Rx = '\bAKIA[0-9A-Z]{16}\b' },
    @{ Name = "github_token";         Rx = '\bgh[pousr]_[A-Za-z0-9]{36,}\b' },
    @{ Name = "api_key_sk";           Rx = '\bsk-[A-Za-z0-9_\-]{20,}' },
    @{ Name = "slack_token";          Rx = '\bxox[baprs]-[A-Za-z0-9\-]{10,}' },
    @{ Name = "bearer_token";         Rx = '(?i)\bbearer\s+[A-Za-z0-9\-_\.=]{20,}' },
    @{ Name = "assigned_credential";  Rx = '(?i)\b(api[_-]?key|secret|token|passwd|password|pwd)\b\s*[:=]\s*["'']?[A-Za-z0-9/+_\-\.=]{12,}' }
)

# ------------------------------------------------------------------ basic helpers
function Join-GdafPath {
    param([string]$Base, [string[]]$Parts)
    $p = $Base
    foreach ($x in $Parts) { $p = [System.IO.Path]::Combine($p, $x) }
    return $p
}
function Get-GdafNow {
    return (Get-Date).ToString("yyyy-MM-dd HH:mm:ss zzz", [System.Globalization.CultureInfo]::InvariantCulture)
}
function Get-GdafToday {
    return (Get-Date).ToString("yyyyMMdd", [System.Globalization.CultureInfo]::InvariantCulture)
}
function Write-GdafTextFile {
    param([string]$Path, [string]$Text, [switch]$Append)
    $enc = New-Object System.Text.UTF8Encoding($false)
    $dir = [System.IO.Path]::GetDirectoryName($Path)
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    if ($Append) { [System.IO.File]::AppendAllText($Path, $Text, $enc); return }
    $tmp = $Path + ".tmp"
    [System.IO.File]::WriteAllText($tmp, $Text, $enc)
    Move-Item -LiteralPath $tmp -Destination $Path -Force
}
function Read-GdafTextFile {
    param([string]$Path)
    return [System.IO.File]::ReadAllText($Path, (New-Object System.Text.UTF8Encoding($false)))
}
function Get-GdafSha256Bytes {
    param([byte[]]$Bytes)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try { $h = $sha.ComputeHash($Bytes) } finally { $sha.Dispose() }
    return ([System.BitConverter]::ToString($h) -replace '-', '').ToLowerInvariant()
}
function Get-GdafSha256Text {
    param([string]$Text)
    return (Get-GdafSha256Bytes ([System.Text.Encoding]::UTF8.GetBytes($Text)))
}
function Get-GdafCanonicalValue {
    param([string[]]$List, [string]$Value)
    foreach ($x in $List) { if ($x -ieq $Value) { return $x } }
    return $null
}
function Add-GdafItem {
    param($Object, [string]$Property, $Item)
    $cur = @($Object.$Property | Where-Object { $null -ne $_ })
    $Object.$Property = $cur + @($Item)
}
function ConvertTo-GdafCell {
    param($Value)
    if ($null -eq $Value) { return "" }
    $s = [string]$Value
    $s = $s -replace '\|', '\|'
    $s = $s -replace "[\r\n]+", " "
    return $s
}

# ------------------------------------------------------------------ id / path safety
function Test-GdafTaskIdFormat {
    param([string]$Id)
    return ($Id -match '^GDAF-\d{8}-\d{4}\z')
}
function Get-GdafTaskRoot {
    param([string]$GdafRoot)
    return (Join-GdafPath $GdafRoot @("03_Task_Manager"))
}
function Get-GdafTaskDir {
    param([string]$GdafRoot, [string]$TaskId)
    if (-not (Test-GdafTaskIdFormat $TaskId)) { throw "Invalid Task ID format: expected GDAF-YYYYMMDD-XXXX" }
    return (Join-GdafPath (Get-GdafTaskRoot $GdafRoot) @($TaskId))
}
function Test-GdafUnsafeRelativePath {
    # Returns a reason string if the path is unsafe, otherwise $null (GDAF-CC-003 section 2).
    param([string]$Path)
    if ([string]::IsNullOrWhiteSpace($Path)) { return "empty path" }
    if ($Path.IndexOf([char]0) -ge 0) { return "null byte in path" }
    if ($Path -match '^[A-Za-z]:') { return "drive-letter path" }
    if ($Path.StartsWith("\\") -or $Path.StartsWith("//")) { return "UNC/absolute path" }
    if ([System.IO.Path]::IsPathRooted($Path)) { return "absolute path" }
    foreach ($seg in ($Path -split '[\\/]')) {
        if ($seg -eq "..") { return "path traversal (..)" }
    }
    return $null
}
function Get-GdafFullInside {
    # Returns the full path if it resolves inside Root, otherwise $null.
    param([string]$Root, [string]$Path)
    $rootFull = [System.IO.Path]::GetFullPath($Root).TrimEnd([char]'\', [char]'/')
    $full = [System.IO.Path]::GetFullPath([System.IO.Path]::Combine($rootFull, $Path))
    $prefix = $rootFull + [System.IO.Path]::DirectorySeparatorChar
    if ($full.Equals($rootFull, [System.StringComparison]::OrdinalIgnoreCase)) { return $full }
    if ($full.StartsWith($prefix, [System.StringComparison]::OrdinalIgnoreCase)) { return $full }
    return $null
}
function Get-GdafReparseInPath {
    # Returns the first symlink/junction found between Root and Full (inclusive of Full), else $null.
    param([string]$Root, [string]$Full)
    $rootFull = [System.IO.Path]::GetFullPath($Root).TrimEnd([char]'\', [char]'/')
    $cur = $Full
    while ($cur -and ($cur.Length -gt $rootFull.Length)) {
        if (Test-Path -LiteralPath $cur) {
            $it = Get-Item -LiteralPath $cur -Force
            if (($it.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) { return $cur }
        }
        $cur = [System.IO.Path]::GetDirectoryName($cur)
    }
    return $null
}
function Get-GdafRelative {
    param([string]$Root, [string]$Full)
    $rootFull = [System.IO.Path]::GetFullPath($Root).TrimEnd([char]'\', [char]'/')
    if ($Full.Length -le $rootFull.Length) { return "." }
    $rel = $Full.Substring($rootFull.Length + 1)
    return ($rel -replace '\\', '/')
}

# ------------------------------------------------------------------ secrets / identities
function Find-GdafSecretPattern {
    # Returns the NAME of the first matching pattern (never the matched text), else $null.
    param([string]$Text)
    if ([string]::IsNullOrEmpty($Text)) { return $null }
    foreach ($p in $script:GdafSecretPatterns) {
        if ([regex]::IsMatch($Text, $p.Rx)) { return $p.Name }
    }
    return $null
}
function Assert-GdafHumanName {
    param([string]$Name, [string]$Label)
    if ([string]::IsNullOrWhiteSpace($Name)) { throw "$Label is required." }
    if ($Name -match '(?i)\b(ai|claude|chatgpt|gpt|llm|gemini|copilot|ollama|qwen|orchestrator|agent|bot|assistant|gdaf-tool|system)\b') {
        throw "$Label must be a human name. AI/agent identities cannot approve (GDAF-GOV-002 no self-approval)."
    }
}
function Test-GdafHumanConsole {
    try { if ([Console]::IsInputRedirected) { return $false } } catch { return $false }
    return [Environment]::UserInteractive
}
function Confirm-GdafHuman {
    # Interactive confirmation. Fails closed when input is redirected (no scripted approvals).
    param([string]$Summary, [string]$TaskId)
    Write-Host $Summary
    if (-not (Test-GdafHumanConsole)) {
        throw "An interactive console is required (input is redirected). Human decisions cannot be automated."
    }
    $a = Read-Host ("Type the Task ID (" + $TaskId + ") to confirm, anything else cancels")
    return ($a -ceq $TaskId)
}

# ------------------------------------------------------------------ audit log (hash chain)
function Get-GdafEventHash {
    param($Seq, $Ts, $TaskId, $EventName, $Actor, $From, $To, $Gate, $Detail, $PrevHash)
    $fields = @([string]$Seq, [string]$Ts, [string]$TaskId, [string]$EventName, [string]$Actor, [string]$From, [string]$To, [string]$Gate, [string]$Detail, [string]$PrevHash)
    $canon = ""
    foreach ($f in $fields) { $canon += ([string]$f.Length + ":" + $f) }
    return (Get-GdafSha256Text $canon)
}
function Write-GdafEvent {
    # Appends one event to audit.jsonl and moves Task.audit_head. Caller must Save-GdafTask afterwards.
    param([string]$GdafRoot, $Task, [string]$EventName, [string]$Actor, [string]$From = "", [string]$To = "", [string]$Gate = "", [string]$Detail = "")
    $leak = Find-GdafSecretPattern $Detail
    if ($leak) { throw "Audit detail looks like it contains a credential ($leak). Refusing to log it (GDAF-GOV-004 section 6)." }
    $seq = [int]$Task.audit_head.seq + 1
    $prev = [string]$Task.audit_head.hash
    $ts = Get-GdafNow
    $hash = Get-GdafEventHash $seq $ts $Task.id $EventName $Actor $From $To $Gate $Detail $prev
    $line = [ordered]@{
        seq = $seq; ts = $ts; task_id = $Task.id; event = $EventName; actor = $Actor
        from = $From; to = $To; gate = $Gate; detail = $Detail; prev_hash = $prev; hash = $hash
    }
    $json = ConvertTo-Json -InputObject $line -Compress
    $path = Join-GdafPath (Get-GdafTaskDir $GdafRoot $Task.id) @("audit.jsonl")
    Write-GdafTextFile -Path $path -Text ($json + "`n") -Append
    $Task.audit_head.seq = $seq
    $Task.audit_head.hash = $hash
    return $seq
}
function Read-GdafEvents {
    param([string]$GdafRoot, [string]$TaskId)
    $path = Join-GdafPath (Get-GdafTaskDir $GdafRoot $TaskId) @("audit.jsonl")
    $out = @()
    if (-not (Test-Path -LiteralPath $path)) { return $out }
    $lines = [System.IO.File]::ReadAllLines($path, (New-Object System.Text.UTF8Encoding($false)))
    foreach ($l in $lines) {
        if ([string]::IsNullOrWhiteSpace($l)) { continue }
        $out += (ConvertFrom-Json -InputObject $l)
    }
    return $out
}
function Test-GdafAudit {
    # Verifies hash chain, audit_head, state replay and approval count. Returns {Ok; Errors; Events}.
    param([string]$GdafRoot, [string]$TaskId)
    $errs = New-Object System.Collections.ArrayList
    $task = Read-GdafTask $GdafRoot $TaskId
    $events = @()
    try { $events = @(Read-GdafEvents $GdafRoot $TaskId) } catch { [void]$errs.Add("audit.jsonl is not valid JSON lines: " + $_.Exception.Message) }
    $prev = $script:GdafZeroHash
    $expectSeq = 1
    $state = $null
    $gateEvents = 0
    foreach ($e in $events) {
        if ([int]$e.seq -ne $expectSeq) { [void]$errs.Add("Event sequence broken at seq " + $e.seq + " (expected $expectSeq)") }
        if ([string]$e.task_id -ne $TaskId) { [void]$errs.Add("Event seq " + $e.seq + " belongs to another task") }
        if ([string]$e.prev_hash -ne $prev) { [void]$errs.Add("Hash chain broken before seq " + $e.seq) }
        $h = Get-GdafEventHash $e.seq $e.ts $e.task_id $e.event $e.actor $e.from $e.to $e.gate $e.detail $e.prev_hash
        if ($h -ne [string]$e.hash) { [void]$errs.Add("Event seq " + $e.seq + " was modified (hash mismatch)") }
        $prev = [string]$e.hash
        $expectSeq = [int]$e.seq + 1
        if ($e.event -eq "TASK_CREATED") { $state = [string]$e.to }
        if ($e.event -eq "STATE_CHANGED") {
            if ($null -ne $state -and [string]$e.from -ne $state) { [void]$errs.Add("State replay mismatch at seq " + $e.seq) }
            $state = [string]$e.to
        }
        if ($e.event -eq "GATE_DECISION") { $gateEvents++ }
    }
    if ($events.Count -eq 0) { [void]$errs.Add("Audit log is empty") }
    else {
        $last = $events[$events.Count - 1]
        if ([int]$task.audit_head.seq -ne [int]$last.seq) { [void]$errs.Add("audit_head.seq (" + $task.audit_head.seq + ") does not match last event (" + $last.seq + "): events removed or not saved") }
        if ([string]$task.audit_head.hash -ne [string]$last.hash) { [void]$errs.Add("audit_head.hash does not match last event") }
        if ($state -ne [string]$task.state) { [void]$errs.Add("Task state (" + $task.state + ") does not match audit replay (" + $state + ")") }
    }
    $apprCount = @($task.approvals | Where-Object { $null -ne $_ }).Count
    if ($apprCount -ne $gateEvents) { [void]$errs.Add("Approvals recorded ($apprCount) do not match GATE_DECISION events ($gateEvents)") }
    return [pscustomobject]@{ Ok = ($errs.Count -eq 0); Errors = @($errs); Events = $events.Count }
}

# ------------------------------------------------------------------ task persistence
function Read-GdafTask {
    param([string]$GdafRoot, [string]$TaskId)
    $path = Join-GdafPath (Get-GdafTaskDir $GdafRoot $TaskId) @("task.json")
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Task not found: $TaskId" }
    return (ConvertFrom-Json -InputObject (Read-GdafTextFile $path))
}
function Save-GdafTask {
    param([string]$GdafRoot, $Task)
    $Task.updated_at = Get-GdafNow
    $dir = Get-GdafTaskDir $GdafRoot $Task.id
    Write-GdafTextFile -Path (Join-GdafPath $dir @("task.json")) -Text (ConvertTo-Json -InputObject $Task -Depth 12)
    $events = @(Read-GdafEvents $GdafRoot $Task.id)
    $tail = @()
    if ($events.Count -gt 0) { $tail = @($events | Select-Object -Last 15) }
    Write-GdafTextFile -Path (Join-GdafPath $dir @("TASK.md")) -Text (Format-GdafTaskMarkdown $Task $tail)
}
function Get-GdafAllTasks {
    param([string]$GdafRoot)
    $root = Get-GdafTaskRoot $GdafRoot
    $list = @()
    if (-not (Test-Path -LiteralPath $root)) { return $list }
    foreach ($d in (Get-ChildItem -LiteralPath $root -Directory -Force | Sort-Object Name)) {
        if (-not (Test-GdafTaskIdFormat $d.Name)) { continue }
        $p = Join-GdafPath $d.FullName @("task.json")
        if (Test-Path -LiteralPath $p -PathType Leaf) { $list += (ConvertFrom-Json -InputObject (Read-GdafTextFile $p)) }
    }
    return $list
}
function Format-GdafTaskMarkdown {
    param($Task, $Events)
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.Append("# " + $Task.id + " - " + (ConvertTo-GdafCell $Task.title) + "`n`n")
    [void]$sb.Append("> Generated view of task.json. Do not edit: changes are overwritten. Source of truth: task.json + audit.jsonl.`n`n")
    [void]$sb.Append("| Field | Value |`n|---|---|`n")
    $rows = @(
        @("Task ID", $Task.id), @("Change ID", $Task.change_id), @("Change class", $Task.change_class),
        @("Project", $Task.project_id), @("Task type", $Task.task_type), @("Requester", $Task.requester),
        @("Owner", $Task.owner), @("Agent", $Task.agent), @("Provider", $Task.provider),
        @("Permission level", $Task.permission_level), @("Data class", $Task.data_class), @("Risk", $Task.risk),
        @("State", $Task.state), @("Paused", $Task.pause.active), @("Closed", $Task.closed),
        @("Created", $Task.created_at), @("Updated", $Task.updated_at)
    )
    foreach ($r in $rows) { [void]$sb.Append("| " + $r[0] + " | " + (ConvertTo-GdafCell $r[1]) + " |`n") }
    [void]$sb.Append("`n## Objective`n`n" + $Task.objective + "`n`n## Scope`n`nIn scope:`n")
    foreach ($s in @($Task.scope_in)) { [void]$sb.Append("- " + $s + "`n") }
    [void]$sb.Append("`nOut of scope:`n")
    foreach ($s in @($Task.scope_out)) { [void]$sb.Append("- " + $s + "`n") }
    if (@($Task.dependencies).Count -gt 0) {
        [void]$sb.Append("`nDependencies:`n")
        foreach ($s in @($Task.dependencies)) { [void]$sb.Append("- " + $s + "`n") }
    }
    [void]$sb.Append("`n## Acceptance criteria`n`n| # | Criterion | Result | Evidence |`n|---|---|---|---|`n")
    foreach ($c in @($Task.acceptance_criteria)) {
        [void]$sb.Append("| " + $c.id + " | " + (ConvertTo-GdafCell $c.text) + " | " + (ConvertTo-GdafCell $c.result) + " | " + (ConvertTo-GdafCell $c.evidence) + " |`n")
    }
    [void]$sb.Append("`n## Approval decisions`n`n| Gate | Decision | Approver | Date | Scope/artifact reference | Outcome |`n|---|---|---|---|---|---|`n")
    foreach ($a in @($Task.approvals | Where-Object { $null -ne $_ })) {
        $out = "OPEN"
        if ($a.outcome) { $out = [string]$a.outcome }
        [void]$sb.Append("| " + $a.gate + " " + $script:GdafGateNames[[string]$a.gate] + " | " + $a.decision + " | " + (ConvertTo-GdafCell $a.approver) + " | " + $a.date + " | " + (ConvertTo-GdafCell $a.scope_ref) + " | " + $out + " |`n")
    }
    [void]$sb.Append("`n## Context`n`n")
    if ($Task.context.current_manifest) {
        [void]$sb.Append("- Manifest: " + $Task.context.current_manifest + "`n- Context hash: " + $Task.context.context_hash + "`n")
    } else { [void]$sb.Append("- No manifest yet.`n") }
    [void]$sb.Append("`n## Recent audit events`n`n| Seq | Time | Event | Actor | From | To | Gate |`n|---|---|---|---|---|---|---|`n")
    foreach ($e in @($Events)) {
        [void]$sb.Append("| " + $e.seq + " | " + $e.ts + " | " + $e.event + " | " + (ConvertTo-GdafCell $e.actor) + " | " + $e.from + " | " + $e.to + " | " + $e.gate + " |`n")
    }
    return $sb.ToString()
}

# ------------------------------------------------------------------ IDs
function Find-GdafLegacyIds {
    # Task/change IDs already used in governance task records (e.g. P1.5, P2).
    param([string]$GdafRoot, [string]$Pattern)
    $found = @()
    $gov = Join-GdafPath $GdafRoot @("00_Governance")
    if (-not (Test-Path -LiteralPath $gov)) { return $found }
    foreach ($f in (Get-ChildItem -LiteralPath $gov -Recurse -File -Filter "*Task_Record*.md" -Force)) {
        $t = Read-GdafTextFile $f.FullName
        foreach ($m in [regex]::Matches($t, $Pattern)) { $found += [int]$m.Groups[1].Value }
    }
    return $found
}
function New-GdafTaskId {
    param([string]$GdafRoot)
    $day = Get-GdafToday
    $nums = @()
    $root = Get-GdafTaskRoot $GdafRoot
    if (Test-Path -LiteralPath $root) {
        foreach ($d in (Get-ChildItem -LiteralPath $root -Directory -Force)) {
            $m = [regex]::Match($d.Name, '^GDAF-' + $day + '-(\d{4})\z')
            if ($m.Success) { $nums += [int]$m.Groups[1].Value }
        }
    }
    $nums += @(Find-GdafLegacyIds $GdafRoot ('GDAF-' + $day + '-(\d{4})\b'))
    $max = 0
    foreach ($n in $nums) { if ($n -gt $max) { $max = $n } }
    if ($max -ge 9999) { throw "Task ID sequence exhausted for today." }
    return ("GDAF-{0}-{1:D4}" -f $day, ($max + 1))
}
function New-GdafChangeId {
    param([string]$GdafRoot)
    $day = Get-GdafToday
    $nums = @()
    foreach ($t in @(Get-GdafAllTasks $GdafRoot)) {
        $m = [regex]::Match([string]$t.change_id, '^GDAF-CHG-' + $day + '-(\d{4})\z')
        if ($m.Success) { $nums += [int]$m.Groups[1].Value }
    }
    $nums += @(Find-GdafLegacyIds $GdafRoot ('GDAF-CHG-' + $day + '-(\d{4})\b'))
    $max = 0
    foreach ($n in $nums) { if ($n -gt $max) { $max = $n } }
    if ($max -ge 9999) { throw "Change ID sequence exhausted for today." }
    return ("GDAF-CHG-{0}-{1:D4}" -f $day, ($max + 1))
}

# ------------------------------------------------------------------ task creation (gate G0)
function New-GdafTask {
    param(
        [string]$GdafRoot, [string]$Title, [string]$Objective, [string]$ProjectId, [string]$TaskType,
        [string]$Requester, [string]$Owner, [string[]]$ScopeIn, [string[]]$ScopeOut, [string[]]$Dependencies,
        [string[]]$AcceptanceCriteria, [string[]]$ContextRefs, [string]$Agent, [string]$Provider,
        [string]$PermissionLevel, [string]$DataClass, [string]$Risk, [string]$ChangeClass, [string]$Actor
    )
    if (-not (Test-Path -LiteralPath $GdafRoot -PathType Container)) { throw "GDAF root not found: $GdafRoot" }
    if ([string]::IsNullOrWhiteSpace($Title)) { throw "Title is required." }
    if ([string]::IsNullOrWhiteSpace($Objective)) { throw "Objective is required." }
    $v = Get-GdafCanonicalValue $script:GdafTaskTypes $TaskType
    if (-not $v) { throw "TaskType must be one of: " + ($script:GdafTaskTypes -join ", ") }
    $TaskType = $v
    $v = Get-GdafCanonicalValue $script:GdafRisks $Risk
    if (-not $v) { throw "Risk must be one of: " + ($script:GdafRisks -join ", ") }
    $Risk = $v
    $v = Get-GdafCanonicalValue $script:GdafDataClasses $DataClass
    if (-not $v) { throw "DataClass must be one of: " + ($script:GdafDataClasses -join ", ") }
    $DataClass = $v
    if ($DataClass -ceq "SECRET") { throw "DataClass SECRET is refused: secrets must never enter a Task, prompt, log or repository (GDAF-GOV-004)." }
    $v = Get-GdafCanonicalValue $script:GdafProviders $Provider
    if (-not $v) { throw "Provider must be one of: " + ($script:GdafProviders -join ", ") }
    $Provider = $v
    $v = Get-GdafCanonicalValue @($script:GdafAgents.Keys) $Agent
    if (-not $v) { throw "Agent must be one of: " + (($script:GdafAgents.Keys | Sort-Object) -join "; ") }
    $Agent = $v
    $PermissionLevel = $PermissionLevel.ToUpperInvariant()
    if (-not $script:GdafPermRank.ContainsKey($PermissionLevel)) { throw "PermissionLevel must be P0, P1, P2 or P3 (P4/P5 are per-artifact/human-only, GDAF-GOV-003)." }
    $maxPerm = $script:GdafAgents[$Agent]
    if ($script:GdafPermRank[$PermissionLevel] -gt $script:GdafPermRank[$maxPerm]) { throw "Agent '$Agent' may hold at most $maxPerm (GDAF-GOV-003)." }
    if ($ChangeClass) {
        $v = Get-GdafCanonicalValue $script:GdafChangeClasses $ChangeClass
        if (-not $v) { throw "ChangeClass must be one of: " + ($script:GdafChangeClasses -join ", ") }
        $ChangeClass = $v
        if ($ChangeClass -ceq "GOV" -and $script:GdafPermRank[$PermissionLevel] -gt 2) { throw "GOV changes: AI may only propose (max P2)." }
        if ($ChangeClass -ceq "RELEASE" -and $PermissionLevel -cne "P0") { throw "RELEASE is human-only: use PermissionLevel P0." }
    }
    $ScopeIn = @($ScopeIn | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    $AcceptanceCriteria = @($AcceptanceCriteria | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    if ($ScopeIn.Count -lt 1) { throw "At least one ScopeIn item is required." }
    if ($AcceptanceCriteria.Count -lt 1) { throw "At least one acceptance criterion is required." }
    $ScopeOut = @($ScopeOut | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    $Dependencies = @($Dependencies | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    $ContextRefs = @($ContextRefs | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    foreach ($ref in $ContextRefs) {
        $why = Test-GdafUnsafeRelativePath $ref
        if ($why) { throw "ContextRef '$ref' rejected: $why" }
    }
    $textToScan = (@($Title, $Objective) + $ScopeIn + $ScopeOut + $Dependencies + $AcceptanceCriteria) -join "`n"
    $leak = Find-GdafSecretPattern $textToScan
    if ($leak) { throw "Task text looks like it contains a credential ($leak). Remove it and retry (GDAF-GOV-004)." }

    $id = New-GdafTaskId $GdafRoot
    $changeId = $null
    if ($ChangeClass) { $changeId = New-GdafChangeId $GdafRoot }
    $now = Get-GdafNow
    $criteria = @()
    $i = 1
    foreach ($c in $AcceptanceCriteria) { $criteria += [pscustomobject]@{ id = $i; text = $c; result = "PENDING"; evidence = "" }; $i++ }

    $task = [pscustomobject][ordered]@{
        schema_version      = $script:GdafSchemaVersion
        id                  = $id
        change_id           = $changeId
        change_class        = $ChangeClass
        title               = $Title
        objective           = $Objective
        project_id          = $ProjectId
        task_type           = $TaskType
        requester           = $Requester
        owner               = $Owner
        scope_in            = $ScopeIn
        scope_out           = $ScopeOut
        dependencies        = $Dependencies
        context_refs        = $ContextRefs
        agent               = $Agent
        provider            = $Provider
        permission_level    = $PermissionLevel
        data_class          = $DataClass
        risk                = $Risk
        acceptance_criteria = $criteria
        state               = "PROPOSED"
        state_entered_seq   = 1
        blocked_from        = $null
        pause               = [pscustomobject][ordered]@{ active = $false; since = $null; reason = $null; resume_condition = $null; state_at_pause = $null; governance_hash = $null }
        approvals           = @()
        context             = [pscustomobject][ordered]@{ current_manifest = $null; context_hash = $null; built_at_seq = 0; project_root = $null }
        artifacts           = @()
        validation_results  = @()
        test_evidence       = @()
        decisions           = @()
        closed              = $false
        closed_at           = $null
        created_at          = $now
        updated_at          = $now
        audit_head          = [pscustomobject][ordered]@{ seq = 0; hash = $script:GdafZeroHash }
    }
    $dir = Get-GdafTaskDir $GdafRoot $id
    if (Test-Path -LiteralPath $dir) { throw "Task folder already exists: $id" }
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
    [void](Write-GdafEvent -GdafRoot $GdafRoot -Task $task -EventName "TASK_CREATED" -Actor $Actor -From "" -To "PROPOSED" -Gate "G0" -Detail ("type=" + $TaskType + "; agent=" + $Agent + "; provider=" + $Provider + "; perm=" + $PermissionLevel + "; data=" + $DataClass + "; risk=" + $Risk))
    Save-GdafTask $GdafRoot $task
    return $task
}

# ------------------------------------------------------------------ gates
function Add-GdafGateDecision {
    param(
        [string]$GdafRoot, [string]$TaskId, [string]$Gate, [string]$Decision, [string]$Approver,
        [string]$ScopeRef, [string]$Notes, [switch]$HumanConfirmed
    )
    if (-not $HumanConfirmed) { throw "Gate decisions require explicit human confirmation." }
    $Gate = $Gate.ToUpperInvariant()
    $Decision = $Decision.ToUpperInvariant()
    Assert-GdafHumanName $Approver "Approver"
    if (-not $script:GdafGateStates.ContainsKey($Gate)) { throw "Gate must be one of G1..G8." }
    if ($script:GdafGateDecisions[$Gate] -cnotcontains $Decision) { throw "Gate $Gate accepts: " + ($script:GdafGateDecisions[$Gate] -join ", ") }
    if ([string]::IsNullOrWhiteSpace($ScopeRef)) { throw "ScopeRef is required: an approval must name the scope/artifact it covers (GDAF-WF-004)." }
    $leak = Find-GdafSecretPattern ($ScopeRef + "`n" + $Notes)
    if ($leak) { throw "ScopeRef/Notes look like they contain a credential ($leak)." }
    $task = Read-GdafTask $GdafRoot $TaskId
    if ($task.closed) { throw "Task is closed." }
    if ($task.pause.active) { throw "Task is paused. Resume it first." }
    if ($script:GdafGateStates[$Gate] -cnotcontains [string]$task.state) {
        throw ("Gate $Gate can only be recorded in state " + ($script:GdafGateStates[$Gate] -join " / ") + " (task is " + $task.state + ").")
    }
    $actorLabel = $Approver
    $rec = [pscustomobject][ordered]@{
        gate = $Gate; decision = $Decision; approver = $Approver; date = (Get-GdafNow)
        scope_ref = $ScopeRef; notes = $Notes; context_hash = $task.context.context_hash
        seq = 0; consumed_by_seq = $null; outcome = $null
    }
    $seq = Write-GdafEvent -GdafRoot $GdafRoot -Task $task -EventName "GATE_DECISION" -Actor $actorLabel -From ([string]$task.state) -To "" -Gate $Gate -Detail ($Decision + "; ref=" + $ScopeRef)
    $rec.seq = $seq
    Add-GdafItem $task "approvals" $rec
    Save-GdafTask $GdafRoot $task
    return $rec
}
function Get-GdafOpenGate {
    # Latest decision for a gate that is still unused (recorded in the current state).
    param($Task, [string]$Gate)
    $open = @($Task.approvals | Where-Object { $null -ne $_ -and $_.gate -ceq $Gate -and $null -eq $_.consumed_by_seq })
    if ($open.Count -eq 0) { return $null }
    return $open[$open.Count - 1]
}

# ------------------------------------------------------------------ manifests
function Get-GdafNameExclusion {
    param([string]$Name, [bool]$IsDir)
    $n = $Name.ToLowerInvariant()
    if ($IsDir) {
        if (@(".git", ".venv", "venv", "node_modules", ".godot", ".import", "__pycache__", ".vs", ".vscode", ".idea", "local storage", "session storage") -contains $n) { return "excluded folder (GDAF-GOV-004 section 2)" }
        return $null
    }
    if ($n -eq ".env" -or $n.StartsWith(".env.")) { return "environment file" }
    foreach ($ext in @(".pem", ".key", ".pfx", ".p12", ".kdbx", ".sqlite", ".sqlite3", ".db")) {
        if ($n.EndsWith($ext)) { return "credential or database file ($ext)" }
    }
    if ($n.StartsWith("id_rsa") -or $n.StartsWith("id_ed25519")) { return "private key file" }
    if ($n -eq "cookies" -or $n -eq "login data") { return "browser profile data" }
    foreach ($w in @("credentials", "secret", "token")) {
        if ($n.Contains($w)) { return "file name contains '$w'" }
    }
    return $null
}
function Get-GdafManifestDir {
    param([string]$GdafRoot, [string]$TaskId)
    return (Join-GdafPath (Get-GdafTaskDir $GdafRoot $TaskId) @("manifests"))
}
function Read-GdafManifest {
    param([string]$GdafRoot, [string]$TaskId, [string]$ManifestFile)
    $p = Join-GdafPath (Get-GdafManifestDir $GdafRoot $TaskId) @($ManifestFile)
    if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { throw "Manifest not found: $ManifestFile" }
    return (ConvertFrom-Json -InputObject (Read-GdafTextFile $p))
}
function New-GdafManifest {
    param(
        [string]$GdafRoot, [string]$TaskId, [string]$ProjectRoot, [string[]]$Paths, [string]$ExpectedTarget,
        [int]$MaxFileKB = 256, [int]$MaxTotalKB = 1024, [string]$Actor
    )
    $task = Read-GdafTask $GdafRoot $TaskId
    if ($task.closed) { throw "Task is closed." }
    if ($task.pause.active) { throw "Task is paused. Resume it first." }
    if (@("APPROVED", "PREPARED", "REVISION_REQUIRED", "FIX_REQUIRED") -cnotcontains [string]$task.state) {
        throw ("A context manifest can be built in APPROVED, PREPARED, REVISION_REQUIRED or FIX_REQUIRED (task is " + $task.state + ").")
    }
    if (-not $ProjectRoot) { $ProjectRoot = $GdafRoot }
    if (-not (Test-Path -LiteralPath $ProjectRoot -PathType Container)) { throw "ProjectRoot not found: $ProjectRoot" }
    $rootFull = [System.IO.Path]::GetFullPath($ProjectRoot).TrimEnd([char]'\', [char]'/')
    if (-not $Paths -or @($Paths).Count -eq 0) { $Paths = @($task.context_refs | Where-Object { $null -ne $_ }) }
    $Paths = @($Paths | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    if ($Paths.Count -eq 0) { throw "No paths given and the task has no context_refs." }

    # 1. validate every requested path BEFORE reading anything (CC-003 section 2): one violation rejects the whole build
    $roots = @()
    foreach ($p in $Paths) {
        $why = Test-GdafUnsafeRelativePath $p
        $full = $null
        if (-not $why) {
            $full = Get-GdafFullInside $rootFull $p
            if (-not $full) { $why = "resolves outside the project root" }
        }
        if (-not $why) {
            $rp = Get-GdafReparseInPath $rootFull $full
            if ($rp) { $why = "passes through a symlink/junction" }
        }
        if (-not $why -and -not (Test-Path -LiteralPath $full)) { $why = "does not exist" }
        if ($why) {
            [void](Write-GdafEvent -GdafRoot $GdafRoot -Task $task -EventName "PATH_VIOLATION" -Actor $Actor -From ([string]$task.state) -To "" -Gate "" -Detail ("manifest request rejected: " + $why))
            Save-GdafTask $GdafRoot $task
            throw "Path rejected ($why): $p. Manifest not built; violation recorded in the audit log."
        }
        $roots += $full
    }

    # 2. collect candidate files (own walker: never follows symlinks/junctions)
    $skipTop = @()
    if ([System.IO.Path]::GetFullPath($GdafRoot).TrimEnd([char]'\', [char]'/') -ieq $rootFull) { $skipTop = @("04_Workspace", "05_Sandbox", "07_Logs", "08_Release", "tools") }
    $files = New-Object System.Collections.ArrayList
    $excluded = New-Object System.Collections.ArrayList
    $walk = $null
    $walk = {
        param($dir)
        foreach ($it in (Get-ChildItem -LiteralPath $dir -Force | Sort-Object Name)) {
            $rel = Get-GdafRelative $rootFull $it.FullName
            if (($it.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) { [void]$excluded.Add([pscustomobject]@{ path = $rel; reason = "symlink/junction not followed" }); continue }
            if ($it.PSIsContainer) {
                $why = Get-GdafNameExclusion $it.Name $true
                if (-not $why -and ($skipTop -contains $rel)) { $why = "GDAF runtime folder" }
                if ($why) { [void]$excluded.Add([pscustomobject]@{ path = ($rel + "/"); reason = $why }); continue }
                & $walk $it.FullName
            } else { [void]$files.Add($it) }
        }
    }
    foreach ($r in $roots) {
        $it = Get-Item -LiteralPath $r -Force
        $relR = Get-GdafRelative $rootFull $r
        if ($it.PSIsContainer) {
            $why = $null
            if ($relR -ne ".") {
                $why = Get-GdafNameExclusion $it.Name $true
                if (-not $why -and ($skipTop -contains $relR)) { $why = "GDAF runtime folder" }
            }
            if ($why) { [void]$excluded.Add([pscustomobject]@{ path = ($relR + "/"); reason = $why }); continue }
            & $walk $r
        } else { [void]$files.Add($it) }
    }

    # 3. classify, scan, hash
    $included = New-Object System.Collections.ArrayList
    $secretHits = 0
    $totalBytes = 0
    $seen = @{}
    $ordered = @($files | Sort-Object FullName)
    foreach ($f in $ordered) {
        $rel = Get-GdafRelative $rootFull $f.FullName
        if ($seen.ContainsKey($rel)) { continue }
        $seen[$rel] = $true
        $why = $null
        $segs = $rel.Split([char]'/')
        for ($si = 0; $si -lt ($segs.Length - 1); $si++) {
            $w2 = Get-GdafNameExclusion $segs[$si] $true
            if (-not $w2 -and $si -eq 0 -and ($skipTop -contains $segs[0])) { $w2 = "GDAF runtime folder" }
            if ($w2) { $why = ($w2 + ": " + $segs[$si]); break }
        }
        if (-not $why) { $why = Get-GdafNameExclusion $f.Name $false }
        if ($why) { [void]$excluded.Add([pscustomobject]@{ path = $rel; reason = $why }); continue }
        if ($f.Length -gt ($MaxFileKB * 1024)) { [void]$excluded.Add([pscustomobject]@{ path = $rel; reason = "larger than $MaxFileKB KB" }); continue }
        $bytes = [System.IO.File]::ReadAllBytes($f.FullName)
        $probe = [Math]::Min($bytes.Length, 8192)
        $isBin = $false
        for ($k = 0; $k -lt $probe; $k++) { if ($bytes[$k] -eq 0) { $isBin = $true; break } }
        if ($isBin) { [void]$excluded.Add([pscustomobject]@{ path = $rel; reason = "binary file (needs asset review, CC-003 section 2)" }); continue }
        $text = [System.Text.Encoding]::UTF8.GetString($bytes)
        $hit = Find-GdafSecretPattern $text
        if ($hit) { $secretHits++; [void]$excluded.Add([pscustomobject]@{ path = $rel; reason = "SECRET_SUSPECTED ($hit)" }); continue }
        if (($totalBytes + $bytes.Length) -gt ($MaxTotalKB * 1024)) { [void]$excluded.Add([pscustomobject]@{ path = $rel; reason = "total context limit $MaxTotalKB KB reached" }); continue }
        $totalBytes += $bytes.Length
        $ext = $f.Extension.ToLowerInvariant()
        [void]$included.Add([pscustomobject][ordered]@{ path = $rel; size = $bytes.Length; type = $ext; sha256 = (Get-GdafSha256Bytes $bytes); change = "context" })
    }
    if ($included.Count -eq 0) { throw "No files left after exclusions; nothing to put in context." }
    $canon = (($included | ForEach-Object { $_.path + ":" + $_.sha256 }) -join "`n")
    $ctxHash = Get-GdafSha256Text $canon

    # 4. write versioned manifest (older versions are kept: audit trail is never deleted)
    $mdir = Get-GdafManifestDir $GdafRoot $TaskId
    if (-not (Test-Path -LiteralPath $mdir)) { New-Item -ItemType Directory -Path $mdir -Force | Out-Null }
    $n = @(Get-ChildItem -LiteralPath $mdir -Filter "M*.json" -File -Force).Count + 1
    $mfile = ("M{0:D3}.json" -f $n)
    $rootLabel = "<gdaf-root>"
    if ([System.IO.Path]::GetFullPath($GdafRoot).TrimEnd([char]'\', [char]'/') -ine $rootFull) { $rootLabel = $rootFull }
    $status = "CLEAN"
    if ($secretHits -gt 0) { $status = "NEEDS_REVIEW" }
    $limits = @("SHA-256 is of file bytes at build time; rebuild the manifest if files change.", "Excluded files are listed with reasons; none of their content is stored here.")
    if ($secretHits -gt 0) { $limits += "$secretHits file(s) were excluded as SECRET_SUSPECTED: review them and rotate any real credential." }
    $manifest = [ordered]@{
        schema_version = $script:GdafSchemaVersion
        manifest_id    = ($TaskId + "-" + $mfile.Replace(".json", ""))
        task_id        = $TaskId
        change_id      = $task.change_id
        created_at     = (Get-GdafNow)
        created_by     = $Actor
        provider       = $task.provider
        data_class     = $task.data_class
        project_root   = $rootLabel
        expected_target = $ExpectedTarget
        declared_scope = @($task.scope_in)
        files          = @($included)
        excluded       = @($excluded)
        totals         = [ordered]@{ included = $included.Count; excluded = $excluded.Count; bytes = $totalBytes }
        context_hash   = $ctxHash
        validation_status = $status
        known_limitations = $limits
        refs           = [ordered]@{ prompt_template = "02_AI_Framework/Templates/Prompt_Template.md"; audit_seq_before = [int]$task.audit_head.seq }
    }
    Write-GdafTextFile -Path (Join-GdafPath $mdir @($mfile)) -Text (ConvertTo-Json -InputObject $manifest -Depth 8)
    if ($secretHits -gt 0) {
        [void](Write-GdafEvent -GdafRoot $GdafRoot -Task $task -EventName "SECRET_SUSPECTED" -Actor $Actor -From ([string]$task.state) -To "" -Gate "" -Detail ("$secretHits file(s) excluded from context; see " + $mfile + " (paths only, no content)"))
    }
    $seq = Write-GdafEvent -GdafRoot $GdafRoot -Task $task -EventName "MANIFEST_CREATED" -Actor $Actor -From ([string]$task.state) -To "" -Gate "" -Detail ($mfile + "; files=" + $included.Count + "; excluded=" + $excluded.Count + "; hash=" + $ctxHash.Substring(0, 12))
    $task.context.current_manifest = $mfile
    $task.context.context_hash = $ctxHash
    $task.context.built_at_seq = $seq
    $task.context.project_root = $rootLabel
    Save-GdafTask $GdafRoot $task
    return [pscustomobject]@{ Manifest = $mfile; Included = $included.Count; Excluded = $excluded.Count; SecretSuspected = $secretHits; ContextHash = $ctxHash; Status = $status; ExcludedList = @($excluded) }
}
function Test-GdafManifestIntegrity {
    # Re-hashes every included file and compares with the current manifest.
    param([string]$GdafRoot, $Task, [string]$ProjectRoot)
    if (-not $Task.context.current_manifest) { return [pscustomobject]@{ Ok = $false; Changed = @(); Missing = @(); Detail = "no manifest" } }
    $m = Read-GdafManifest $GdafRoot $Task.id ([string]$Task.context.current_manifest)
    $root = $ProjectRoot
    if (-not $root) {
        if ([string]$m.project_root -eq "<gdaf-root>") { $root = $GdafRoot } else { $root = [string]$m.project_root }
    }
    $changed = @(); $missing = @()
    foreach ($f in @($m.files)) {
        $full = Get-GdafFullInside $root ([string]$f.path)
        if (-not $full -or -not (Test-Path -LiteralPath $full -PathType Leaf)) { $missing += [string]$f.path; continue }
        $h = Get-GdafSha256Bytes ([System.IO.File]::ReadAllBytes($full))
        if ($h -ne [string]$f.sha256) { $changed += [string]$f.path }
    }
    $ok = (($changed.Count -eq 0) -and ($missing.Count -eq 0))
    return [pscustomobject]@{ Ok = $ok; Changed = $changed; Missing = $missing; Detail = "" }
}

# ------------------------------------------------------------------ state transitions
function Test-GdafPrecondition {
    param([string]$Name, $Task, [string]$GdafRoot, [hashtable]$Args2)
    switch ($Name) {
        "reason" {
            if ([string]::IsNullOrWhiteSpace($Args2.Reason)) { throw "A -Reason is required for this transition." }
        }
        "validation_ref" {
            if ([string]::IsNullOrWhiteSpace($Args2.ValidationRef)) { throw "-ValidationRef (validation report/manifest reference) is required." }
        }
        "change_ref" {
            if ($Args2.ChangeRef -notmatch '^([0-9a-fA-F]{7,40}|PR[#-]?\d+|https://\S+)\z') { throw "-ChangeRef must be a commit hash (7-40 hex), PR#N or an https URL (GDAF-WF-002)." }
        }
        "evidence" {
            if ([string]::IsNullOrWhiteSpace($Args2.EvidenceRef)) { throw "-EvidenceRef is required: a file under 06_Test_Evidence (GDAF-WF-003: no evidence, no VERIFIED)." }
            $why = Test-GdafUnsafeRelativePath $Args2.EvidenceRef
            if ($why) { throw "EvidenceRef rejected: $why" }
            $evRoot = Join-GdafPath $GdafRoot @("06_Test_Evidence")
            $full = Get-GdafFullInside $evRoot $Args2.EvidenceRef
            if (-not $full) { throw "EvidenceRef must resolve inside 06_Test_Evidence." }
            if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { throw "Evidence file not found: $($Args2.EvidenceRef)" }
        }
        "context_ready" {
            if (-not $Task.context.current_manifest) { throw "No context manifest. Run New-GDAFManifest first." }
            if ([int]$Task.context.built_at_seq -le [int]$Task.state_entered_seq) { throw "The manifest is older than the current state. Rebuild it with New-GDAFManifest before preparing." }
        }
        "handoff_ready" {
            if ($Task.provider -ceq "None") { throw "Task has Provider None; nothing to hand off." }
            if ($Task.data_class -ceq "CONFIDENTIAL" -and $Task.provider -cne "Local_AI") { throw "CONFIDENTIAL data may not go to an external provider without a separate approval (GDAF-GOV-004 section 4). Use Local_AI or reclassify through a new Task." }
            $g2 = Get-GdafOpenGate $Task "G2"
            if (-not $g2) { throw "G2 decision is missing." }
            if ([string]$g2.context_hash -ne [string]$Task.context.context_hash) { throw "G2 was recorded for a different context. Record G2 again after rebuilding the manifest." }
            $chk = Test-GdafManifestIntegrity $GdafRoot $Task $null
            if (-not $chk.Ok) { throw ("Context changed since the manifest was built (changed: " + ($chk.Changed -join ", ") + "; missing: " + ($chk.Missing -join ", ") + "). Rebuild the manifest and record G2 again.") }
        }
        default { throw "Unknown precondition: $Name" }
    }
}
function Invoke-GdafTransition {
    param(
        [string]$GdafRoot, [string]$TaskId, [string]$To, [string]$Actor, [string]$Reason, [string]$EvidenceRef,
        [string]$ChangeRef, [string]$ValidationRef, [string]$Approver, [switch]$HumanConfirmed
    )
    $To = $To.ToUpperInvariant()
    if ($script:GdafStates -cnotcontains $To) { throw "Unknown state: $To" }
    $task = Read-GdafTask $GdafRoot $TaskId
    if ($task.closed) { throw "Task is closed." }
    $from = [string]$task.state
    if ($script:GdafTerminalStates -contains $from) { throw "State $from is final." }
    if ($task.pause.active -and $To -cne "CANCELLED") { throw "Task is paused. Resume it first (Set-GDAFTaskPause -Action Resume)." }
    $leak = Find-GdafSecretPattern ($Reason + "`n" + $ChangeRef + "`n" + $ValidationRef)
    if ($leak) { throw "Reason/refs look like they contain a credential ($leak)." }

    $rule = $null
    $humanOnly = $false
    if ($To -ceq "BLOCKED") {
        if ($from -ceq "BLOCKED") { throw "Task is already BLOCKED." }
        $humanOnly = $true
        $rule = [pscustomobject]@{ From = $from; To = "BLOCKED"; Gates = @(); Pre = @("reason") }
    } elseif ($To -ceq "CANCELLED") {
        $humanOnly = $true
        $rule = [pscustomobject]@{ From = $from; To = "CANCELLED"; Gates = @(); Pre = @("reason") }
    } elseif ($from -ceq "BLOCKED") {
        if ([string]$task.blocked_from -cne $To) { throw ("BLOCKED can return only to " + $task.blocked_from + " or go to CANCELLED.") }
        $humanOnly = $true
        $rule = [pscustomobject]@{ From = "BLOCKED"; To = $To; Gates = @(); Pre = @("reason") }
    } else {
        foreach ($t in $script:GdafTransitions) { if ($t.From -ceq $from -and $t.To -ceq $To) { $rule = $t; break } }
    }
    if (-not $rule) {
        $allowed = @(($script:GdafTransitions | Where-Object { $_.From -ceq $from } | ForEach-Object { $_.To }) + @("BLOCKED", "CANCELLED"))
        throw ("Transition $from -> $To is not allowed (GDAF-WF-002). Allowed from ${from}: " + ($allowed -join ", "))
    }
    if ($humanOnly) {
        if (-not $HumanConfirmed) { throw "BLOCKED / CANCELLED / unblock are human decisions and need explicit confirmation." }
        Assert-GdafHumanName $Approver "Approver"
    }

    # gates: each required decision must exist, be unused and match
    $used = @()
    foreach ($req in @($rule.Gates)) {
        $parts = $req.Split("=")
        $g = Get-GdafOpenGate $task $parts[0]
        if (-not $g) { throw ("Gate " + $parts[0] + " (" + $script:GdafGateNames[$parts[0]] + ") has no open decision. Record it with Set-GDAFTaskGate first.") }
        if ([string]$g.decision -cne $parts[1]) { throw ("Gate " + $parts[0] + " latest decision is " + $g.decision + "; this transition needs " + $parts[1] + ".") }
        $used += $g
    }
    $args2 = @{ Reason = $Reason; EvidenceRef = $EvidenceRef; ChangeRef = $ChangeRef; ValidationRef = $ValidationRef }
    foreach ($pre in @($rule.Pre)) { Test-GdafPrecondition $pre $task $GdafRoot $args2 }

    # effects
    $gateLabel = (($rule.Gates | ForEach-Object { $_.Split("=")[0] }) -join "+")
    $detail = "to=" + $To
    if ($Reason) { $detail += "; reason=" + $Reason }
    if ($ChangeRef) { $detail += "; change=" + $ChangeRef }
    if ($ValidationRef) { $detail += "; validation=" + $ValidationRef }
    if ($EvidenceRef) { $detail += "; evidence=" + $EvidenceRef }
    $who = $Actor
    if ($humanOnly) { $who = $Approver; $detail += "; by=" + $Approver }
    if ($To -ceq "PREPARED") {
        $sb = Join-GdafPath $GdafRoot @("05_Sandbox", $TaskId)
        if (-not (Test-Path -LiteralPath $sb)) { New-Item -ItemType Directory -Path $sb -Force | Out-Null }
    }
    if ($To -ceq "BLOCKED") { $task.blocked_from = $from }
    if ($from -ceq "BLOCKED") { $task.blocked_from = $null }
    if ($To -ceq "CANCELLED" -and $task.pause.active) { $task.pause.active = $false }
    if ($To -ceq "VERIFIED" -or $To -ceq "FAILED_VERIFICATION") {
        $evFull = Get-GdafFullInside (Join-GdafPath $GdafRoot @("06_Test_Evidence")) $EvidenceRef
        $evHash = Get-GdafSha256Bytes ([System.IO.File]::ReadAllBytes($evFull))
        $res = "PASS"
        if ($To -ceq "FAILED_VERIFICATION") { $res = "FAIL" }
        Add-GdafItem $task "test_evidence" ([pscustomobject]@{ ref = $EvidenceRef; sha256 = $evHash; result = $res; date = (Get-GdafNow) })
    }
    if ($To -ceq "VALIDATED") {
        Add-GdafItem $task "validation_results" ([pscustomobject]@{ ref = $ValidationRef; result = "PASS"; date = (Get-GdafNow); actor = $Actor })
    }
    if ($To -ceq "FAILED_VALIDATION") {
        Add-GdafItem $task "validation_results" ([pscustomobject]@{ ref = $ValidationRef; result = "FAIL"; date = (Get-GdafNow); actor = $Actor })
    }
    if ($To -ceq "INTEGRATED") {
        Add-GdafItem $task "decisions" ([pscustomobject]@{ type = "INTEGRATION"; ref = $ChangeRef; date = (Get-GdafNow) })
    }
    $task.state = $To
    $seq = Write-GdafEvent -GdafRoot $GdafRoot -Task $task -EventName "STATE_CHANGED" -Actor $who -From $from -To $To -Gate $gateLabel -Detail $detail
    $task.state_entered_seq = $seq
    # approvals never carry across states: used ones are marked USED, the rest EXPIRED
    foreach ($a in @($task.approvals | Where-Object { $null -ne $_ -and $null -eq $_.consumed_by_seq })) {
        $isUsed = $false
        foreach ($u in $used) { if ([int]$u.seq -eq [int]$a.seq) { $isUsed = $true } }
        $a.consumed_by_seq = $seq
        if ($isUsed) { $a.outcome = "USED" } else { $a.outcome = "EXPIRED" }
    }
    Save-GdafTask $GdafRoot $task
    return $task
}

# ------------------------------------------------------------------ pause / resume (free-tier limits, GDAF-WF-003)
function Get-GdafGovernanceHash {
    param([string]$GdafRoot)
    $gov = Join-GdafPath $GdafRoot @("00_Governance")
    if (-not (Test-Path -LiteralPath $gov)) { return $script:GdafZeroHash }
    $lines = @()
    foreach ($f in (Get-ChildItem -LiteralPath $gov -Recurse -File -Filter "*.md" -Force | Sort-Object FullName)) {
        $lines += ((Get-GdafRelative $gov $f.FullName) + ":" + (Get-GdafSha256Bytes ([System.IO.File]::ReadAllBytes($f.FullName))))
    }
    return (Get-GdafSha256Text ($lines -join "`n"))
}
function Set-GdafTaskPause {
    param(
        [string]$GdafRoot, [string]$TaskId, [string]$Action, [string]$Actor, [string]$Reason, [string]$ResumeCondition,
        [string]$ResumeNotes, [switch]$AcknowledgeContextChange, [switch]$AcknowledgePolicyChange
    )
    $task = Read-GdafTask $GdafRoot $TaskId
    if ($task.closed) { throw "Task is closed." }
    $state = [string]$task.state
    $Action = Get-GdafCanonicalValue @("Pause", "Resume") $Action
    if ($Action -ceq "Pause") {
        if ($task.pause.active) { throw "Task is already paused." }
        if (($script:GdafTerminalStates -contains $state) -or $state -ceq "BLOCKED") { throw "Cannot pause a task in state $state." }
        if ([string]::IsNullOrWhiteSpace($Reason)) { throw "-Reason is required (for example: Claude Free limit reached)." }
        if ([string]::IsNullOrWhiteSpace($ResumeCondition)) { throw "-ResumeCondition is required (for example: limit resets tomorrow)." }
        $leak = Find-GdafSecretPattern ($Reason + "`n" + $ResumeCondition)
        if ($leak) { throw "Text looks like it contains a credential ($leak)." }
        $task.pause.active = $true
        $task.pause.since = Get-GdafNow
        $task.pause.reason = $Reason
        $task.pause.resume_condition = $ResumeCondition
        $task.pause.state_at_pause = $state
        $task.pause.governance_hash = Get-GdafGovernanceHash $GdafRoot
        [void](Write-GdafEvent -GdafRoot $GdafRoot -Task $task -EventName "TASK_PAUSED" -Actor $Actor -From $state -To "" -Gate "" -Detail ("reason=" + $Reason + "; resume when: " + $ResumeCondition))
        Save-GdafTask $GdafRoot $task
        return $task
    }
    if ($Action -ceq "Resume") {
        if (-not $task.pause.active) { throw "Task is not paused." }
        if ([string]::IsNullOrWhiteSpace($ResumeNotes)) { throw "-ResumeNotes is required: state what you re-checked (policy version, approvals still valid, context)." }
        $govNow = Get-GdafGovernanceHash $GdafRoot
        $policyChanged = ($govNow -ne [string]$task.pause.governance_hash)
        if ($policyChanged -and -not $AcknowledgePolicyChange) { throw "Governance documents changed while the task was paused. Review them, then resume with -AcknowledgePolicyChange." }
        $ctxChanged = $false
        if ($task.context.current_manifest) {
            $chk = Test-GdafManifestIntegrity $GdafRoot $task $null
            $ctxChanged = (-not $chk.Ok)
            if ($ctxChanged -and -not $AcknowledgeContextChange) { throw ("Context files changed while paused (" + (($chk.Changed + $chk.Missing) -join ", ") + "). Rebuild the manifest if the task is before HANDED_OFF, or resume with -AcknowledgeContextChange after impact review.") }
        }
        $task.pause.active = $false
        [void](Write-GdafEvent -GdafRoot $GdafRoot -Task $task -EventName "TASK_RESUMED" -Actor $Actor -From $state -To "" -Gate "" -Detail ("notes=" + $ResumeNotes + "; policy_changed=" + $policyChanged + "; context_changed=" + $ctxChanged))
        Save-GdafTask $GdafRoot $task
        return $task
    }
    throw "Action must be Pause or Resume."
}

# ------------------------------------------------------------------ closure (gate G8)
function Close-GdafTask {
    param([string]$GdafRoot, [string]$TaskId, [string]$Actor)
    $task = Read-GdafTask $GdafRoot $TaskId
    if ($task.closed) { throw "Task is already closed." }
    if ($script:GdafTerminalStates -cnotcontains [string]$task.state) { throw ("Only INTEGRATED or CANCELLED tasks can be closed (task is " + $task.state + ").") }
    $g8 = Get-GdafOpenGate $task "G8"
    if (-not $g8) { throw "G8 (Closure) has no open decision. Record it with Set-GDAFTaskGate first." }
    $chk = Test-GdafAudit $GdafRoot $TaskId
    if (-not $chk.Ok) { throw ("Audit log failed verification; refusing to close: " + ($chk.Errors -join " | ")) }
    $seq = Write-GdafEvent -GdafRoot $GdafRoot -Task $task -EventName "TASK_CLOSED" -Actor $Actor -From ([string]$task.state) -To "" -Gate "G8" -Detail ("final=" + $task.state)
    $g8.consumed_by_seq = $seq
    $g8.outcome = "USED"
    $task.closed = $true
    $task.closed_at = Get-GdafNow
    Save-GdafTask $GdafRoot $task
    return $task
}
