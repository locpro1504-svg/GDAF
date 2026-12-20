<#
.SYNOPSIS
  GDAF P2 - Close a Task after G8 (writes the TASK_CLOSED audit event; the state does not change).
.DESCRIPTION
  Requires state INTEGRATED or CANCELLED, an open G8 decision recorded by a human, and a clean audit chain.
  A closed Task accepts no further changes. Compatible with Windows PowerShell 5.1 (ASCII-only source).
#>
param(
    [Parameter(Mandatory = $true)][string]$TaskId,
    [string]$Actor = $env:USERNAME,
    [string]$GdafRoot = "C:\GDAF"
)

$ErrorActionPreference = "Stop"
. (Join-Path (Join-Path $PSScriptRoot "lib") "GDAF.Core.ps1")

try {
    if ([string]::IsNullOrWhiteSpace($Actor)) { $Actor = [Environment]::UserName }
    $t = Close-GdafTask -GdafRoot $GdafRoot -TaskId $TaskId -Actor $Actor
    Write-Host "[OK] $TaskId closed (final state $($t.state))" -ForegroundColor Green
    exit 0
} catch {
    Write-Host ("[ERROR] " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
