<#
.SYNOPSIS
  GDAF P2 - Read-only task queue, task details and audit verification.
.DESCRIPTION
  No parameter : list all tasks.
  -Queue       : open (non-terminal) tasks with the next required action.
  -State X     : filter by state.
  -Id X        : show one task (add -Audit to list audit events).
  -Verify      : verify audit hash chain of -Id, or of every task when -Id is omitted.
  Never modifies any file. Compatible with Windows PowerShell 5.1 (ASCII-only source).
#>
param(
    [string]$Id,
    [string]$State,
    [switch]$Queue,
    [switch]$Audit,
    [switch]$Verify,
    [string]$GdafRoot = "C:\GDAF"
)

$ErrorActionPreference = "Stop"
. (Join-Path (Join-Path $PSScriptRoot "lib") "GDAF.Core.ps1")

try {
    if ($Verify) {
        $ids = @()
        if ($Id) { $ids = @($Id) } else { $ids = @(Get-GdafAllTasks $GdafRoot | ForEach-Object { $_.id }) }
        $bad = 0
        foreach ($tid in $ids) {
            $r = Test-GdafAudit $GdafRoot $tid
            if ($r.Ok) { Write-Host ("[PASS] " + $tid + " audit OK (" + $r.Events + " events)") -ForegroundColor Green }
            else { $bad++; Write-Host ("[FAIL] " + $tid) -ForegroundColor Red; foreach ($e in $r.Errors) { Write-Host ("       " + $e) -ForegroundColor Red } }
        }
        if ($ids.Count -eq 0) { Write-Host "No tasks found." }
        if ($bad -gt 0) { exit 1 }
        exit 0
    }
    if ($Id) {
        $t = Read-GdafTask $GdafRoot $Id
        Write-Host ("Task " + $t.id + " - " + $t.title) -ForegroundColor Cyan
        Write-Host ("  State: " + $t.state + "   Paused: " + $t.pause.active + "   Closed: " + $t.closed)
        Write-Host ("  Agent: " + $t.agent + "   Provider: " + $t.provider + "   Permission: " + $t.permission_level + "   Data: " + $t.data_class + "   Risk: " + $t.risk)
        if ($t.change_id) { Write-Host ("  Change: " + $t.change_id + " (" + $t.change_class + ")") }
        Write-Host ("  Next: " + $script:GdafNextAction[[string]$t.state])
        if ($t.pause.active) { Write-Host ("  PAUSED since " + $t.pause.since + ": " + $t.pause.reason + " | resume when: " + $t.pause.resume_condition) -ForegroundColor Yellow }
        Write-Host "  Approvals:"
        foreach ($a in @($t.approvals | Where-Object { $null -ne $_ })) {
            $o = "OPEN"; if ($a.outcome) { $o = $a.outcome }
            Write-Host ("    " + $a.gate + " " + $a.decision + " by " + $a.approver + " [" + $o + "] ref=" + $a.scope_ref)
        }
        if ($Audit) {
            Write-Host "  Audit events:"
            foreach ($e in @(Read-GdafEvents $GdafRoot $t.id)) { Write-Host ("    #" + $e.seq + " " + $e.ts + " " + $e.event + " " + $e.from + "->" + $e.to + " " + $e.gate + " by " + $e.actor + " | " + $e.detail) }
        }
        exit 0
    }
    $all = @(Get-GdafAllTasks $GdafRoot)
    if ($State) { $all = @($all | Where-Object { $_.state -ieq $State }) }
    if ($Queue) { $all = @($all | Where-Object { ($script:GdafTerminalStates -cnotcontains [string]$_.state) -and (-not $_.closed) }) }
    if ($all.Count -eq 0) { Write-Host "No tasks."; exit 0 }
    foreach ($t in $all) {
        $flag = ""
        if ($t.pause.active) { $flag = " [PAUSED]" }
        if ($t.closed) { $flag = " [CLOSED]" }
        Write-Host ($t.id + "  " + $t.state.PadRight(19) + " " + $t.permission_level + " " + $t.risk.PadRight(8) + " " + $t.title + $flag)
        if ($Queue) { Write-Host ("      next: " + $script:GdafNextAction[[string]$t.state]) -ForegroundColor DarkGray }
    }
    exit 0
} catch {
    Write-Host ("[ERROR] " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
