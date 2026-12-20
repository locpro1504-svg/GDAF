<#
.SYNOPSIS
  GDAF P2 - Create a Task (gate G0 Intake). State starts at PROPOSED.
.DESCRIPTION
  Creates 03_Task_Manager\<TaskID>\task.json, audit.jsonl and TASK.md.
  Creating a Task is NOT an approval: G1 must still be recorded by the Human Project Owner.
  Compatible with Windows PowerShell 5.1 (ASCII-only source).
.EXAMPLE
  .\scripts\New-GDAFTask.ps1 -Title "Inventory system" -Objective "Add a basic inventory" `
      -TaskType CODE -Agent "Gameplay Programmer" -PermissionLevel P3 -ChangeClass CODE `
      -ScopeIn "scripts/inventory.gd" -AcceptanceCriteria "Add/remove item works" -ContextRefs "docs/design.md"
#>
param(
    [Parameter(Mandatory = $true)][string]$Title,
    [Parameter(Mandatory = $true)][string]$Objective,
    [Parameter(Mandatory = $true)][ValidateSet("PLANNING", "CODE", "DEBUG", "DOCUMENTATION", "IMPACT_ANALYSIS")][string]$TaskType,
    [Parameter(Mandatory = $true)][ValidateSet("Project Planner", "Task Analyst", "Game Designer", "Technical Architect", "Gameplay Programmer", "Code Reviewer", "Test Engineer", "Impact Analyst", "Orchestrator")][string]$Agent,
    [Parameter(Mandatory = $true)][string[]]$ScopeIn,
    [Parameter(Mandatory = $true)][string[]]$AcceptanceCriteria,
    [string[]]$ScopeOut = @(),
    [string[]]$Dependencies = @(),
    [string[]]$ContextRefs = @(),
    [ValidateSet("Claude_Manual", "Local_AI", "Cloud_API_Optional", "Other_Manual", "None")][string]$Provider = "Claude_Manual",
    [ValidateSet("P0", "P1", "P2", "P3")][string]$PermissionLevel = "P2",
    [ValidateSet("PUBLIC", "PROJECT", "CONFIDENTIAL")][string]$DataClass = "PROJECT",
    [ValidateSet("LOW", "MEDIUM", "HIGH", "CRITICAL")][string]$Risk = "LOW",
    [ValidateSet("DOC", "CODE", "CONFIG", "ASSET", "GOV", "RELEASE")][string]$ChangeClass,
    [string]$ProjectId = "GDAF",
    [string]$Requester = $env:USERNAME,
    [string]$Owner = "Human Project Owner",
    [string]$GdafRoot = "C:\GDAF"
)

$ErrorActionPreference = "Stop"
. (Join-Path (Join-Path $PSScriptRoot "lib") "GDAF.Core.ps1")

try {
    $actor = $Requester
    if ([string]::IsNullOrWhiteSpace($actor)) { $actor = [Environment]::UserName }
    $t = New-GdafTask -GdafRoot $GdafRoot -Title $Title -Objective $Objective -ProjectId $ProjectId -TaskType $TaskType `
        -Requester $actor -Owner $Owner -ScopeIn $ScopeIn -ScopeOut $ScopeOut -Dependencies $Dependencies `
        -AcceptanceCriteria $AcceptanceCriteria -ContextRefs $ContextRefs -Agent $Agent -Provider $Provider `
        -PermissionLevel $PermissionLevel -DataClass $DataClass -Risk $Risk -ChangeClass $ChangeClass -Actor $actor
    Write-Host "[OK] Task created: $($t.id)  (state PROPOSED)" -ForegroundColor Green
    if ($t.change_id) { Write-Host "     Change ID: $($t.change_id)" }
    Write-Host "     Folder: 03_Task_Manager\$($t.id)"
    if ($Risk -eq "HIGH" -or $Risk -eq "CRITICAL") { Write-Host "[WARN] Risk ${Risk}: the Owner should review scope and rollback plan before G1." -ForegroundColor Yellow }
    if ($Provider -eq "Cloud_API_Optional") { Write-Host "[WARN] Cloud_API_Optional: confirm free quota, terms and cost before G2 (GDAF-GOV-002)." -ForegroundColor Yellow }
    Write-Host "Next: Set-GDAFTaskGate.ps1 -TaskId $($t.id) -Gate G1 ... (human decision), then Set-GDAFTaskState.ps1 -To APPROVED"
    exit 0
} catch {
    Write-Host ("[ERROR] " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
