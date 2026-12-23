# The installer's stop hook, end to end (#294; `just test-tray-installer-hooks`, part of
# `just check-tray`): windows/hooks.nsh, compiled by the NSIS the pinned Tauri CLI bundles with,
# into a test installer whose sections hold only the hooks Tauri's template calls before it
# replaces or removes files. It runs against folders of its own with stand-in processes (copies of
# cmd.exe and ping.exe under the installed names): this installation's tray, its connector and a
# left-over connector end; another installation's connector runs on; a folder with a space and an
# apostrophe, and one that does not exist yet, work. It writes no registry key and no shortcut,
# opens no window, touches no real installation or %APPDATA%\DMW, and stops only processes it
# started, by PID with their trees. The uninstall hook, as in a real uninstall, tells the open
# windows of this session that the environment changed (WM_SETTINGCHANGE); nothing changed.
# NSIS is downloaded once into %LOCALAPPDATA%\installer-check-nsis and checked by its SHA-1 at
# every run. That folder is not under DMW: %LOCALAPPDATA%\DMW and %APPDATA%\DMW are the installed
# connector's own (connector/src/config/paths.ts), Windows spells DMW and dmw alike, and an
# uninstall or a `forget` that removes or reads them must never meet a test's files. So the check
# refuses to run when its work or cache folder lies in one of the app's folders.
# Exit 0 when every case passed, else 1.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$tray = Split-Path $PSScriptRoot -Parent
$work = Join-Path ([IO.Path]::GetTempPath()) "dmw-installer-hooks-$PID-$(Get-Random)"
$cache = Join-Path $env:LOCALAPPDATA 'installer-check-nsis'
$appFolders = @((Join-Path $env:LOCALAPPDATA 'DMW'), (Join-Path $env:APPDATA 'DMW'), $env:DMW_CONNECTOR_DATA_DIRECTORY) | Where-Object { $_ }
function Test-Inside([string]$path, [string]$folder) {
    $full = [IO.Path]::GetFullPath($path).TrimEnd('\') + '\'
    $full.StartsWith([IO.Path]::GetFullPath($folder).TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)
}
foreach ($own in $work, $cache) {
    foreach ($app in $appFolders) {
        if (Test-Inside $own $app) { Write-Host "FAIL: $own lies in the connector's folder $app; the check writes nothing there"; exit 1 }
    }
}
New-Item -ItemType Directory -Path $work | Out-Null
$started = New-Object System.Collections.Generic.List[object]
$failures = New-Object System.Collections.Generic.List[string]
function Fail([string]$why) { $failures.Add($why); Write-Host "FAIL: $why" }
function Pass([string]$what) { Write-Host "ok: $what" }

# The NSIS each Tauri CLI release downloads (tauri-bundler's pinned URL and SHA-1). A CLI this
# table lacks fails the check: add its NSIS here from that release's bundler before releasing.
$nsisForTauriCli = @{ '2.12.4' = @{ Version = '3.13'; Sha1 = 'DB14F8AF2EA346B786C6AE19343F61AAF5E09B8E' } }

function Start-Hidden([string]$program, [string]$arguments) {
    $info = New-Object System.Diagnostics.ProcessStartInfo $program, $arguments
    $info.UseShellExecute = $false; $info.CreateNoWindow = $true
    $process = [System.Diagnostics.Process]::Start($info)
    $started.Add($process)
    $process
}
function Test-Running($process) { $process.Refresh(); -not $process.HasExited }
function Wait-For([int]$seconds, [scriptblock]$done) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while (-not (& $done) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 200 }
    & $done
}
function New-StandIn([string]$folder) {
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
    Copy-Item (Join-Path $env:SystemRoot 'System32\cmd.exe') (Join-Path $folder 'dmw-connector-tray.exe')
    Copy-Item (Join-Path $env:SystemRoot 'System32\PING.EXE') (Join-Path $folder 'dmw-connector.exe')
}
# A tray (cmd) with its connector (ping) as its child, and a connector left over from an earlier tray.
function Start-Installation([string]$folder) {
    $connector = Join-Path $folder 'dmw-connector.exe'
    $trayProcess = Start-Hidden (Join-Path $folder 'dmw-connector-tray.exe') "/d /s /c `"`"$connector`" -n 120 127.0.0.1 >nul`""
    $leftOver = Start-Hidden $connector '-n 120 127.0.0.1'
    $children = { @(Get-CimInstance Win32_Process -Filter "ParentProcessId = $($trayProcess.Id) AND Name = 'dmw-connector.exe'") }
    $traysConnector = $null
    if (Wait-For 10 { @(& $children).Count -gt 0 }) {
        $traysConnector = Get-Process -Id @(& $children)[0].ProcessId
        $started.Add($traysConnector)
    }
    else { Fail "the stand-in tray in $folder started no connector" }
    $installation = @{ tray = $trayProcess; leftOver = $leftOver; traysConnector = $traysConnector }
    # Each stand-in runs before the hook is asked to end it.
    foreach ($name in 'tray', 'leftOver', 'traysConnector') {
        if ($null -eq $installation[$name] -or -not (Test-Running $installation[$name])) { Fail "the stand-in $name in $folder is not running before the hook" }
    }
    $installation
}
# Called as the installer exits: the hook returns only once the processes have ended, since the
# installer then replaces their files. Half a second covers the exit reaching this process.
function Assert-Ended($installation, [string]$case) {
    foreach ($name in 'tray', 'leftOver', 'traysConnector') {
        $process = $installation[$name]
        if ($null -eq $process) { continue }
        if ($process.WaitForExit(500)) { Pass "$case`: this installation's $name ended" }
        else { Fail "$case`: this installation's $name ($($process.Id)) still runs" }
    }
}
function Assert-OtherRuns($other, [string]$case) {
    if (Test-Running $other) { Pass "$case`: another installation's connector runs on" } else { Fail "$case`: another installation's connector ended" }
}

try {
    $cli = (Get-Content -Raw (Join-Path $tray 'package.json') | ConvertFrom-Json).devDependencies.'@tauri-apps/cli'
    $nsis = $nsisForTauriCli[$cli]
    if ($null -eq $nsis) { throw "no NSIS pinned here for Tauri CLI $cli; add the one its bundler downloads" }
    # Tauri's own cache when it holds that version, else Tauri's download, checked by its SHA-1.
    $makensis = Get-ChildItem -Path (Join-Path $env:LOCALAPPDATA 'tauri\NSIS') -Filter makensis.exe -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -ne $makensis -and (& $makensis.FullName /VERSION) -ne "v$($nsis.Version)") { $makensis = $null }
    if ($null -eq $makensis) {
        $zip = Join-Path $cache "nsis-$($nsis.Version).zip"
        if (-not (Test-Path -LiteralPath $zip) -or (Get-FileHash -LiteralPath $zip -Algorithm SHA1).Hash -ne $nsis.Sha1) {
            New-Item -ItemType Directory -Path $cache -Force | Out-Null
            $download = Join-Path $work 'nsis.zip'
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
            Invoke-WebRequest -UseBasicParsing -TimeoutSec 180 -OutFile $download -Uri "https://github.com/tauri-apps/binary-releases/releases/download/nsis-$($nsis.Version)/nsis-$($nsis.Version).zip"
            $sha1 = (Get-FileHash -LiteralPath $download -Algorithm SHA1).Hash
            if ($sha1 -ne $nsis.Sha1) { throw "nsis-$($nsis.Version).zip has SHA-1 $sha1, not the one Tauri pins" }
            Move-Item -LiteralPath $download -Destination $zip -Force
        }
        Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $work 'nsis')
        $makensis = Get-ChildItem -Path (Join-Path $work 'nsis') -Filter makensis.exe -Recurse | Select-Object -First 1
    }
    "makensis $(& $makensis.FullName /VERSION) (Tauri CLI $cli): $($makensis.FullName)"

    $hooks = Join-Path $tray 'src-tauri\windows\hooks.nsh'
    $installer = Join-Path $work 'hooks-test.exe'
    $uninstaller = Join-Path $work 'hooks-test-uninstall.exe'
    $result = Join-Path $work 'result.txt'
    @"
Unicode true
!include "$hooks"
Name "DMW installer hooks test"
OutFile "$installer"
RequestExecutionLevel user
SilentInstall silent
SilentUnInstall silent
InstallDir "`$TEMP\dmw-installer-hooks-unused"
Section
  !insertmacro NSIS_HOOK_PREINSTALL
  FileOpen `$9 "$result" w
  FileWrite `$9 "preinstall nsExec: `$0"
  FileClose `$9
  WriteUninstaller "$uninstaller"
SectionEnd
Section "Uninstall"
  !insertmacro NSIS_HOOK_PREUNINSTALL
SectionEnd
"@ | Set-Content -Encoding UTF8 (Join-Path $work 'hooks-test.nsi')
    & $makensis.FullName /V2 (Join-Path $work 'hooks-test.nsi')
    if ($LASTEXITCODE -ne 0) { throw "makensis failed ($LASTEXITCODE)" }
    Pass 'hooks.nsh compiles (installer and uninstaller)'

    $installed = Join-Path $work "installed with space o'brien"
    $elsewhere = Join-Path $work 'elsewhere'
    New-StandIn $installed
    New-StandIn $elsewhere
    $other = Start-Hidden (Join-Path $elsewhere 'dmw-connector.exe') '-n 300 127.0.0.1'

    $case = 'install over a running installation (space and apostrophe)'
    $installation = Start-Installation $installed
    Start-Process -FilePath $installer -ArgumentList "/S /D=$installed" -Wait -WindowStyle Hidden
    if ((Get-Content -LiteralPath $result -Raw) -ne 'preinstall nsExec: 0') { Fail "$case`: the hook's script did not exit 0" }
    Assert-Ended $installation $case
    Assert-OtherRuns $other $case
    Remove-Item -LiteralPath $result

    $case = 'first install into a folder that does not exist yet'
    Start-Process -FilePath $installer -ArgumentList "/S /D=$(Join-Path $work 'not there yet')" -Wait -WindowStyle Hidden
    if ((Get-Content -LiteralPath $result -Raw) -ne 'preinstall nsExec: 0') { Fail "$case`: the hook's script did not exit 0" } else { Pass "$case`: no error" }
    Assert-OtherRuns $other $case

    # The uninstaller runs its own copy of the script. Its hook then calls the installed
    # `dmw-connector.exe __user-path remove`, here the ping stand-in, which only fails.
    $case = 'uninstall while the installation runs'
    $installation = Start-Installation $installed
    Start-Process -FilePath $uninstaller -ArgumentList "/S _?=$installed" -Wait -WindowStyle Hidden
    Assert-Ended $installation $case
    Assert-OtherRuns $other $case

    $left = @(Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($installed, [StringComparison]::OrdinalIgnoreCase) })
    if ($left.Count -eq 0) { Pass 'nothing of the test installation runs' } else { Fail "$($left.Count) process(es) of the test installation still run" }
} catch {
    Fail "the check stopped: $($_.Exception.Message)"
} finally {
    # Only what this check started, by PID, with its tree.
    foreach ($process in $started) {
        if (Test-Running $process) { & (Join-Path $env:SystemRoot 'System32\taskkill.exe') /PID $process.Id /T /F | Out-Null }
    }
    Start-Sleep -Seconds 1
    Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
}
if ($failures.Count -eq 0) { 'installer hooks: every case passed'; exit 0 }
"installer hooks: $($failures.Count) failure(s)"
exit 1
