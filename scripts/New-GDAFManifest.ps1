<#
.SYNOPSIS
  GDAF P2 - Build the context file manifest for a Task (GDAF-CC-003 section 1, GDAF-GOV-004 section 2/3).
.DESCRIPTION
  Selects only the files you name (or the Task's ContextRefs), rejects absolute paths, '..' and symlinks,
  excludes secrets (.env, keys, tokens, credentials, browser data), binaries, oversized files and files whose
  content looks like a credential, then records size and SHA-256 of each included file.
  Writes 03_Task_Manager\<TaskID>\manifests\Mnnn.json. Older manifests are kept (audit trail).
  It does not copy or send anything anywhere. Compatible with Windows PowerShell 5.1 (ASCII-only source).
.EXAMPLE
  .\scripts\New-GDAFManifest.ps1 -TaskId GDAF-20261220-0001 -ProjectRoot C:\Games\MyGame -Paths "scripts\inventory.gd","docs\design.md"
#>
param(
    [Parameter(Mandatory = $true)][string]$TaskId,
    [string]$ProjectRoot = "",
    [string[]]$Paths = @(),
    [string]$ExpectedTarget = "",
    [int]$MaxFileKB = 256,
    [int]$MaxTotalKB = 1024,
    [string]$Actor = $env:USERNAME,
    [string]$GdafRoot = "C:\GDAF"
)

$ErrorActionPreference = "Stop"
. (Join-Path (Join-Path $PSScriptRoot "lib") "GDAF.Core.ps1")

try {
    if ([string]::IsNullOrWhiteSpace($Actor)) { $Actor = [Environment]::UserName }
    $r = New-GdafManifest -GdafRoot $GdafRoot -TaskId $TaskId -ProjectRoot $ProjectRoot -Paths $Paths -ExpectedTarget $ExpectedTarget -MaxFileKB $MaxFileKB -MaxTotalKB $MaxTotalKB -Actor $Actor
    Write-Host "[OK] Manifest $($r.Manifest): $($r.Included) file(s) included, $($r.Excluded) excluded. Status: $($r.Status)" -ForegroundColor Green
    Write-Host "     Context hash: $($r.ContextHash)"
    foreach ($x in $r.ExcludedList) { Write-Host ("     excluded: " + $x.path + "  (" + $x.reason + ")") -ForegroundColor DarkGray }
    if ($r.SecretSuspected -gt 0) { Write-Host "[WARN] $($r.SecretSuspected) file(s) look like they contain credentials. They were NOT included. Review them and rotate any real secret." -ForegroundColor Yellow }
    if ($r.Included -gt 0 -and $ProjectRoot -and ([System.IO.Path]::GetFullPath($ProjectRoot).TrimEnd('\', '/') -ine [System.IO.Path]::GetFullPath($GdafRoot).TrimEnd('\', '/'))) {
        Write-Host "[WARN] ProjectRoot is outside GDAF: its absolute path is stored in the manifest (tracked by Git). Check it contains no personal data." -ForegroundColor Yellow
    }
    exit 0
} catch {
    Write-Host ("[ERROR] " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
