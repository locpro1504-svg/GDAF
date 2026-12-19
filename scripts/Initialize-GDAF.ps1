[CmdletBinding()]
param(
    [string]$GdafRoot = "C:\GDAF"
)

$ErrorActionPreference = "Stop"

Write-Host "GDAF P0 initialization" -ForegroundColor Cyan
Write-Host "Target: $GdafRoot"

$folders = @(
    "00_Governance",
    "01_Project_Knowledge",
    "02_AI_Framework",
    "02_AI_Framework\Orchestrator",
    "02_AI_Framework\Agents",
    "02_AI_Framework\Skills",
    "02_AI_Framework\Templates",
    "02_AI_Framework\Workflows",
    "02_AI_Framework\AI_Connectors",
    "02_AI_Framework\AI_Connectors\Claude",
    "02_AI_Framework\AI_Connectors\Local_AI",
    "03_Task_Manager",
    "04_Workspace",
    "04_Workspace\Incoming",
    "04_Workspace\Prepared",
    "04_Workspace\Review",
    "04_Workspace\Rejected",
    "05_Sandbox",
    "06_Test_Evidence",
    "07_Logs",
    "08_Release",
    "tools"
)

if (-not (Test-Path -LiteralPath $GdafRoot)) {
    New-Item -ItemType Directory -Path $GdafRoot -Force | Out-Null
}

foreach ($folder in $folders) {
    $path = Join-Path $GdafRoot $folder
    New-Item -ItemType Directory -Path $path -Force | Out-Null
}

$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
$pyCommand = Get-Command py -ErrorAction SilentlyContinue
$pythonExe = $null

if ($pythonCommand) {
    $pythonExe = $pythonCommand.Source
} elseif ($pyCommand) {
    $pythonExe = $pyCommand.Source
}

if (-not $pythonExe) {
    Write-Warning "Python launcher not found. Folders created; install Python 3.11+ and rerun."
} else {
    $venvPath = Join-Path $GdafRoot ".venv"
    if (-not (Test-Path -LiteralPath $venvPath)) {
        if ($pythonExe -match "\\py.exe$") {
            & $pythonExe -3 -m venv $venvPath
        } else {
            & $pythonExe -m venv $venvPath
        }
        if ($LASTEXITCODE -ne 0) {
            throw "Virtual environment creation failed with exit code $LASTEXITCODE"
        }
    } else {
        Write-Host "Existing .venv detected; leaving it unchanged."
    }
}

Write-Host ""
Write-Host "Initialization complete. No software was installed and no Git repository was created." -ForegroundColor Green
Write-Host "Next: .\scripts\Test-GDAFEnvironment.ps1"
