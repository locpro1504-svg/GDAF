[CmdletBinding()]
param(
    [string]$GdafRoot = "C:\GDAF"
)

$ErrorActionPreference = "Continue"
$script:Failures = 0

function Test-CommandVersion {
    param(
        [string]$Label,
        [string]$Command,
        [string[]]$Arguments = @("--version"),
        [switch]$Optional
    )
    $cmd = Get-Command $Command -ErrorAction SilentlyContinue
    if (-not $cmd) {
        $status = if ($Optional) { "OPTIONAL / NOT FOUND" } else { "FAIL" }
        Write-Host ("[{0}] {1}: command not found" -f $status, $Label)
        if (-not $Optional) { $script:Failures++ }
        return
    }
    try {
        $output = & $cmd.Source @Arguments 2>&1 | Select-Object -First 1
        Write-Host ("[PASS] {0}: {1}" -f $Label, $output)
    } catch {
        Write-Host ("[FAIL] {0}: {1}" -f $Label, $_.Exception.Message)
        if (-not $Optional) { $script:Failures++ }
    }
}

Write-Host "GDAF P0 environment verification" -ForegroundColor Cyan

# Python version: prefer python, then py launcher.
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
$pyCmd = Get-Command py -ErrorAction SilentlyContinue
$pythonOk = $false

if ($pythonCmd) {
    $v = & $pythonCmd.Source -c "import sys; print('%d.%d.%d' % sys.version_info[:3])" 2>$null
    if ($LASTEXITCODE -eq 0) {
        $parts = $v.Trim().Split(".") | ForEach-Object { [int]$_ }
        $pythonOk = ($parts[0] -gt 3) -or ($parts[0] -eq 3 -and $parts[1] -ge 11)
        if ($pythonOk) { Write-Host "[PASS] Python: $v" } else { Write-Host "[FAIL] Python 3.11+ required; found $v"; $script:Failures++ }
    }
} elseif ($pyCmd) {
    $v = & $pyCmd.Source -3 -c "import sys; print('%d.%d.%d' % sys.version_info[:3])" 2>$null
    if ($LASTEXITCODE -eq 0) {
        $parts = $v.Trim().Split(".") | ForEach-Object { [int]$_ }
        $pythonOk = ($parts[0] -gt 3) -or ($parts[0] -eq 3 -and $parts[1] -ge 11)
        if ($pythonOk) { Write-Host "[PASS] Python launcher: $v" } else { Write-Host "[FAIL] Python 3.11+ required; found $v"; $script:Failures++ }
    }
} else {
    Write-Host "[FAIL] Python 3.11+: not found"
    $script:Failures++
}

Test-CommandVersion -Label "Git" -Command "git" -Arguments @("--version")
Test-CommandVersion -Label "VS Code" -Command "code" -Arguments @("--version")
Test-CommandVersion -Label "Godot" -Command "godot" -Arguments @("--version")
Test-CommandVersion -Label "Ollama" -Command "ollama" -Arguments @("--version") -Optional

if (Test-Path -LiteralPath $GdafRoot) {
    Write-Host "[PASS] GDAF root: $GdafRoot"
} else {
    Write-Host "[FAIL] GDAF root missing: $GdafRoot"
    $script:Failures++
}

$requiredFolders = @(
    "00_Governance",
    "01_Project_Knowledge",
    "02_AI_Framework\Orchestrator",
    "02_AI_Framework\Agents",
    "02_AI_Framework\Skills",
    "02_AI_Framework\Templates",
    "02_AI_Framework\Workflows",
    "02_AI_Framework\AI_Connectors\Claude",
    "02_AI_Framework\AI_Connectors\Local_AI",
    "03_Task_Manager",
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

foreach ($folder in $requiredFolders) {
    if (Test-Path -LiteralPath (Join-Path $GdafRoot $folder)) {
        Write-Host "[PASS] Folder: $folder"
    } else {
        Write-Host "[FAIL] Folder missing: $folder"
        $script:Failures++
    }
}

$venvPython = Join-Path $GdafRoot ".venv\Scripts\python.exe"
if (Test-Path -LiteralPath $venvPython) {
    $venvVersion = & $venvPython --version 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[PASS] Python virtual environment: $venvVersion"
    } else {
        Write-Host "[FAIL] .venv Python could not run"
        $script:Failures++
    }
} else {
    Write-Host "[FAIL] .venv not found. Run Initialize-GDAF.ps1 after installing Python."
    $script:Failures++
}

Write-Host ""
if ($script:Failures -eq 0) {
    Write-Host "[RESULT] P0 technical checks: PASS" -ForegroundColor Green
    Write-Host "User acceptance is still required before moving to P1."
    exit 0
} else {
    Write-Host ("[RESULT] P0 technical checks: FAIL ({0} required check(s))" -f $script:Failures) -ForegroundColor Red
    exit 1
}
