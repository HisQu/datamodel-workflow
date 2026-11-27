# Cross-platform recipes for Windows PowerShell and POSIX shells.
set shell := ["sh", "-cu"]
set windows-shell := [
    "powershell.exe",
    "-NoLogo",
    "-NoProfile",
    "-ExecutionPolicy",
    "Bypass",
    "-Command",
]
# Runtime env files are loaded by src/datamodel_workflow/env.py.
# Keep just from parsing private .env files with platform/version-specific rules.

uv_exec := if os_family() == "windows" { "uv.exe" } else { "uv" }

export GIT_TERMINAL_PROMPT := "0"
export GIT_ASKPASS := "true"
export SSH_ASKPASS := "true"
export GIT_SSH_COMMAND := "ssh -oBatchMode=yes"
export UV_EXEC := uv_exec

default:
    @just --list

sync:
    {{uv_exec}} --version
    npm --version
    {{uv_exec}} lock --python 3.12
    {{uv_exec}} sync --python 3.12 --dev
    cd frontend; npm ci

update: sync
    {{uv_exec}} lock --upgrade --python 3.12
    {{uv_exec}} sync --python 3.12 --dev
    cd frontend; npm update

test:
    {{uv_exec}} run --python 3.12 python -m pytest -q tests/test_workflow_events_contract.py tests/test_progress_sessions_contract.py tests/test_generation_request_contract.py tests/test_generation_unavailable_retry.py tests/test_regest_endpoint_resilience.py
    {{uv_exec}} run --python 3.12 python scripts/dev_server.py frontend-test

test-haiu-integration:
    {{uv_exec}} run --python 3.12 python -m pytest -q .local/upstreams/OPA-typed-settings/tests/test_ontology_context_service.py .local/upstreams/OPA-typed-settings/tests/test_ontology_ref_workspace_registry.py .local/upstreams/OPA-typed-settings/tests/test_haiu_contract.py

build:
    cd frontend; npm run build

docker-fresh-dev:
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
    {{uv_exec}} run --python 3.12 python scripts/dev_server.py backend

run-frontend:
    {{uv_exec}} run --python 3.12 python scripts/dev_server.py frontend

# Full stack in Docker: frontend, backend and Vault (user-owned API keys).
run-project:
    {{uv_exec}} run --python 3.12 python scripts/run_byok.py

# Local development without Docker: Python backend + React dev server (.env fallback keys, no Vault).
run-dev:
    {{uv_exec}} run --python 3.12 python scripts/dev_server.py project --log-files

# Diagnostics for local administrators; these do not start the application.
project-status:
    docker compose -f docker-compose.yml -f docker-compose.byok.yml ps

project-logs:
    docker compose -f docker-compose.yml -f docker-compose.byok.yml logs -f
