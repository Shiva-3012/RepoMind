# RepoMind Shutdown Script
# Cleanly stops MCP Server, FastAPI Backend, and Streamlit UI started by run_dev.ps1

$ErrorActionPreference = "Continue"

$RepoDir = $PSScriptRoot
if (-not $RepoDir) {
    $RepoDir = (Get-Location).Path
}
$PidFile = Join-Path $RepoDir ".repomind.pids.json"

function Stop-ProcessTree {
    param([int]$TargetPid, [string]$Label)
    $proc = Get-Process -Id $TargetPid -ErrorAction SilentlyContinue
    if ($null -eq $proc) {
        Write-Output "  $Label (PID $TargetPid) is already stopped."
        return
    }
    try {
        Stop-Process -Id $TargetPid -Force -ErrorAction Stop
        Write-Output "  [STOPPED] $Label (PID $TargetPid)"
    } catch {
        Write-Warning "  Could not stop $Label (PID $TargetPid): $($_.Exception.Message)"
    }
}

Write-Output "Stopping RepoMind services..."

if (Test-Path $PidFile) {
    try {
        $entries = Get-Content $PidFile -Raw | ConvertFrom-Json
        if ($entries -isnot [System.Array]) { $entries = @($entries) }
        foreach ($entry in $entries) {
            if ($entry.pid) {
                Stop-ProcessTree -TargetPid ([int]$entry.pid) -Label $entry.name
            }
        }
    } catch {
        Write-Warning "Could not parse ${PidFile}: $($_.Exception.Message)"
    }
    Remove-Item -Path $PidFile -Force -ErrorAction SilentlyContinue
} else {
    Write-Output "No PID file found at $PidFile; checking RepoMind ports (8080, 8000, 8501)..."
}

# Fallback safety check for orphaned listeners on RepoMind ports belonging to this venv Python
$Ports = @(8080, 8000, 8501)
$NetstatRows = @(& netstat.exe -ano -p tcp 2>$null)
foreach ($port in $Ports) {
    $listenerPattern = "^\s*TCP\s+\S+:$port\s+\S+\s+LISTENING\s+(?<pid>\d+)\s*$"
    foreach ($row in $NetstatRows) {
        if ($row -notmatch $listenerPattern) { continue }
        $listenerPid = [int]$Matches.pid
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId = $listenerPid" -ErrorAction SilentlyContinue
        if ($proc -and $proc.CommandLine -and ($proc.CommandLine -match "RepoMind|mcp_server\.server|backend\.api\.app|frontend[/\\]app\.py")) {
            Stop-ProcessTree -TargetPid $listenerPid -Label "Listener on port $port"
        }
    }
}

Start-Sleep -Milliseconds 500
Write-Output ""
Write-Output "=== Port Check ==="
foreach ($port in $Ports) {
    $listenerPattern = "^\s*TCP\s+\S+:$port\s+\S+\s+LISTENING\s+(?<pid>\d+)\s*$"
    $listening = @(& netstat.exe -ano -p tcp 2>$null | Where-Object { $_ -match $listenerPattern })
    if ($listening.Count -gt 0) {
        $null = $listening[0] -match $listenerPattern
        Write-Output "  Port ${port}: still in use (PID $($Matches.pid))"
    } else {
        Write-Output "  Port ${port}: free"
    }
}
