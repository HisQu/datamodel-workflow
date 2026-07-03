# This workspace is used from PowerShell on Windows. Keep recipes shell-native so
# `just` works from the IDE terminal without requiring Git Bash or WSL `sh`.
set shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command"]
set dotenv-load := true

uv_exec := if os_family() == "windows" { "uv.exe" } else { "uv" }

default:
    @just --list

sync:
    if (-not (Get-Command {{uv_exec}} -ErrorAction SilentlyContinue)) { throw 'uv not found in PATH' }
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw 'npm not found in PATH' }
    $env:GIT_TERMINAL_PROMPT='0'; $env:GIT_ASKPASS='true'; $env:SSH_ASKPASS='true'; $env:GIT_SSH_COMMAND='ssh -oBatchMode=yes'; {{uv_exec}} lock --python 3.12
    $env:GIT_TERMINAL_PROMPT='0'; $env:GIT_ASKPASS='true'; $env:SSH_ASKPASS='true'; $env:GIT_SSH_COMMAND='ssh -oBatchMode=yes'; {{uv_exec}} sync --python 3.12 --dev
    Push-Location frontend; npm install; Pop-Location

update: sync
    if (-not (Get-Command {{uv_exec}} -ErrorAction SilentlyContinue)) { throw 'uv not found in PATH' }
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw 'npm not found in PATH' }
    $env:GIT_TERMINAL_PROMPT='0'; $env:GIT_ASKPASS='true'; $env:SSH_ASKPASS='true'; $env:GIT_SSH_COMMAND='ssh -oBatchMode=yes'; {{uv_exec}} lock --upgrade --python 3.12
    $env:GIT_TERMINAL_PROMPT='0'; $env:GIT_ASKPASS='true'; $env:SSH_ASKPASS='true'; $env:GIT_SSH_COMMAND='ssh -oBatchMode=yes'; {{uv_exec}} sync --python 3.12 --dev
    Push-Location frontend; npm update; Pop-Location

test:
    if (-not (Get-Command {{uv_exec}} -ErrorAction SilentlyContinue)) { throw 'uv not found in PATH' }
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw 'npm not found in PATH' }
    {{uv_exec}} run --python 3.12 python -m pytest -q tests/test_workflow_events_contract.py tests/test_progress_sessions_contract.py tests/test_generation_request_contract.py tests/test_generation_unavailable_retry.py tests/test_regest_endpoint_resilience.py
    Push-Location frontend; $env:CI='true'; npm test -- --watchAll=false --runInBand src/utils/versionSort.test.ts src/utils/workflowEvents.test.ts; Pop-Location

test-haiu-integration:
    if (-not (Get-Command {{uv_exec}} -ErrorAction SilentlyContinue)) { throw 'uv not found in PATH' }
    {{uv_exec}} run --python 3.12 python -m pytest -q .local/upstreams/OPA-typed-settings/tests/test_ontology_context_service.py .local/upstreams/OPA-typed-settings/tests/test_ontology_ref_workspace_registry.py .local/upstreams/OPA-typed-settings/tests/test_haiu_contract.py

build:
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw 'npm not found in PATH' }
    Push-Location frontend; npm run build; Pop-Location

docker-fresh-dev:
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'git not found in PATH' }
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'docker not found in PATH' }
    docker compose version | Out-Null
    git fetch origin
    git checkout dev
    git pull --ff-only origin dev
    docker compose down --remove-orphans --volumes --rmi local
    docker builder prune -f
    docker image prune -f
    docker compose build --no-cache --pull
    docker compose up -d --force-recreate --remove-orphans
    docker compose ps

run-backend:
    if (-not (Get-Command {{uv_exec}} -ErrorAction SilentlyContinue)) { throw 'uv not found in PATH' }
    $workers = if ($env:UVICORN_WORKERS) { $env:UVICORN_WORKERS } else { '1' }; {{uv_exec}} run --python 3.12 uvicorn src.datamodel_workflow.app:app --host 0.0.0.0 --port 8000 --workers $workers

run-frontend:
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw 'npm not found in PATH' }
    Push-Location frontend; npm run start; Pop-Location

run-project:
    if (-not (Get-Command {{uv_exec}} -ErrorAction SilentlyContinue)) { throw 'uv not found in PATH' }
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw 'npm not found in PATH' }
    $frontendPort = if ($env:PORT) { $env:PORT } else { '3000' }; $backendPort = if ($env:BACKEND_PORT) { $env:BACKEND_PORT } else { '8000' }; $workers = if ($env:UVICORN_WORKERS) { $env:UVICORN_WORKERS } else { '1' }; {{uv_exec}} run --python 3.12 python -c "import socket,sys; s=socket.socket(); rc=s.connect_ex(('127.0.0.1', int('$backendPort'))); s.close(); sys.exit(0 if rc == 0 else 1)"; if ($LASTEXITCODE -eq 0) { throw "Backend port $backendPort is already in use." }; Write-Host "Backend API:  http://localhost:$backendPort"; Write-Host "Frontend UI:  http://localhost:$frontendPort"; $backend = Start-Process -PassThru -WindowStyle Hidden -FilePath '{{uv_exec}}' -ArgumentList @('run','--python','3.12','uvicorn','src.datamodel_workflow.app:app','--host','0.0.0.0','--port',$backendPort,'--workers',$workers); try { Push-Location frontend; $env:PORT=$frontendPort; npm run start } finally { Pop-Location; if ($backend -and -not $backend.HasExited) { Stop-Process -Id $backend.Id -Force } }

run: update test build
    just run-project
