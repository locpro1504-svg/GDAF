<#
.SYNOPSIS
  GDAF P2 - Pause / resume a Task (for example when a free-tier limit is reached).
.DESCRIPTION
  Pause stores the reason, the resume condition and a hash of the governance documents.
  Resume re-checks: governance documents unchanged, manifest files unchanged. If something changed you must
  review it and pass -AcknowledgePolicyChange / -AcknowledgeContextChange (GDAF-WF-003 pause/resume rules).
  Compatible with Windows PowerShell 5.1 (ASCII-only source).
.EXAMPLE
  .\scripts\Set-GDAFTaskPause.ps1 -TaskId GDAF-20261220-0001 -Action Pause -Reason "Claude Free limit" -ResumeCondition "Limit resets tomorrow"
  .\scripts\Set-GDAFTaskPause.ps1 -TaskId GDAF-20261220-0001 -Action Resume -ResumeNotes "Policy v0.1.1 unchanged, G2 still valid"
#>
param(
    [Parameter(Mandatory = $true)][string]$TaskId,
    [Parameter(Mandatory = $true)][ValidateSet("Pause", "Resume")][string]$Action,
    [string]$Reason = "",
    [string]$ResumeCondition = "",
    [string]$ResumeNotes = "",
    [switch]$AcknowledgeContextChange,
    [switch]$AcknowledgePolicyChange,
    [string]$Actor = $env:USERNAME,
    [string]$GdafRoot = "C:\GDAF"
)

$ErrorActionPreference = "Stop"
. (Join-Path (Join-Path $PSScriptRoot "lib") "GDAF.Core.ps1")

try {
    if ([string]::IsNullOrWhiteSpace($Actor)) { $Actor = [Environment]::UserName }
    $t = Set-GdafTaskPause -GdafRoot $GdafRoot -TaskId $TaskId -Action $Action -Actor $Actor -Reason $Reason -ResumeCondition $ResumeCondition -ResumeNotes $ResumeNotes -AcknowledgeContextChange:$AcknowledgeContextChange -AcknowledgePolicyChange:$AcknowledgePolicyChange
    if ($t.pause.active) { Write-Host "[OK] $TaskId paused in state $($t.state). Resume when: $($t.pause.resume_condition)" -ForegroundColor Yellow }
    else { Write-Host "[OK] $TaskId resumed in state $($t.state)" -ForegroundColor Green }
    exit 0
} catch {
    Write-Host ("[ERROR] " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
