# BHU-SETU Escalation Engine Runner
# Designed for Windows Task Scheduler — runs every 5 minutes
#
# Usage: powershell.exe -ExecutionPolicy Bypass -File run_escalation_engine.ps1
# Usage (dry-run): powershell.exe -ExecutionPolicy Bypass -File run_escalation_engine.ps1 -DryRun
# Usage (single type): powershell.exe -ExecutionPolicy Bypass -File run_escalation_engine.ps1 -AppType mutation

param(
    [switch]$DryRun,
    [string]$AppType = ""
)

# ── Configuration ─────────────────────────────────────────────────────────────
$PROJECT_ROOT = "C:\Users\pc\Desktop\DjangoProject\backend"
$PYTHON_EXE   = "$PROJECT_ROOT\venv\Scripts\python.exe"
$MANAGE_PY    = "$PROJECT_ROOT\manage.py"
$LOG_DIR      = "$PROJECT_ROOT\logs"
$LOG_FILE     = "$LOG_DIR\escalation_engine.log"
$LOCK_FILE    = "$env:TEMP\bhusetu_escalation.lock"

# ── Create log dir ────────────────────────────────────────────────────────────
if (-not (Test-Path $LOG_DIR)) { New-Item -ItemType Directory -Path $LOG_DIR | Out-Null }

# ── Prevent overlapping runs using a lock file ───────────────────────────────
if (Test-Path $LOCK_FILE) {
    $lockAge = (Get-Date) - (Get-Item $LOCK_FILE).LastWriteTime
    if ($lockAge.TotalMinutes -lt 10) {
        Add-Content $LOG_FILE "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') [SKIP] Another run is in progress (lock age: $([int]$lockAge.TotalSeconds)s)"
        exit 0
    } else {
        # Stale lock — remove it
        Remove-Item $LOCK_FILE -Force
    }
}

# Create lock file
Set-Content $LOCK_FILE (Get-Date).ToString()

try {
    $START = Get-Date
    $StartStr = $START.ToString("yyyy-MM-dd HH:mm:ss")
    Add-Content $LOG_FILE "$StartStr [START] BHU-SETU Escalation Engine | DryRun=$DryRun AppType=$AppType"

    # ── Build arguments ───────────────────────────────────────────────────────
    $args = @($MANAGE_PY, "check_overdue_cases")
    if ($DryRun) { $args += "--dry-run" }
    if ($AppType) { $args += @("--type", $AppType) }

    # ── Set environment ───────────────────────────────────────────────────────
    $env:DJANGO_SETTINGS_MODULE = "config.settings"
    $env:PYTHONIOENCODING       = "utf-8"

    # ── Execute ───────────────────────────────────────────────────────────────
    Set-Location $PROJECT_ROOT
    $output = & $PYTHON_EXE @args 2>&1
    $exitCode = $LASTEXITCODE

    # ── Log output ────────────────────────────────────────────────────────────
    foreach ($line in $output) {
        Add-Content $LOG_FILE "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')   $line"
    }

    $END = Get-Date
    $elapsed = [math]::Round(($END - $START).TotalSeconds, 2)
    $status = if ($exitCode -eq 0 -or $exitCode -eq 1) { "COMPLETED" } else { "ERROR" }
    Add-Content $LOG_FILE "$($END.ToString('yyyy-MM-dd HH:mm:ss')) [$status] Exit=$exitCode Elapsed=${elapsed}s"

    if ($exitCode -gt 1) {
        # Non-zero exit (1 is acceptable for Django management commands on Windows)
        Write-Warning "Escalation engine exited with code $exitCode"
    }

} finally {
    # Always release lock
    if (Test-Path $LOCK_FILE) { Remove-Item $LOCK_FILE -Force }
}
