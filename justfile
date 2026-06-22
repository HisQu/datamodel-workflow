# Use POSIX `sh` to avoid resolving to WSL `bash.exe` on Windows.
# In Git Bash this resolves to the bundled MSYS shell; on Linux it uses system `sh`.
set shell := ["sh", "-lc"]
set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command"]
# The backend loads `.env` itself. `run-local` must remain callable even when
# `.env` is malformed so it can offer to replace it from `.env.example`.
# Use `uv.exe` on Windows and `uv` elsewhere.
uv_exec := if os_family() == "windows" { "uv.exe" } else { "uv" }

# Show available recipes when running plain `just`.
default:
    @just --list

# Install/sync backend + frontend dependencies from lockfiles.
sync:
    # Fail fast if required tools are missing in the active shell.
    command -v {{uv_exec}} >/dev/null 2>&1 || { echo "uv not found in PATH"; exit 1; }
    command -v npm >/dev/null 2>&1 || { echo "npm not found in PATH"; exit 1; }
    # Disable interactive Git auth prompts during dependency resolution.
    export GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true SSH_ASKPASS=true GIT_SSH_COMMAND='ssh -oBatchMode=yes' && {{uv_exec}} lock --python 3.12
    export GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true SSH_ASKPASS=true GIT_SSH_COMMAND='ssh -oBatchMode=yes' && {{uv_exec}} sync --python 3.12 --dev
    cd frontend && npm install

# Refresh lock/dependency versions, then sync/install updated packages.
update: sync
    command -v {{uv_exec}} >/dev/null 2>&1 || { echo "uv not found in PATH"; exit 1; }
    command -v npm >/dev/null 2>&1 || { echo "npm not found in PATH"; exit 1; }
    export GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true SSH_ASKPASS=true GIT_SSH_COMMAND='ssh -oBatchMode=yes' && {{uv_exec}} lock --upgrade --python 3.12
    export GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true SSH_ASKPASS=true GIT_SSH_COMMAND='ssh -oBatchMode=yes' && {{uv_exec}} sync --python 3.12 --dev
    cd frontend && npm update

# Run backend contract/resilience tests and focused frontend unit tests.
test:
    command -v {{uv_exec}} >/dev/null 2>&1 || { echo "uv not found in PATH"; exit 1; }
    command -v npm >/dev/null 2>&1 || { echo "npm not found in PATH"; exit 1; }
    # Use `python -m pytest` so project root is on sys.path (required for `src.*` imports on Windows).
    {{uv_exec}} run --python 3.12 python -m pytest -q tests/test_workflow_events_contract.py tests/test_progress_sessions_contract.py tests/test_generation_request_contract.py tests/test_generation_unavailable_retry.py tests/test_regest_endpoint_resilience.py
    cd frontend && CI=true npm test -- --watchAll=false --runInBand src/utils/versionSort.test.ts src/utils/workflowEvents.test.ts

# Build the production frontend bundle.
build:
    command -v npm >/dev/null 2>&1 || { echo "npm not found in PATH"; exit 1; }
    cd frontend && npm run build

# Local Docker reset: hard-sync `dev`, remove stale compose artifacts, rebuild without cache, recreate services.
docker-fresh-dev:
    command -v git >/dev/null 2>&1 || { echo "git not found in PATH"; exit 1; }
    command -v docker >/dev/null 2>&1 || { echo "docker not found in PATH"; exit 1; }
    docker compose version >/dev/null 2>&1 || { echo "docker compose not available"; exit 1; }
    git fetch origin
    git checkout dev
    git pull --ff-only origin dev
    docker compose down --remove-orphans --volumes --rmi local
    docker builder prune -f
    docker image prune -f
    docker compose build --no-cache --pull
    docker compose up -d --force-recreate --remove-orphans
    docker compose ps

# Start backend API locally (production-like uvicorn invocation).
run-backend:
    command -v {{uv_exec}} >/dev/null 2>&1 || { echo "uv not found in PATH"; exit 1; }
    {{uv_exec}} run --python 3.12 uvicorn src.datamodel_workflow.app:app --host 0.0.0.0 --port 8000 --workers "${UVICORN_WORKERS:-1}"

# Start frontend dev server.
run-frontend:
    command -v npm >/dev/null 2>&1 || { echo "npm not found in PATH"; exit 1; }
    cd frontend && npm run start

[parallel]
run-project: run-backend run-frontend

# One-command workflow: update deps, test, build, then launch both servers.
run: update test build
    #!/usr/bin/env sh
    set -eu
    command -v {{uv_exec}} >/dev/null 2>&1 || { echo "uv not found in PATH"; exit 1; }
    command -v npm >/dev/null 2>&1 || { echo "npm not found in PATH"; exit 1; }
    FRONTEND_PORT="${PORT:-3000}"
    BACKEND_PORT="8000"
    BACKEND_PID=""

    cleanup() {
        if [ -n "${BACKEND_PID}" ] && kill -0 "${BACKEND_PID}" >/dev/null 2>&1; then
            kill "${BACKEND_PID}" >/dev/null 2>&1 || true
            wait "${BACKEND_PID}" >/dev/null 2>&1 || true
        fi
    }
    trap cleanup EXIT INT TERM

    if ! {{uv_exec}} run --python 3.12 python -c "import socket,sys; s=socket.socket(socket.AF_INET, socket.SOCK_STREAM); rc=s.connect_ex(('127.0.0.1', 8000)); s.close(); sys.exit(1 if rc == 0 else 0)"
    then
        echo "Backend port ${BACKEND_PORT} is already in use. Stop old backend processes and retry."
        exit 1
    fi

    echo "Backend API:  http://localhost:${BACKEND_PORT}"
    echo "Frontend UI:  http://localhost:${FRONTEND_PORT}"
    echo "Set OPEN_BROWSER=0 to disable auto-open."
    if [ "${OPEN_BROWSER:-1}" = "1" ]; then
        (
            sleep 2
            if [ "{{os_family()}}" = "windows" ]; then
                explorer.exe "http://localhost:${FRONTEND_PORT}" >/dev/null 2>&1 || true
            elif [ "$(uname -s)" = "Darwin" ]; then
                open "http://localhost:${FRONTEND_PORT}" >/dev/null 2>&1 || true
            elif command -v xdg-open >/dev/null 2>&1; then
                xdg-open "http://localhost:${FRONTEND_PORT}" >/dev/null 2>&1 || true
            fi
        ) &
    fi
    {{uv_exec}} run --python 3.12 uvicorn src.datamodel_workflow.app:app --host 0.0.0.0 --port "${BACKEND_PORT}" --workers "${UVICORN_WORKERS:-1}" &
    BACKEND_PID=$!
    cd frontend
    npm run start

# Local-ontology dev mode from LOCAL_ONTOLOGY_BRANCH_SETUP.md.
# Dispatches to the OS-specific script, because Windows cannot execute
# POSIX shebang recipes from PowerShell without MSYS/Cygwin `cygpath`.
run-local:
    @{{ if os_family() == "windows" { "powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File scripts/run-local.ps1" } else { "sh scripts/run-local.sh" } }}
