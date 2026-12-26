# RepoMind Development Startup Script
# Starts MCP Server (8080), FastAPI Backend (8000), and Streamlit UI (8501)
# Uses separate stdout/stderr logs in ./logs and records PIDs in .repomind.pids.json

$ErrorActionPreference = "Stop"

# GitHub's PyGithub/Requests client inherits proxy variables from the process.
# This project environment has stale loopback proxy entries, so remove only
# this script process's proxy variables before any service child is launched.
# User-wide and machine-wide proxy settings are not changed.
$ProxyVariableNames = @(
    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
    "http_proxy", "https_proxy", "all_proxy"
)
foreach ($proxyName in $ProxyVariableNames) {
    [Environment]::SetEnvironmentVariable($proxyName, $null, "Process")
}
$remainingProxyNames = @(
    Get-ChildItem Env: | Where-Object { $_.Name -match '^(HTTP|HTTPS|ALL)_PROXY$' } |
        Select-Object -ExpandProperty Name
)
if ($remainingProxyNames.Count -gt 0) {
    throw "Could not clear process proxy variables: $($remainingProxyNames -join ', ')"
}
Write-Host "Cleared stale HTTP(S)/ALL proxy variables from this startup process."

$RepoDir = $PSScriptRoot
if (-not $RepoDir) {
    $RepoDir = (Get-Location).Path
}
Set-Location $RepoDir

$PythonExe = Join-Path $RepoDir ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment Python not found at: $PythonExe"
    exit 1
}

$LogsDir = Join-Path $RepoDir "logs"
New-Item -ItemType Directory -Force -Path $LogsDir | Out-Null
$PidFile = Join-Path $RepoDir ".repomind.pids.json"

function Test-PortListening {
    param([int]$Port)
    # Get-NetTCPConnection can return no data in restricted PowerShell sessions
    # even when a local service is listening. netstat works in both cases.
    $pattern = "^\s*TCP\s+\S+:$Port\s+\S+\s+LISTENING\s+\d+\s*$"
    $listeners = @(& netstat.exe -ano -p tcp 2>$null | Where-Object { $_ -match $pattern })
    return ($listeners.Count -gt 0)
}

function Get-PortListenerPid {
    param([int]$Port)
    $pattern = "^\s*TCP\s+\S+:$Port\s+\S+\s+LISTENING\s+(?<pid>\d+)\s*$"
    $listeners = @(& netstat.exe -ano -p tcp 2>$null | Where-Object { $_ -match $pattern })
    if ($listeners.Count -gt 0) {
        $null = $listeners[-1] -match $pattern
        return [int]$Matches.pid
    }
    return $null
}

function Wait-HttpHealthy {
    param(
        [string]$Url,
        [int]$TimeoutSeconds = 20
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop
            if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 400) {
                return $true
            }
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    return $false
}

function Start-RepoMindService {
    param(
        [string]$Name,
        [int]$Port,
        [string]$HealthUrl,
        [string[]]$CommandArgs,
        [string]$StdoutLog,
        [string]$StderrLog
    )

    if (Test-PortListening -Port $Port) {
        Write-Warning "$Name port $Port is already in use. Skipping duplicate launch."
        return [ordered]@{
            name = $Name
            port = $Port
            pid = $null
            status = "already_running"
            stdout = $StdoutLog
            stderr = $StderrLog
        }
    }

    Write-Host "Starting $Name on port $Port..."
    $proc = Start-Process `
        -FilePath $PythonExe `
        -ArgumentList $CommandArgs `
        -WorkingDirectory $RepoDir `
        -WindowStyle Hidden `
        -PassThru `
        -RedirectStandardOutput $StdoutLog `
        -RedirectStandardError $StderrLog

    Start-Sleep -Milliseconds 800
    if ($proc.HasExited) {
        Write-Warning "$Name exited immediately (code $($proc.ExitCode)). Check $StderrLog"
        if (Test-Path $StderrLog) {
            Get-Content $StderrLog -Tail 20 | ForEach-Object { Write-Host "  [stderr] $_" }
        }
        return [ordered]@{
            name = $Name
            port = $Port
            pid = $proc.Id
            status = "failed"
            stdout = $StdoutLog
            stderr = $StderrLog
        }
    }

    $healthy = Wait-HttpHealthy -Url $HealthUrl -TimeoutSeconds 25
    $state = if ($healthy) { "healthy" } else { "unhealthy" }
    $managedPid = $proc.Id
    $listenerPid = Get-PortListenerPid -Port $Port
    if ($listenerPid) {
        # The Windows venv launcher can spawn the actual listening Python process.
        # Track the listener so stop_dev.ps1 shuts down the service itself.
        $managedPid = $listenerPid
    }
    if (-not $healthy) {
        Write-Warning "$Name (PID $($proc.Id)) did not respond at $HealthUrl within 25s. Check $StderrLog"
    } else {
        Write-Host "  [OK] $Name ready at $HealthUrl (PID $($proc.Id))"
    }

    return [ordered]@{
        name = $Name
        port = $Port
        pid = $managedPid
        status = $state
        stdout = $StdoutLog
        stderr = $StderrLog
    }
}

$services = @()

$services += Start-RepoMindService `
    -Name "MCP Server" `
    -Port 8080 `
    -HealthUrl "http://127.0.0.1:8080/health" `
    -CommandArgs @("-m", "mcp_server.server", "--transport", "http", "--host", "127.0.0.1", "--port", "8080") `
    -StdoutLog (Join-Path $LogsDir "mcp_server.out.log") `
    -StderrLog (Join-Path $LogsDir "mcp_server.err.log")

$services += Start-RepoMindService `
    -Name "FastAPI Backend" `
    -Port 8000 `
    -HealthUrl "http://127.0.0.1:8000/health" `
    -CommandArgs @("-m", "uvicorn", "backend.api.app:create_app", "--factory", "--host", "127.0.0.1", "--port", "8000") `
    -StdoutLog (Join-Path $LogsDir "fastapi.out.log") `
    -StderrLog (Join-Path $LogsDir "fastapi.err.log")

$services += Start-RepoMindService `
    -Name "Streamlit UI" `
    -Port 8501 `
    -HealthUrl "http://127.0.0.1:8501/_stcore/health" `
    -CommandArgs @("-m", "streamlit", "run", "frontend/app.py", "--server.port", "8501", "--server.address", "127.0.0.1", "--server.headless", "true") `
    -StdoutLog (Join-Path $LogsDir "streamlit.out.log") `
    -StderrLog (Join-Path $LogsDir "streamlit.err.log")

# Save managed PIDs so stop_dev.ps1 shuts down cleanly
$services | ConvertTo-Json -Depth 4 | Set-Content -Path $PidFile -Encoding UTF8

Write-Output ""
Write-Output "=== RepoMind Service Status ==="
foreach ($svc in $services) {
    $pidText = if ($svc.pid) { "PID $($svc.pid)" } else { "existing process" }
    Write-Output ("  {0,-16} Port {1,-5} [{2}] ({3})" -f $svc.name, $svc.port, $svc.status, $pidText)
}
Write-Output ""
Write-Output "Streamlit UI:  http://localhost:8501"
Write-Output "FastAPI Docs:  http://localhost:8000/docs"
Write-Output "MCP Health:    http://localhost:8080/health"
Write-Output "Logs folder:   $LogsDir"
Write-Output "To stop all:   .\stop_dev.ps1"
