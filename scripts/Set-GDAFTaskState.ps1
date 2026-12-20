<#
.SYNOPSIS
  GDAF P2 - Move a Task to the next state (GDAF-WF-002 state machine).
.DESCRIPTION
  Refuses any transition not defined in WF-002, any transition whose gates have no open decision,
  and any transition whose preconditions are not met (manifest, evidence, change reference...).
  BLOCKED, CANCELLED and unblocking are human decisions: -Approver and an interactive confirmation are required.
  Compatible with Windows PowerShell 5.1 (ASCII-only source).
.EXAMPLE
  .\scripts\Set-GDAFTaskState.ps1 -TaskId GDAF-20261220-0001 -To APPROVED
  .\scripts\Set-GDAFTaskState.ps1 -TaskId GDAF-20261220-0001 -To CANCELLED -Approver "Loc" -Reason "Out of scope"
#>
param(
    [Parameter(Mandatory = $true)][string]$TaskId,
    [Parameter(Mandatory = $true)][string]$To,
    [string]$Reason = "",
    [string]$EvidenceRef = "",
    [string]$ChangeRef = "",
    [string]$ValidationRef = "",
    [string]$Approver = "",
    [string]$Actor = $env:USERNAME,
    [string]$GdafRoot = "C:\GDAF"
)

$ErrorActionPreference = "Stop"
. (Join-Path (Join-Path $PSScriptRoot "lib") "GDAF.Core.ps1")

try {
    if ([string]::IsNullOrWhiteSpace($Actor)) { $Actor = [Environment]::UserName }
    $t = Read-GdafTask $GdafRoot $TaskId
    $human = (($To -ieq "BLOCKED") -or ($To -ieq "CANCELLED") -or ([string]$t.state -ceq "BLOCKED"))
    $res = $null
    if ($human) {
        Assert-GdafHumanName $Approver "Approver"
        $summary = "Human decision: $TaskId  $($t.state) -> $($To.ToUpperInvariant())`n  Approver: $Approver`n  Reason  : $Reason"
        if (-not (Confirm-GdafHuman $summary $TaskId)) { Write-Host "Cancelled. Nothing was changed."; exit 1 }
        $res = Invoke-GdafTransition -GdafRoot $GdafRoot -TaskId $TaskId -To $To -Actor $Actor -Reason $Reason -EvidenceRef $EvidenceRef -ChangeRef $ChangeRef -ValidationRef $ValidationRef -Approver $Approver -HumanConfirmed
    } else {
        $res = Invoke-GdafTransition -GdafRoot $GdafRoot -TaskId $TaskId -To $To -Actor $Actor -Reason $Reason -EvidenceRef $EvidenceRef -ChangeRef $ChangeRef -ValidationRef $ValidationRef
    }
    Write-Host "[OK] $TaskId is now $($res.state)" -ForegroundColor Green
    Write-Host ("     Next: " + $script:GdafNextAction[[string]$res.state])
    exit 0
} catch {
    Write-Host ("[ERROR] " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
