set shell := ["bash", "-lc"]
set dotenv-load := true

default:
    @just --list

sync:
    set -euo pipefail; export GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true SSH_ASKPASS=true GIT_SSH_COMMAND='ssh -oBatchMode=yes'; NPM_CMD="$(command -v npm >/dev/null 2>&1 && echo npm || (command -v npm.cmd >/dev/null 2>&1 && echo npm.cmd || true))"; [ -n "$NPM_CMD" ] || { echo "npm not found in PATH"; exit 1; }; UV_CMD="$(command -v uv >/dev/null 2>&1 && echo uv || echo 'python -m uv')"; eval "$UV_CMD lock --python 3.12"; eval "$UV_CMD sync --python 3.12 --dev"; "$NPM_CMD" --prefix frontend install

update: sync
    set -euo pipefail; export GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true SSH_ASKPASS=true GIT_SSH_COMMAND='ssh -oBatchMode=yes'; NPM_CMD="$(command -v npm >/dev/null 2>&1 && echo npm || (command -v npm.cmd >/dev/null 2>&1 && echo npm.cmd || true))"; [ -n "$NPM_CMD" ] || { echo "npm not found in PATH"; exit 1; }; UV_CMD="$(command -v uv >/dev/null 2>&1 && echo uv || echo 'python -m uv')"; eval "$UV_CMD lock --upgrade --python 3.12"; eval "$UV_CMD sync --python 3.12 --dev"; "$NPM_CMD" --prefix frontend update

test:
    set -euo pipefail; NPM_CMD="$(command -v npm >/dev/null 2>&1 && echo npm || (command -v npm.cmd >/dev/null 2>&1 && echo npm.cmd || true))"; [ -n "$NPM_CMD" ] || { echo "npm not found in PATH"; exit 1; }; UV_CMD="$(command -v uv >/dev/null 2>&1 && echo uv || echo 'python -m uv')"; eval "RAGATHA_D_STORAGE=.tmp_rag $UV_CMD run --python 3.12 pytest -q tests/test_workflow_events_contract.py tests/test_progress_sessions_contract.py tests/test_generation_request_contract.py tests/test_generation_unavailable_retry.py tests/test_regest_endpoint_resilience.py"; CI=true "$NPM_CMD" --prefix frontend test -- --watchAll=false --runInBand src/utils/versionSort.test.ts src/utils/workflowEvents.test.ts

build:
    set -euo pipefail; NPM_CMD="$(command -v npm >/dev/null 2>&1 && echo npm || (command -v npm.cmd >/dev/null 2>&1 && echo npm.cmd || true))"; [ -n "$NPM_CMD" ] || { echo "npm not found in PATH"; exit 1; }; "$NPM_CMD" --prefix frontend run build

run-backend:
    set -euo pipefail; UV_CMD="$(command -v uv >/dev/null 2>&1 && echo uv || echo 'python -m uv')"; eval "RAGATHA_D_STORAGE=.tmp_rag $UV_CMD run --python 3.12 uvicorn src.datamodel_workflow.app:app --host 0.0.0.0 --port 8000 --workers 2"

run-frontend:
    set -euo pipefail; NPM_CMD="$(command -v npm >/dev/null 2>&1 && echo npm || (command -v npm.cmd >/dev/null 2>&1 && echo npm.cmd || true))"; [ -n "$NPM_CMD" ] || { echo "npm not found in PATH"; exit 1; }; "$NPM_CMD" --prefix frontend run start

run: update test build
    set -euo pipefail; NPM_CMD="$(command -v npm >/dev/null 2>&1 && echo npm || (command -v npm.cmd >/dev/null 2>&1 && echo npm.cmd || true))"; [ -n "$NPM_CMD" ] || { echo "npm not found in PATH"; exit 1; }; UV_CMD="$(command -v uv >/dev/null 2>&1 && echo uv || echo 'python -m uv')"; eval "RAGATHA_D_STORAGE=.tmp_rag $UV_CMD run --python 3.12 uvicorn src.datamodel_workflow.app:app --host 0.0.0.0 --port 8000 --workers 2" & backend_pid=$!; "$NPM_CMD" --prefix frontend run start & frontend_pid=$!; trap 'kill "$backend_pid" "$frontend_pid" 2>/dev/null || true' EXIT INT TERM; wait "$backend_pid" "$frontend_pid"
