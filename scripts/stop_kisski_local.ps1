param(
    [int[]]$Ports = @(3000, 8000, 8001, 8002, 8003, 8004, 8005, 8006)
)

$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $false

$repoRoot = Split-Path -Parent $PSScriptRoot
$runtimeDir = Join-Path $repoRoot ".local"
$pidFiles = @(
    Join-Path $runtimeDir "kisski-backend.pid"
    Join-Path $runtimeDir "kisski-frontend.pid"
)

$pidFilePids = $pidFiles |
    Where-Object { Test-Path -LiteralPath $_ } |
    ForEach-Object {
        $raw = Get-Content -LiteralPath $_ -ErrorAction SilentlyContinue
        if ($raw -match "^\d+$") { [int]$raw }
    }

$portPids = Get-NetTCPConnection -LocalPort $Ports -ErrorAction SilentlyContinue |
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
Remove-Item -LiteralPath $pidFiles -Force -ErrorAction SilentlyContinue

$listeners = Get-NetTCPConnection -LocalPort $Ports -ErrorAction SilentlyContinue |
    Where-Object { $_.State -eq "Listen" }

if ($listeners) {
    Write-Warning "Some dev ports are still reported as LISTENING:"
    $listeners |
        Select-Object LocalAddress, LocalPort, State, OwningProcess |
        Sort-Object LocalPort, OwningProcess |
        Format-Table -AutoSize
    Write-Warning "If those PIDs do not exist in tasklist, Windows is holding stale network state."
    exit 1
}

Write-Host "Stopped local DMW/KISSKI dev processes."
