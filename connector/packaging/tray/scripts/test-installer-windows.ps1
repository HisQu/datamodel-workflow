<#
The packaged Windows installer, end to end (C1-I2, C1-P6; docs/connector-release.md RE-4): the real NSIS
build installed for this Windows user, its tray started, then each way out of it.
- Uninstall keeping the data: every file of both connector roots stays byte for byte.
- The updater's run (/P /UPDATE): no uninstall, the data and the start at sign-in stay.
- Uninstall with the data while a connector program still runs: the uninstall stops, nothing is removed.
- Uninstall with the data while a file in the data folder is held: the rest goes, the program stays.
- The same again once the file is free: the connector's two roots, the tray's own folders, the start at
  sign-in, the PATH entry and the program go. No recorded process survives, nothing comes back, and every
  neighbour stays.
- A reinstall then starts fresh.

It installs, uninstalls and deletes in this Windows user's own profile, so it runs only on a disposable
GitHub-hosted runner where no DMW Connector and no DMW data exist (exit 2 otherwise, nothing touched).
Each case reports PASS or FAIL with its reason. A case finds or makes its own starting state, so one
failure doesn't hide the next. Exit 1 if any case failed.

Usage: powershell -NoProfile -ExecutionPolicy Bypass -File test-installer-windows.ps1 -Installer <setup.exe> -Evidence <folder>
#>
param(
    [Parameter(Mandatory = $true)][string]$Installer,
    [Parameter(Mandatory = $true)][string]$Evidence
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 3

# --- What this script may touch, and its refusal ---

$product = 'DMW Connector'
$uninstallKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$product"
$runKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$machineRunKey = 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Run'
# The connector's two roots (docs/components/connector.md, "One Windows root and one eraser").
$localRoot = Join-Path $env:LOCALAPPDATA 'DMW\connector'
$legacyConfiguration = Join-Path $env:APPDATA 'DMW\connector\connector.toml'
# The tray's own folders (Tauri, identifier de.hisqu.dmw.connector).
$trayFolders = @((Join-Path $env:APPDATA 'de.hisqu.dmw.connector'), (Join-Path $env:LOCALAPPDATA 'de.hisqu.dmw.connector'))

function Refuse([string]$Why) {
    Write-Host "REFUSED: $Why"
    exit 2
}

if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {
    Refuse "this installs, uninstalls and deletes in the Windows user's own profile: it runs only on a disposable GitHub-hosted runner."
}
$present = @((Join-Path $env:LOCALAPPDATA 'DMW'), (Join-Path $env:APPDATA 'DMW'), (Join-Path $env:LOCALAPPDATA $product)) + $trayFolders |
    Where-Object { Test-Path -LiteralPath $_ }
if (Test-Path -LiteralPath $uninstallKey) { $present += $uninstallKey }
if ($present) {
    Refuse "a DMW Connector or DMW data is already here: $($present -join ', ')."
}
if (-not (Test-Path -LiteralPath $Installer -PathType Leaf)) {
    Refuse "no installer at $Installer."
}
New-Item -ItemType Directory -Force -Path $Evidence | Out-Null
$trace = Join-Path $Evidence 'tray-trace.log'
# The tray and its erase mode append their states here (DMW_TRAY_TRACE; nothing secret).
$env:DMW_TRAY_TRACE = $trace

# --- Helpers ---

function Say([string]$Line) {
    Write-Host $Line
    Add-Content -LiteralPath (Join-Path $Evidence 'witness.log') -Value $Line
}

function Stop-Tree([int]$ProcessId) {
    & taskkill.exe /T /F /PID $ProcessId 2>&1 | Out-Null
}

# Runs a program to its end within a deadline; its exit code.
function Invoke-Program([string]$Path, [string]$Arguments, [int]$Seconds) {
    $process = Start-Process -FilePath $Path -ArgumentList $Arguments -PassThru -WindowStyle Hidden
    $null = $process.Handle # Windows PowerShell keeps the exit code only once the handle was read.
    if (-not $process.WaitForExit($Seconds * 1000)) {
        Stop-Tree $process.Id
        throw "$Path $Arguments did not end within $Seconds s."
    }
    return $process.ExitCode
}

function Wait-Until([scriptblock]$Condition, [int]$Seconds, [string]$What) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        if (& $Condition) { return }
        Start-Sleep -Milliseconds 500
    }
    throw "not within $Seconds s: $What"
}

# How many lines the trace has now; the lines after it are what happened since.
function Trace-Mark {
    if (-not (Test-Path -LiteralPath $trace)) { return 0 }
    return @(Get-Content -LiteralPath $trace).Count
}

function Traced-Since([int]$Mark, [string]$Pattern) {
    if (-not (Test-Path -LiteralPath $trace)) { return $false }
    return @(Get-Content -LiteralPath $trace | Select-Object -Skip $Mark | Where-Object { $_ -match $Pattern }).Count -gt 0
}

function Installed-Folder {
    if (-not (Test-Path -LiteralPath $uninstallKey)) { return $null }
    return ((Get-ItemProperty -LiteralPath $uninstallKey).InstallLocation).Trim('"')
}

function Registry-Value([string]$Key, [string]$Name) {
    $item = Get-ItemProperty -LiteralPath $Key -Name $Name -ErrorAction SilentlyContinue
    if ($null -eq $item) { return $null }
    return $item.$Name
}

# The start at sign-in's command, wherever the tray's autostart plugin put it: auto-launch 0.6's default
# mode writes HKCU Run, but HKLM Run when the tray runs elevated, as for an administrator without UAC
# like a GitHub-hosted runner's.
function Start-At-Sign-In {
    $forUser = Registry-Value $runKey $product
    if ($null -ne $forUser) { return $forUser }
    return Registry-Value $machineRunKey $product
}

function On-User-Path([string]$Folder) {
    $path = [Environment]::GetEnvironmentVariable('Path', 'User')
    if ($null -eq $path) { return $false }
    return @($path.Split(';') | Where-Object { $_.TrimEnd('\') -ieq $Folder.TrimEnd('\') }).Count -gt 0
}

# Every file below the folders, with its content's hash: what "byte for byte" compares.
function Fingerprint([string[]]$Folders) {
    $lines = foreach ($folder in $Folders) {
        if (Test-Path -LiteralPath $folder) {
            Get-ChildItem -LiteralPath $folder -Recurse -File -Force | Sort-Object FullName | ForEach-Object {
                "$($_.FullName) $((Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash)"
            }
        } else {
            "$folder absent"
        }
    }
    return ($lines -join "`n")
}

# The processes running this installation's programs, found by their exact files, and every process
# they started: each with its start time, so a process ID given out again doesn't count as alive.
function Installation-Processes([string]$Folder) {
    $all = @(Get-CimInstance Win32_Process)
    $found = @($all | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith("$Folder\", [StringComparison]::OrdinalIgnoreCase) })
    $frontier = $found
    while ($frontier.Count -gt 0) {
        $ids = $frontier | ForEach-Object { $_.ProcessId }
        $frontier = @($all | Where-Object { $ids -contains $_.ParentProcessId -and ($found | ForEach-Object { $_.ProcessId }) -notcontains $_.ProcessId })
        $found += $frontier
    }
    return $found | ForEach-Object { [pscustomobject]@{ Id = $_.ProcessId; Started = $_.CreationDate; Path = $_.ExecutablePath } }
}

function Still-Alive($Recorded) {
    return @($Recorded | Where-Object {
        $now = Get-CimInstance Win32_Process -Filter "ProcessId = $($_.Id)" -ErrorAction SilentlyContinue
        $null -ne $now -and $now.CreationDate -eq $_.Started
    })
}

# --- Starting states each case finds or makes ---

$neighbours = @(
    (Join-Path $env:APPDATA 'DMW\other\settings.txt'),
    (Join-Path $env:LOCALAPPDATA 'DMW\other\data.txt'),
    (Join-Path $env:APPDATA 'DMW\connector\notes.txt'),
    (Join-Path $env:USERPROFILE '.claude\witness-settings.json'),
    (Join-Path $env:APPDATA 'de.hisqu.other\settings.txt')
)
$otherRunValue = 'DMW witness neighbour'
$apiKeyTarget = 'witness-key.dmw-connector'

function Ensure-Installed {
    if (Installed-Folder) {
        $folder = Installed-Folder
        if (Test-Path -LiteralPath (Join-Path $folder 'dmw-connector-tray.exe')) { return $folder }
    }
    # An in-place uninstall (`_?=`) can't delete itself: its uninstall.exe and folder stay, as after Tauri's own
    # uninstall-before-install. They are this script's to remove.
    $leftover = Join-Path $env:LOCALAPPDATA $product
    if ((Test-Path -LiteralPath $leftover) -and @(Get-ChildItem -LiteralPath $leftover -Force | Where-Object { $_.Name -ne 'uninstall.exe' }).Count -eq 0) {
        Remove-Item -LiteralPath $leftover -Recurse -Force
    }
    $code = Invoke-Program $Installer '/S' 300
    if ($code -ne 0) { throw "the silent install exited $code." }
    $folder = Installed-Folder
    if (-not $folder) { throw 'the install wrote no uninstall entry.' }
    return $folder
}

function Ensure-Seeded {
    foreach ($file in $neighbours) {
        if (-not (Test-Path -LiteralPath $file)) {
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $file) | Out-Null
            Set-Content -LiteralPath $file -Value "A fictional neighbour of the DMW Connector: $file" -Encoding UTF8
        }
    }
    if ($null -eq (Registry-Value $runKey $otherRunValue)) {
        New-ItemProperty -LiteralPath $runKey -Name $otherRunValue -Value '"C:\Windows\System32\cmd.exe" /c exit' -PropertyType String | Out-Null
    }
    # Fictional files in the connector's data folder.
    foreach ($file in @('logs\witness.log', 'agent-programs\witness\program.txt')) {
        $path = Join-Path $localRoot $file
        if (-not (Test-Path -LiteralPath $path)) {
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $path) | Out-Null
            Set-Content -LiteralPath $path -Value 'fictional' -Encoding UTF8
        }
    }
}

# An older connector's settings in Roaming. The connector moves them beside its data when it starts, so
# a case writes them after the tray has started, as an older version that ran meanwhile would have.
function Seed-Legacy-Settings {
    if (-not (Test-Path -LiteralPath $legacyConfiguration)) {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $legacyConfiguration) | Out-Null
        Set-Content -LiteralPath $legacyConfiguration -Value '# A fictional person''s older connector settings (C1-P6 witness).' -Encoding UTF8
    }
}

$trayStarted = 0
function Start-Tray([string]$Folder) {
    $running = @(Installation-Processes $Folder | Where-Object { $_.Path -like '*\dmw-connector-tray.exe' })
    if ($running.Count -eq 0) {
        $script:trayStarted = Trace-Mark
        Start-Process -FilePath (Join-Path $Folder 'dmw-connector-tray.exe') | Out-Null
        Wait-Until { @(Installation-Processes $Folder | Where-Object { $_.Path -like '*\dmw-connector-tray.exe' }).Count -gt 0 } 30 'the tray runs'
    }
    # Its connector has reported, so it no longer writes its first start's files. "Starting…" is the
    # tray's own state until then. This unpaired connector reports exactly this, then stops
    # (runCommand.ts `startProblemSummary`). A first start took about 60 s in P8's Linux test.
    Wait-Until { Traced-Since $script:trayStarted '^state: Not connected to DMW yet$' } 120 'the tray shows its unpaired connector''s report'
    $processes = @(Installation-Processes $Folder)
    $processes | Format-Table -AutoSize | Out-String | ForEach-Object { Say $_ }
    return $processes
}

# The start at sign-in, as the tray's autostart plugin writes it for a person without elevation
# (auto-launch 0.6: the program's path and `--autostarted`, under the product's name in HKCU Run). The
# tray turns it on at its first run only, so a case that checks what an update or an uninstall does to
# it turns it on first.
function Ensure-Start-At-Sign-In([string]$Folder) {
    if ($null -eq (Start-At-Sign-In)) {
        New-ItemProperty -LiteralPath $runKey -Name $product -Value "$(Join-Path $Folder 'dmw-connector-tray.exe') --autostarted" -PropertyType String | Out-Null
    }
    if ($null -eq (Start-At-Sign-In)) { throw 'the start at sign-in could not be turned on' }
}

# A connector program of this installation that runs until the witness ends it: `forget` waiting at its
# question, with its input held open by the witness. It holds no lock, so only the uninstall's wait for
# the program itself can see it.
function Start-Waiting-Connector-Program([string]$Folder) {
    $start = New-Object System.Diagnostics.ProcessStartInfo
    $start.FileName = Join-Path $Folder 'dmw-connector.exe'
    $start.Arguments = 'forget --installation'
    $start.UseShellExecute = $false
    $start.RedirectStandardInput = $true
    $start.RedirectStandardOutput = $true
    $start.CreateNoWindow = $true
    $process = [System.Diagnostics.Process]::Start($start)
    # What it prints first, its question as forget words it, read rather than assumed (C1-P6 diagnosis).
    $buffer = New-Object char[] 4096
    $firstOutput = $process.StandardOutput.ReadAsync($buffer, 0, $buffer.Length)
    $clock = [System.Diagnostics.Stopwatch]::StartNew()
    [void]$firstOutput.Wait(30000)
    if ($firstOutput.IsCompleted) {
        Say "diagnosis waiting-helper: first output after $([math]::Round($clock.Elapsed.TotalSeconds, 1)) s: $(([string]::new($buffer, 0, $firstOutput.Result)).Trim())"
    } else {
        Say 'diagnosis waiting-helper: no output within 30 s'
    }
    if ($process.HasExited) { throw "the connector program meant to keep running exited $($process.ExitCode)" }
    return $process
}

# Runs one connector command alone, as the uninstall's erase does (stdin a pipe left open, stdout and
# stderr read), with a 60 s limit, and logs how long it took, how it ended and every line it printed
# (C1-P6 diagnosis, lead 7 Nov 17:33). It decides nothing; it only reports.
function Diagnose([string]$Name, [string]$Folder, [string]$Arguments, [hashtable]$Environment) {
    $start = New-Object System.Diagnostics.ProcessStartInfo
    $start.FileName = Join-Path $Folder 'dmw-connector.exe'
    $start.Arguments = $Arguments
    $start.UseShellExecute = $false
    $start.RedirectStandardInput = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $start.CreateNoWindow = $true
    foreach ($key in $Environment.Keys) { $start.EnvironmentVariables[$key] = $Environment[$key] }
    $clock = [System.Diagnostics.Stopwatch]::StartNew()
    $process = [System.Diagnostics.Process]::Start($start)
    $stdout = $process.StandardOutput.ReadToEndAsync()
    $stderr = $process.StandardError.ReadToEndAsync()
    if ($process.WaitForExit(60000)) {
        $end = "ended after $([math]::Round($clock.Elapsed.TotalSeconds, 1)) s, exit $($process.ExitCode)"
    } else {
        $children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId = $($process.Id)" | ForEach-Object { "$($_.Name) $($_.ProcessId)" })
        $end = "still running at 60 s, its children: $(if ($children) { $children -join ', ' } else { 'none' }); stopped"
        Stop-Tree $process.Id
    }
    [void]$stdout.Wait(5000)
    [void]$stderr.Wait(5000)
    Say "diagnosis ${Name}: $end"
    foreach ($stream in @(@('stdout', $stdout), @('stderr', $stderr))) {
        if ($stream[1].IsCompleted) {
            foreach ($line in ($stream[1].Result -split "`r?`n" | Where-Object { $_ -ne '' })) { Say "diagnosis ${Name} $($stream[0]): $line" }
        } else {
            Say "diagnosis ${Name} $($stream[0]): not closed"
        }
    }
}

function Uninstall-In-Place([string]$Folder, [string]$Options) {
    # In place (`_?=`, unquoted and last, as NSIS wants it), so its exit code is the uninstall's own.
    return Invoke-Program (Join-Path $Folder 'uninstall.exe') "$Options _?=$Folder" 300
}

function Expect([bool]$Holds, [string]$What) {
    if (-not $Holds) { throw $What }
}

function Expect-Neighbours {
    foreach ($file in $neighbours) { Expect (Test-Path -LiteralPath $file) "a neighbour went: $file" }
    Expect ($null -ne (Registry-Value $runKey $otherRunValue)) "another program's start at sign-in went: $otherRunValue"
}

$failures = New-Object System.Collections.Generic.List[string]
function Case([string]$Name, [scriptblock]$Body) {
    Say "--- $Name"
    try {
        & $Body
        Say "PASS $Name"
    } catch {
        Say "FAIL ${Name}: $($_.Exception.Message)"
        $failures.Add($Name)
    }
}

# --- Diagnosis (C1-P6, lead 7 Nov 17:33) ---
# Which step can hang on this runner, each run alone: a start that touches neither data nor keychain,
# a keychain read (names only), and forget itself outside the tray and its job object, against a
# throwaway installation of its own (its data folder and configuration file in a temp folder, so the
# eraser touches only those and keeps the account's API keys). Logged, never a failure of the witness.
$diagnosisFolder = Ensure-Installed
$throwaway = Join-Path $env:RUNNER_TEMP 'c1p6-diagnosis'
New-Item -ItemType Directory -Force -Path (Join-Path $throwaway 'data\logs') | Out-Null
Set-Content -LiteralPath (Join-Path $throwaway 'data\logs\fictional.log') -Value 'fictional' -Encoding UTF8
Set-Content -LiteralPath (Join-Path $throwaway 'connector.toml') -Value '# A throwaway installation (C1-P6 diagnosis).' -Encoding UTF8
$throwawayEnvironment = @{ DMW_CONNECTOR_DATA_DIRECTORY = (Join-Path $throwaway 'data') }
$throwawayConfig = "--config `"$(Join-Path $throwaway 'connector.toml')`""
Diagnose 'start' $diagnosisFolder '--version' @{}
Diagnose 'keychain' $diagnosisFolder "keys list $throwawayConfig" $throwawayEnvironment
Diagnose 'forget' $diagnosisFolder "forget --installation --yes --json $throwawayConfig" $throwawayEnvironment
Say "diagnosis forget: its data folder $(if (Test-Path -LiteralPath (Join-Path $throwaway 'data')) { 'stayed' } else { 'went' })"

# --- The cases ---

Case 'uninstall keeping the data keeps every file' {
    $folder = Ensure-Installed
    Ensure-Seeded
    $null = Start-Tray $folder
    Seed-Legacy-Settings
    Expect ($null -ne (Start-At-Sign-In)) "the tray's first run didn't turn on the start at sign-in"
    $before = Fingerprint (@($localRoot, (Split-Path -Parent $legacyConfiguration)) + $trayFolders)
    $code = Uninstall-In-Place $folder '/S'
    Expect ($code -eq 0) "the uninstall exited $code"
    Expect (-not (Test-Path -LiteralPath (Join-Path $folder 'dmw-connector-tray.exe'))) 'the program stayed'
    Expect ((Fingerprint (@($localRoot, (Split-Path -Parent $legacyConfiguration)) + $trayFolders)) -eq $before) 'the data changed'
    Expect-Neighbours
}

Case 'the updater''s run keeps the data and the start at sign-in' {
    $folder = Ensure-Installed
    Ensure-Seeded
    $null = Start-Tray $folder
    Ensure-Start-At-Sign-In $folder
    $before = Fingerprint @($localRoot, (Split-Path -Parent $legacyConfiguration))
    $runBefore = Start-At-Sign-In
    # What the tray's updater runs (tauri-plugin-updater: the install mode's /P, then /UPDATE).
    $code = Invoke-Program $Installer '/P /UPDATE' 300
    Expect ($code -eq 0) "the update exited $code"
    Expect (Test-Path -LiteralPath (Join-Path $folder 'dmw-connector-tray.exe')) 'the program went'
    Expect ((Fingerprint @($localRoot, (Split-Path -Parent $legacyConfiguration))) -eq $before) 'the data changed'
    Expect ((Start-At-Sign-In) -eq $runBefore) 'the start at sign-in changed'
    Expect-Neighbours
}

Case 'a connector program that keeps running stops the uninstall with the data, and nothing goes' {
    $folder = Ensure-Installed
    Ensure-Seeded
    $null = Start-Tray $folder
    Seed-Legacy-Settings
    $before = Fingerprint @($localRoot, (Split-Path -Parent $legacyConfiguration))
    $mark = Trace-Mark
    # A connector program of this installation that the uninstall can't wait out.
    $waiting = Start-Waiting-Connector-Program $folder
    try {
        $code = Uninstall-In-Place $folder '/S /DELETEAPPDATA'
        Expect ($code -ne 0) 'the uninstall went on'
        Expect (Test-Path -LiteralPath (Join-Path $folder 'dmw-connector-tray.exe')) 'the program went'
        Expect (Test-Path -LiteralPath $uninstallKey) 'the uninstall entry went'
        Expect (On-User-Path $folder) 'the PATH entry went'
        Expect ((Fingerprint @($localRoot, (Split-Path -Parent $legacyConfiguration))) -eq $before) 'the data changed'
        Expect (Traced-Since $mark '^erase: refused') 'the tray''s erase mode didn''t report the refusal'
        Expect-Neighbours
    } finally {
        Stop-Tree $waiting.Id
    }
}

$held = $null
Case 'a held file keeps the program; the rest of the data goes' {
    $folder = Ensure-Installed
    Ensure-Seeded
    $null = Start-Tray $folder
    $heldPath = Join-Path $localRoot 'logs\held-by-another-program.log'
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $heldPath) | Out-Null
    $script:held = [System.IO.File]::Open($heldPath, 'OpenOrCreate', 'ReadWrite', 'None')
    Seed-Legacy-Settings
    Ensure-Start-At-Sign-In $folder
    $mark = Trace-Mark
    $code = Uninstall-In-Place $folder '/S /DELETEAPPDATA'
    Expect ($code -ne 0) 'the uninstall went on'
    Expect (Test-Path -LiteralPath (Join-Path $folder 'dmw-connector-tray.exe')) 'the program went'
    Expect (Test-Path -LiteralPath (Join-Path $folder 'dmw-connector.exe')) 'the connector program went'
    Expect (Test-Path -LiteralPath $uninstallKey) 'the uninstall entry went'
    Expect (On-User-Path $folder) 'the PATH entry went'
    Expect (Test-Path -LiteralPath $heldPath) 'the held file went'
    Expect (-not (Test-Path -LiteralPath $legacyConfiguration)) 'the older connector''s settings stayed'
    Expect ($null -eq (Start-At-Sign-In)) 'the start at sign-in stayed on'
    Expect (Traced-Since $mark '^erase: partial') 'the tray''s erase mode didn''t report a partial erase'
    Expect-Neighbours
}
if ($null -ne $held) { $held.Dispose() }

Case 'uninstalling with the data again finishes it, and nothing comes back' {
    $folder = Ensure-Installed
    Ensure-Seeded
    $recorded = Start-Tray $folder
    Seed-Legacy-Settings
    # A fictional API key, as Windows Credential Manager holds the connector's (`<name>.dmw-connector`,
    # a generic credential): every connector of this user shares it, so it stays, and the message says
    # how to delete it without the program.
    & cmdkey.exe "/generic:$apiKeyTarget" /user:witness-key /pass:fictional-witness-key | Out-Null
    # A connector program that runs into the uninstall's wait and then ends by itself, as the tray's
    # connector does once its tray is gone. The witness releases it only once the uninstall has stopped
    # the tray (Tauri's Restart Manager may take up to 30 s) and has then had 5 s in which an uninstall
    # that didn't wait would have started the erase.
    $trays = @($recorded | Where-Object { $_.Path -like '*\dmw-connector-tray.exe' })
    $waiting = Start-Waiting-Connector-Program $folder
    $recorded = @($recorded) + @(Installation-Processes $folder | Where-Object { $recorded.Id -notcontains $_.Id })
    $mark = Trace-Mark
    $uninstall = Start-Process -FilePath (Join-Path $folder 'uninstall.exe') -ArgumentList "/S /DELETEAPPDATA _?=$folder" -PassThru -WindowStyle Hidden
    $null = $uninstall.Handle
    try {
        Wait-Until { @(Still-Alive $trays).Count -eq 0 } 60 'the uninstall stops the tray'
        Start-Sleep -Seconds 5
        Expect (-not $waiting.HasExited) 'the connector program meant to keep running ended by itself'
        Expect (-not $uninstall.HasExited) 'the uninstall ended while a connector program still ran'
        Expect (-not (Traced-Since $mark '^erase: ')) 'the erase began while a connector program still ran'
    } finally {
        $waiting.StandardInput.Close()
        if (-not $waiting.WaitForExit(3000)) { Stop-Tree $waiting.Id }
        if (-not $uninstall.WaitForExit(300000)) { Stop-Tree $uninstall.Id }
    }
    Expect $uninstall.HasExited 'the uninstall did not end within 300 s'
    Expect ($uninstall.ExitCode -eq 0) "the uninstall exited $($uninstall.ExitCode)"
    $survivors = @(Still-Alive $recorded | Where-Object { $_.Path -notlike '*\conhost.exe' })
    Expect ($survivors.Count -eq 0) "processes of the installation survived: $(($survivors | ForEach-Object { $_.Path }) -join ', ')"
    # A console host ends a moment after the program it serves; only it gets that moment.
    try { Wait-Until { @(Still-Alive $recorded).Count -eq 0 } 10 'the console hosts end' } catch { Say $_.Exception.Message }
    Expect (@(Still-Alive $recorded).Count -eq 0) "console hosts of the installation survived: $((Still-Alive $recorded | ForEach-Object { $_.Path }) -join ', ')"
    $gone = @($localRoot, $legacyConfiguration) + $trayFolders
    foreach ($path in $gone) { Expect (-not (Test-Path -LiteralPath $path)) "stayed: $path" }
    Expect (-not (Test-Path -LiteralPath (Join-Path $folder 'dmw-connector-tray.exe'))) 'the program stayed'
    Expect (-not (Test-Path -LiteralPath (Join-Path $folder 'dmw-connector.exe'))) 'the connector program stayed'
    Expect (-not (Test-Path -LiteralPath $uninstallKey)) 'the uninstall entry stayed'
    Expect (-not (On-User-Path $folder)) 'the PATH entry stayed'
    Expect ($null -eq (Start-At-Sign-In)) 'the start at sign-in stayed'
    Expect (-not (Test-Path -LiteralPath "HKCU:\Software\HisQu\$product")) 'the installer''s own settings stayed'
    Expect (-not (Test-Path -LiteralPath 'HKCU:\Software\Classes\dmw-connector')) 'the dmw-connector link handler stayed'
    Expect (Traced-Since $mark '^erase: finished') 'the tray''s erase mode didn''t report a finished erase'
    Start-Sleep -Seconds 10
    foreach ($path in $gone) { Expect (-not (Test-Path -LiteralPath $path)) "came back: $path" }
    Expect-Neighbours
    # The kept API key: the connector counted it, it stayed, and deleting it as the message says works.
    Expect (Traced-Since $mark '^erase: kept 1 API key') 'the erase didn''t report the API key it kept'
    Expect ((& cmdkey.exe "/list:$apiKeyTarget" | Out-String) -match [regex]::Escape($apiKeyTarget)) 'the shared API key went'
    & cmdkey.exe "/delete:$apiKeyTarget" | Out-Null
    Expect (-not ((& cmdkey.exe "/list:$apiKeyTarget" | Out-String) -match [regex]::Escape($apiKeyTarget))) 'the API key could not be deleted as the message says'
}

Case 'a reinstall starts fresh' {
    $mark = Trace-Mark
    $folder = Ensure-Installed
    $null = Start-Tray $folder
    Expect (Traced-Since $mark 'start at sign-in: turned on at first run') 'the tray didn''t start as on its first run'
    Expect (-not (Test-Path -LiteralPath $legacyConfiguration)) 'the older connector''s settings are back'
    Expect (-not (Test-Path -LiteralPath (Join-Path $localRoot 'agent-programs\witness'))) 'old data is back'
}

if ($failures.Count -gt 0) {
    Say "$($failures.Count) case(s) failed: $($failures -join '; ')"
    exit 1
}
Say 'All cases passed.'
