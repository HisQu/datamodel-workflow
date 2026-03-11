set shell := ["bash", "-lc"]
set dotenv-load := true

venv_python := if os_family() == "windows" { ".venv/Scripts/python.exe" } else { ".venv/bin/python" }

default:
    @just --list

sync:
    set -euo pipefail; if grep -qi microsoft /proc/version 2>/dev/null; then echo "WSL bash detected. Please run this from Git Bash."; exit 1; fi; export GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true SSH_ASKPASS=true GIT_SSH_COMMAND='ssh -oBatchMode=yes'; command -v npm >/dev/null 2>&1 || { echo "npm not found in PATH"; exit 1; }; if [ ! -d .venv ]; then if command -v uv >/dev/null 2>&1; then uv venv --python 3.12 .venv; else python -m uv venv --python 3.12 .venv; fi; fi; if command -v uv >/dev/null 2>&1; then uv pip install --python {{venv_python}} -e '.[dev]'; else python -m uv pip install --python {{venv_python}} -e '.[dev]'; fi; npm --prefix frontend install

update: sync
    set -euo pipefail; if grep -qi microsoft /proc/version 2>/dev/null; then echo "WSL bash detected. Please run this from Git Bash."; exit 1; fi; export GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true SSH_ASKPASS=true GIT_SSH_COMMAND='ssh -oBatchMode=yes'; if command -v uv >/dev/null 2>&1; then uv pip install --python {{venv_python}} --upgrade -e '.[dev]'; else python -m uv pip install --python {{venv_python}} --upgrade -e '.[dev]'; fi; npm --prefix frontend update

test:
    set -euo pipefail; if grep -qi microsoft /proc/version 2>/dev/null; then echo "WSL bash detected. Please run this from Git Bash."; exit 1; fi; RAGATHA_D_STORAGE=.tmp_rag {{venv_python}} -m pytest -q tests/test_workflow_events_contract.py tests/test_progress_sessions_contract.py tests/test_generation_request_contract.py tests/test_generation_unavailable_retry.py tests/test_regest_endpoint_resilience.py; CI=true npm --prefix frontend test -- --watchAll=false --runInBand src/utils/versionSort.test.ts src/utils/workflowEvents.test.ts

build:
    set -euo pipefail; if grep -qi microsoft /proc/version 2>/dev/null; then echo "WSL bash detected. Please run this from Git Bash."; exit 1; fi; npm --prefix frontend run build

run-backend:
    set -euo pipefail; if grep -qi microsoft /proc/version 2>/dev/null; then echo "WSL bash detected. Please run this from Git Bash."; exit 1; fi; RAGATHA_D_STORAGE=.tmp_rag {{venv_python}} -m uvicorn src.datamodel_workflow.app:app --host 0.0.0.0 --port 8000 --workers 2

run-frontend:
    set -euo pipefail; if grep -qi microsoft /proc/version 2>/dev/null; then echo "WSL bash detected. Please run this from Git Bash."; exit 1; fi; npm --prefix frontend run start

run: update test build
    set -euo pipefail; if grep -qi microsoft /proc/version 2>/dev/null; then echo "WSL bash detected. Please run this from Git Bash."; exit 1; fi; RAGATHA_D_STORAGE=.tmp_rag {{venv_python}} -m uvicorn src.datamodel_workflow.app:app --host 0.0.0.0 --port 8000 --workers 2 & backend_pid=$!; npm --prefix frontend run start & frontend_pid=$!; trap 'kill "$backend_pid" "$frontend_pid" 2>/dev/null || true' EXIT INT TERM; wait "$backend_pid" "$frontend_pid"
