<#
.SYNOPSIS
  GDAF P2 - Record a HUMAN gate decision (G1..G8) for a Task.
.DESCRIPTION
  Records who decided, what, for which scope/artifact (GDAF-WF-004). The decision is bound to the Task
  and the current state, and expires when the state changes. You must type the Task ID to confirm;
  the script refuses to run when input is redirected, so decisions cannot be scripted.
  AI/agent names are refused as approver (no self-approval).
  Compatible with Windows PowerShell 5.1 (ASCII-only source).
.EXAMPLE
  .\scripts\Set-GDAFTaskGate.ps1 -TaskId GDAF-20261220-0001 -Gate G1 -Decision APPROVED `
      -Approver "Loc" -ScopeRef "Task scope as written in TASK.md"
#>
param(
    [Parameter(Mandatory = $true)][string]$TaskId,
    [Parameter(Mandatory = $true)][ValidateSet("G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8")][string]$Gate,
    [Parameter(Mandatory = $true)][ValidateSet("APPROVED", "REJECTED", "REVISION_REQUIRED", "FAILED")][string]$Decision,
    [Parameter(Mandatory = $true)][string]$Approver,
    [Parameter(Mandatory = $true)][string]$ScopeRef,
    [string]$Notes = "",
    [string]$GdafRoot = "C:\GDAF"
)

$ErrorActionPreference = "Stop"
. (Join-Path (Join-Path $PSScriptRoot "lib") "GDAF.Core.ps1")

try {
    Assert-GdafHumanName $Approver "Approver"
    $t = Read-GdafTask $GdafRoot $TaskId
    $summary = "Gate $Gate ($($script:GdafGateNames[$Gate])) decision $Decision on $TaskId [state $($t.state)]`n  Approver : $Approver`n  Scope/ref: $ScopeRef"
    if (-not (Confirm-GdafHuman $summary $TaskId)) { Write-Host "Cancelled. Nothing was recorded."; exit 1 }
    $rec = Add-GdafGateDecision -GdafRoot $GdafRoot -TaskId $TaskId -Gate $Gate -Decision $Decision -Approver $Approver -ScopeRef $ScopeRef -Notes $Notes -HumanConfirmed
    Write-Host "[OK] Recorded $($rec.gate) $($rec.decision) by $($rec.approver) (audit event #$($rec.seq))" -ForegroundColor Green
    Write-Host "     Now run Set-GDAFTaskState.ps1 to apply the transition that needs this gate."
    exit 0
} catch {
    Write-Host ("[ERROR] " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
