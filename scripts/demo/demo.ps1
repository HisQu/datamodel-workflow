param([ValidateSet('up', 'down', 'status')][string]$Action = 'status')
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot/../..").Path
$demo = 'C:/Users/Johannes/Documents/DMW/.local/demo'
$stateFile = "$demo/processes.json"
$compose = @('compose', '-p', 'hisqu_datamodel', '-f', "$repo/compose.researchspace.yml", '-f', "$demo/override.yml")
try { $lifecycleLock = [IO.File]::Open("$demo/lifecycle.lock", 'OpenOrCreate', 'Write', 'None') }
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
            $stopArguments = if ($name -eq 'dmw-demo-mongo') { @('stop', '--timeout', '60', $name) } else { @('stop', $name) }
            Invoke-Docker $stopArguments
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
    if ($Action -eq 'down') {
        $failure = $null
        try { Stop-OwnedProcesses $records } catch { $failure = $_ }
        try { Stop-DemoContainers } catch { if (-not $failure) { $failure = $_ } }
        if ($failure) { throw $failure }
        Set-Content $stateFile '[]'
        Write-Output 'Stopped. MongoDB volume, connector folders, repositories and ResearchSpace volumes retained.'
        exit
    }
    if (-not (Test-Path "$demo/dmw.local.toml")) { throw 'Prepared demo configuration is missing.' }
    if (@($records | Where-Object { Get-OwnedProcess $_ }).Count) {
        throw 'Demo processes already run; use status. No duplicate process was started.'
    }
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
        Write-Output 'Demo started: http://localhost:5173 and http://localhost:10217 (ResearchSpace may need a minute).'
    } catch {
        $startupFailure = $_
        try { Stop-OwnedProcesses $newRecords } finally { Stop-DemoContainers }
        throw $startupFailure
    }
} finally { Pop-Location; $lifecycleLock.Dispose() }
