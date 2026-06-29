param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000,
    [string]$HostAddress = "127.0.0.1"
)

$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $false

$repoRoot = Split-Path -Parent $PSScriptRoot
$frontendRoot = Join-Path $repoRoot "frontend"
$backendUrl = "http://localhost:$BackendPort"
$runtimeDir = Join-Path $repoRoot ".local"
$backendPidFile = Join-Path $runtimeDir "kisski-backend.pid"
$frontendPidFile = Join-Path $runtimeDir "kisski-frontend.pid"

New-Item -ItemType Directory -Path $runtimeDir -Force | Out-Null

function Stop-DevProcesses {
    $ports = @(3000, 8000, 8001, 8002, 8003, 8004, 8005, 8006, $BackendPort, $FrontendPort) |
        Sort-Object -Unique

    $pidFilePids = @($backendPidFile, $frontendPidFile) |
        Where-Object { Test-Path -LiteralPath $_ } |
        ForEach-Object {
            $raw = Get-Content -LiteralPath $_ -ErrorAction SilentlyContinue
            if ($raw -match "^\d+$") { [int]$raw }
        }

    $portPids = Get-NetTCPConnection -LocalPort $ports -ErrorAction SilentlyContinue |
        Where-Object { $_.OwningProcess -gt 0 } |
        Select-Object -ExpandProperty OwningProcess -Unique

    $commandPids = Get-CimInstance Win32_Process |
        Where-Object {
            $_.CommandLine -and (
                $_.CommandLine -match "src\.datamodel_workflow\.app:app" -or
                $_.CommandLine -match "uvicorn" -or
                $_.CommandLine -match "react-scripts" -or
                $_.CommandLine -match "npm start"
            )
        } |
        Select-Object -ExpandProperty ProcessId -Unique

    $targets = @($pidFilePids + $portPids + $commandPids) |
        Where-Object { $_ -and $_ -ne $PID } |
        Sort-Object -Unique

    foreach ($targetPid in $targets) {
        & cmd.exe /c "taskkill /PID $targetPid /T /F >nul 2>nul"
    }

    Start-Sleep -Seconds 3
    Remove-Item -LiteralPath $backendPidFile, $frontendPidFile -Force -ErrorAction SilentlyContinue
}

function Assert-PortAvailable {
    param([int]$Port)

    $listeners = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue |
        Where-Object { $_.State -eq "Listen" }

    if ($listeners) {
        $details = $listeners |
            Select-Object LocalAddress, LocalPort, State, OwningProcess |
            Format-Table -AutoSize |
            Out-String

        throw @"
Port $Port is still reported as LISTENING after cleanup:
$details
If the owning PIDs do not exist in Task Manager/tasklist, Windows is holding stale network state.
Run this from an elevated PowerShell, then retry:

  Restart-Service hns -Force
  Restart-Service WinNat -Force

If that is denied or does not clear it, reboot Windows.
"@
    }
}

Set-Location $repoRoot
Stop-DevProcesses
Assert-PortAvailable -Port $BackendPort
Assert-PortAvailable -Port $FrontendPort

$backendOut = Join-Path $repoRoot "backend_kisski_$BackendPort.out.log"
$backendErr = Join-Path $repoRoot "backend_kisski_$BackendPort.err.log"
$frontendOut = Join-Path $repoRoot "frontend_kisski_$BackendPort.out.log"
$frontendErr = Join-Path $repoRoot "frontend_kisski_$BackendPort.err.log"
Remove-Item -LiteralPath $backendOut, $backendErr, $frontendOut, $frontendErr -Force -ErrorAction SilentlyContinue

$env:PYTHONPATH = "C:\Users\Johannes\Documents\MEPHISTO\GTA\src;C:\Users\Johannes\Documents\MEPHISTO\OPA\src"
if ($BackendPort -eq 8000) {
    Remove-Item Env:\REACT_APP_API_BASE -ErrorAction SilentlyContinue
} else {
    $env:REACT_APP_API_BASE = $backendUrl
}
$env:PORT = "$FrontendPort"

$backendProcess = Start-Process `
    -FilePath (Join-Path $repoRoot ".venv\Scripts\python.exe") `
    -ArgumentList @("-m", "uvicorn", "src.datamodel_workflow.app:app", "--host", $HostAddress, "--port", "$BackendPort") `
    -WorkingDirectory $repoRoot `
    -RedirectStandardOutput $backendOut `
    -RedirectStandardError $backendErr `
    -WindowStyle Hidden `
    -PassThru
$backendProcess.Id | Set-Content -LiteralPath $backendPidFile

Start-Sleep -Seconds 12
Assert-PortAvailable -Port $FrontendPort

$frontendProcess = Start-Process `
    -FilePath "npm.cmd" `
    -ArgumentList @("start", "--", "--host", $HostAddress) `
    -WorkingDirectory $frontendRoot `
    -RedirectStandardOutput $frontendOut `
    -RedirectStandardError $frontendErr `
    -WindowStyle Hidden `
    -PassThru
$frontendProcess.Id | Set-Content -LiteralPath $frontendPidFile

Start-Sleep -Seconds 8

Write-Host "Backend:  $backendUrl"
Write-Host "Frontend: http://localhost:$FrontendPort"
