# Ends this installation's DMW Connector before the installer replaces or removes its files
# (hooks.nsh, #294), so an upgrade never leaves the old version's connector running beside the
# new one. Only processes whose program is one of this installation's files count, matched by
# full path: another installation's connector runs on.
#
# The trays first: each one's connector sees its channel end and stops the programs it
# started within its 7 s (connector/src/runtime/boundedEnd.ts). What still runs after
# -GraceSeconds, a connector left over from an earlier tray included, ends with its tree.
param(
    [Parameter(Mandatory = $true)][string]$InstallDir,
    [int]$GraceSeconds = 10
)
$ErrorActionPreference = 'Stop'

function Get-InstalledProcess([string]$FileName) {
    $program = Join-Path $InstallDir $FileName
    Get-CimInstance Win32_Process -Filter "Name = '$FileName'" |
        Where-Object { $_.ExecutablePath -and [string]::Equals($_.ExecutablePath, $program, [StringComparison]::OrdinalIgnoreCase) }
}
# Counted as @(...): Windows PowerShell 5.1 gives one CIM object no Count.
function Get-InstalledCount([string]$FileName) { @(Get-InstalledProcess $FileName).Count }

function Wait-Until([int]$Seconds, [scriptblock]$Done) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while (-not (& $Done) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 200 }
}

foreach ($tray in Get-InstalledProcess 'dmw-connector-tray.exe') {
    Stop-Process -Id $tray.ProcessId -Force -ErrorAction SilentlyContinue
}
Wait-Until $GraceSeconds { (Get-InstalledCount 'dmw-connector.exe') -eq 0 }
$taskkill = Join-Path $env:SystemRoot 'System32\taskkill.exe'
foreach ($connector in Get-InstalledProcess 'dmw-connector.exe') {
    & $taskkill /PID $connector.ProcessId /T /F | Out-Null
}
# Their files are free once they have ended.
Wait-Until 5 { (Get-InstalledCount 'dmw-connector.exe') -eq 0 -and (Get-InstalledCount 'dmw-connector-tray.exe') -eq 0 }
