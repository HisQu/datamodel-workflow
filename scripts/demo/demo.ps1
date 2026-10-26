param([ValidateSet('up', 'down', 'status', 'reset', 'snapshot')][string]$Action = 'status',
    [string]$DemoRoot = 'C:/Users/Johannes/Documents/DMW/.local/demo/ready',
    [switch]$Preparation)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot/../..").Path
$demo = [IO.Path]::GetFullPath($DemoRoot)
$env:DMW_DEMO_ROOT = $demo
$control = 'C:/Users/Johannes/Documents/DMW/.local/demo'
$stateFile = "$demo/processes.json"
$resetStarted = $false
$compose = @('compose', '-p', 'hisqu_datamodel', '-f', "$repo/compose.researchspace.yml", '-f', "$demo/override.yml")
try { $lifecycleLock = [IO.File]::Open("$control/lifecycle.lock", 'OpenOrCreate', 'Write', 'None') }
catch { throw 'Another demo lifecycle command is running. No action was taken.' }

function Invoke-Docker([string[]]$Arguments) {
    & docker @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Docker failed: $($Arguments -join ' ')" }
}

function Read-OwnedProcesses {
    if (Test-Path $stateFile) {
        $decoded = Get-Content $stateFile -Raw | ConvertFrom-Json
        foreach ($record in $decoded) {
            if (-not $record.id) { continue }
            if ($record.name -eq 'server' -and (Test-Path "$demo/server.pid")) {
                $actual = Get-Process -Id ([int](Get-Content "$demo/server.pid")) -ErrorAction SilentlyContinue
                if ($actual -and $actual.StartTime.ToUniversalTime() -ge ([datetime]$record.started).ToUniversalTime()) {
                    $command = (Get-CimInstance Win32_Process -Filter "ProcessId=$($actual.Id)").CommandLine
                    $expected = ($repo -replace '\\','/') + '/scripts/demo/server.py'
                    if (($command -replace '\\','/').IndexOf($expected, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
                        $record.id = $actual.Id
                        $record.started = $actual.StartTime.ToUniversalTime().ToString('o')
                    }
                }
            }
            Write-Output $record
        }
    }
}

function Get-OwnedProcess($record) {
    if (-not $record.id) { return $null }
    $process = Get-Process -Id $record.id -ErrorAction SilentlyContinue
    if ($process -and $process.StartTime.ToUniversalTime().ToString('o') -eq $record.started) {
        return $process
    }
    return $null
}

function Assert-NoUntrackedDemoProcess($records) {
    $known = @($records | Where-Object { Get-OwnedProcess $_ } | ForEach-Object { [int]$_.id })
    # uv's Windows launcher remains alive while its recorded interpreter runs.
    $serverParents = @($records | Where-Object { $_.name -eq 'server' -and (Get-OwnedProcess $_) } |
        ForEach-Object { (Get-CimInstance Win32_Process -Filter "ProcessId=$($_.id)").ParentProcessId })
    $scripts = ($repo -replace '\\','/') + '/scripts/demo/'
    foreach ($child in Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='node.exe'") {
        $command = $child.CommandLine -replace '\\','/'
        if ($command -and $command.IndexOf($scripts, [StringComparison]::OrdinalIgnoreCase) -ge 0 -and
            $command -match '(server\.py|web\.mjs|pc\.mjs)' -and $known -notcontains [int]$child.ProcessId -and
            $serverParents -notcontains [int]$child.ProcessId) {
            throw "Untracked demo process $($child.ProcessId) exists; no snapshot/reset is safe. Inspect its ownership and stop it normally first."
        }
    }
}

function Stop-OwnedProcesses($records) {
    $failures = @()
    foreach ($record in @($records | Sort-Object { if ($_.name -like 'pc*') { 0 } elseif ($_.name -eq 'server') { 2 } else { 1 } })) {
        try {
            $process = Get-OwnedProcess $record
            if (-not $process) { continue }
            Set-Content "$demo/$($record.name)-$($record.id).stop" 'stop'
            if (-not $process.WaitForExit(60000)) { throw "$($record.name) did not shut down; it was not force-killed." }
        } catch { $failures += $_.Exception.Message }
    }
    if ($failures.Count) { throw ($failures -join '; ') }
}

function Assert-DemoContainer([string]$name) {
    $container = docker inspect $name | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or $container.Config.Labels.'dmw.owner' -ne 'demo') {
        throw "Prepared demo container $name is missing or belongs to another owner."
    }
}

function Stop-DemoContainers {
    $failures = @()
    foreach ($name in @('dmw-rs-gateway','dmw-rs-platform','dmw-rs-hydra','dmw-rs-hydra-migrate','dmw-rs-hydra-db','dmw-rs-qlever','dmw-demo-mongo')) {
        try {
            Assert-DemoContainer $name
            # A full-corpus demo can need more than Docker's ten seconds to close its checkpoint.
            # Python PID 1 ignores an unhandled SIGTERM; gateway handles SIGINT normally.
            $stopArguments = if ($name -eq 'dmw-rs-gateway') { @('stop', '--signal', 'SIGINT', '--timeout', '60', $name) } else { @('stop', '--timeout', '60', $name) }
            Invoke-Docker $stopArguments
            $stopped = docker inspect $name | ConvertFrom-Json
            if ($stopped.State.ExitCode -notin @(0, 143)) { throw "$name stopped abnormally ($($stopped.State.ExitCode)); data was retained for inspection." }
        } catch { $failures += $_.Exception.Message }
    }
    if ($failures.Count) { throw ($failures -join '; ') }
}

Push-Location $repo
try {
    $records = @(Read-OwnedProcesses)
    if ($Action -eq 'status') {
        foreach ($record in $records) {
            [pscustomobject]@{ Name = $record.name; Id = $record.id; Running = [bool](Get-OwnedProcess $record) }
        }
        Invoke-Docker @('ps', '-a', '--filter', 'name=dmw-demo-mongo', '--format', '{{.Names}} {{.Status}}')
        exit
    }
    if ($Action -in @('down', 'reset', 'snapshot')) {
        Assert-NoUntrackedDemoProcess $records
        if ($Action -ne 'down' -and $demo -ne [IO.Path]::GetFullPath("$control/ready")) {
            throw 'Snapshot/reset is restricted to the prepared ready instance.'
        }
        if ($Action -ne 'down') {
            & "$repo/server/.venv/Scripts/python.exe" "$repo/scripts/demo/snapshot.py" paths
            if ($LASTEXITCODE -ne 0) { throw 'Unsafe snapshot/reset path; no action was taken.' }
        }
        if ($Action -eq 'reset') {
            & "$repo/server/.venv/Scripts/python.exe" "$repo/scripts/demo/snapshot.py" verify
            if ($LASTEXITCODE -ne 0) { throw 'Snapshot verification failed; no data was changed.' }
        }
        if ($Action -eq 'reset') { $resetStarted = $true }
        $failure = $null
        try { Stop-OwnedProcesses $records } catch { $failure = $_ }
        try { Stop-DemoContainers } catch { if (-not $failure) { $failure = $_ } }
        if ($failure) { throw $failure }
        if ($Action -eq 'reset' -and -not (Test-Path $demo)) {
            New-Item -ItemType Directory -Path $demo | Out-Null
        }
        Set-Content $stateFile '[]'
        if ($Action -eq 'down') {
            Write-Output 'Stopped. MongoDB volume, connector folders, repositories and ResearchSpace volumes retained.'
            exit
        }
        foreach ($port in @(8086, 5173)) {
            if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) {
                throw "Port $port still has a listener; no snapshot/reset was attempted."
            }
        }
        $snapshotAction = if ($Action -eq 'reset') { 'restore' } else { 'capture' }
        & "$repo/server/.venv/Scripts/python.exe" "$repo/scripts/demo/snapshot.py" $snapshotAction
        if ($LASTEXITCODE -ne 0) { throw "Snapshot $snapshotAction failed; demo remains stopped. Inspect the error before restarting." }
        if ($Action -eq 'snapshot') { exit }
        # Re-read restored env_file settings; start alone retains the old environment.
        Invoke-Docker ($compose + @('up', '--detach', '--force-recreate'))
        Remove-Item -LiteralPath "$control/reset-incomplete"
        $records = @()
    }
    if (Test-Path "$control/reset-incomplete") { throw 'A prior reset was interrupted. Resolve its error, then rerun demo-reset; demo-up is blocked.' }
    if (-not (Test-Path "$demo/dmw.local.toml")) { throw 'Prepared demo configuration is missing.' }
    if (@($records | Where-Object { Get-OwnedProcess $_ }).Count) {
        throw 'Demo processes already run; use status. No duplicate process was started.'
    }
    Assert-NoUntrackedDemoProcess $records
    foreach ($port in @(8086, 5173)) {
        if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) {
            throw "Port $port is occupied; no process was started."
        }
    }
    foreach ($name in @('dmw-demo-mongo','dmw-rs-gateway','dmw-rs-platform','dmw-rs-hydra','dmw-rs-hydra-db','dmw-rs-qlever')) { Assert-DemoContainer $name }
    $specs = @(
        @{name='server'; exe="$repo/server/.venv/Scripts/python.exe"; args=@("$repo/scripts/demo/server.py")},
        @{name='web'; exe='node'; args=@("$repo/scripts/demo/web.mjs")},
        @{name='pc1'; exe='node'; args=@("$repo/scripts/demo/pc.mjs", 'pc1', 'run')},
        @{name='pc2'; exe='node'; args=@("$repo/scripts/demo/pc.mjs", 'pc2', 'run')}
    )
    $env:DMW_DEV_SERVER_URL = 'http://127.0.0.1:8086'
    $env:VITE_DMW_RESEARCHSPACE_URL_PATTERN = 'http://localhost:10217/resource/?uri={iri}'
    $newRecords = @()
    try {
        Invoke-Docker @('start', 'dmw-demo-mongo')
        # rs-up prepared the stack. Starting selected services preserves its client identity.
        Invoke-Docker ($compose + @('start', 'qlever', 'hydra-db', 'hydra', 'researchspace', 'rs-gateway'))
        if ($Preparation) { $specs = @($specs | Where-Object { $_.name -notlike 'pc*' }) }
        foreach ($spec in $specs) {
            $workingDirectory = if ($spec.name -eq 'web') { "$repo/frontend" } else { $repo }
            $process = Start-Process $spec.exe -ArgumentList $spec.args -WorkingDirectory $workingDirectory -WindowStyle Hidden -PassThru -RedirectStandardOutput "$demo/$($spec.name).out.log" -RedirectStandardError "$demo/$($spec.name).err.log"
            $record = @{name=$spec.name; id=$process.Id; started=$process.StartTime.ToUniversalTime().ToString('o')}
            $newRecords += $record
            ConvertTo-Json -InputObject @($newRecords) | Set-Content $stateFile
            $ready = $false
            for ($attempt = 0; $attempt -lt 60; $attempt++) {
                if ($spec.name -eq 'server') {
                    # uv's Windows Python launcher can exit after starting the interpreter.
                    if (Test-Path "$demo/server.pid") {
                        $actual = Get-Process -Id ([int](Get-Content "$demo/server.pid")) -ErrorAction SilentlyContinue
                        if ($actual -and $actual.StartTime -ge $process.StartTime) {
                            $process = $actual
                            $record.id = $actual.Id
                            $record.started = $actual.StartTime.ToUniversalTime().ToString('o')
                            ConvertTo-Json -InputObject @($newRecords) | Set-Content $stateFile
                        }
                    }
                    try { $ready = (Invoke-WebRequest 'http://127.0.0.1:8086/api/health/ready' -UseBasicParsing -TimeoutSec 1).StatusCode -eq 200 } catch { }
                } elseif ($spec.name -eq 'web') {
                    try { $ready = (Invoke-WebRequest 'http://localhost:5173/' -UseBasicParsing -TimeoutSec 1).StatusCode -eq 200 } catch { }
                } else {
                    $log = "$demo/$($spec.name)/logs/connector.jsonl"
                    if (Test-Path $log) {
                        $ready = [bool]@(Get-Content $log -Tail 30 | ForEach-Object { $_ | ConvertFrom-Json } | Where-Object { $_.event -eq 'hub_state' -and $_.state -eq 'ready' -and ([datetime]$_.at) -ge $process.StartTime }).Count
                    }
                }
                if ($ready) { break }
                if ($process.HasExited -and $spec.name -ne 'server') { break }
                Start-Sleep -Seconds 1
            }
            if (-not $ready) { throw "$($spec.name) did not become ready; inspect its err.log." }
        }
        $stackReady = $false
        for ($attempt = 0; $attempt -lt 90; $attempt++) {
            & curl.exe --fail --silent --max-time 2 --output NUL 'http://localhost:10217/resource/?uri=urn%3Admw%3Ademo-bootstrap-not-a-dmw-release'
            $rsReady = $LASTEXITCODE -eq 0
            & curl.exe --fail --silent --max-time 2 --output NUL 'http://127.0.0.1:10218/health/ready'
            $identityReady = $LASTEXITCODE -eq 0
            & curl.exe --fail --silent --max-time 2 --output NUL --get --data-urlencode 'query=ASK { ?s ?p ?o }' 'http://127.0.0.1:10216'
            if ($rsReady -and $identityReady -and $LASTEXITCODE -eq 0) { $stackReady = $true; break }
            Start-Sleep -Seconds 1
        }
        if (-not $stackReady) { throw 'ResearchSpace, Hydra or QLever did not become ready.' }
        Write-Output 'Demo ready: http://localhost:5173 and http://localhost:10217; both connectors and ResearchSpace stack answer.'
    } catch {
        $startupFailure = $_
        try { Stop-OwnedProcesses $newRecords } finally { Stop-DemoContainers }
        throw $startupFailure
    }
} catch {
    $operationFailure = $_
    if ($resetStarted) {
        try { Stop-OwnedProcesses @(Read-OwnedProcesses) } catch { Write-Warning $_.Exception.Message }
        try { Stop-DemoContainers } catch { Write-Warning $_.Exception.Message }
    }
    throw $operationFailure
} finally { Pop-Location; $lifecycleLock.Dispose() }
