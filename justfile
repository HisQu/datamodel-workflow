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
test_python := if os_family() == "windows" { ".venv_test/Scripts/python.exe" } else { ".venv_test/bin/python" }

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

test-env:
    {{uv_exec}} venv --allow-existing --python 3.12 .venv_test
    {{uv_exec}} pip sync --python {{test_python}} tests/requirements.txt

test: test-env
    {{test_python}} scripts/run_tests.py -q
    {{test_python}} scripts/dev_server.py frontend-test

# Refresh only after intentional dependency changes; constrain to the runtime lock.
test-lock:
    {{uv_exec}} run --no-project --python 3.12 python scripts/test_dependencies.py --output .local/test-requirements.in
    {{uv_exec}} export --frozen --no-emit-project --no-dev --group test --no-hashes --output-file .local/test-constraints.txt --quiet
    {{uv_exec}} pip compile --python-version 3.12 --universal --constraint .local/test-constraints.txt .local/test-requirements.in -o tests/requirements.txt --custom-compile-command "just test-lock" --quiet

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

run-project:
    {{uv_exec}} run --python 3.12 python scripts/dev_server.py project --log-files

run: update test build
    {{uv_exec}} run --python 3.12 python scripts/dev_server.py project --replace --log-files
