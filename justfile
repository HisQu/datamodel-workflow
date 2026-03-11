set shell := ["bash", "-lc"]
set dotenv-load := true

default:
    @just --list

sync:
    command -v uv >/dev/null 2>&1 || { echo "uv not found in PATH"; exit 1; }
    command -v npm >/dev/null 2>&1 || { echo "npm not found in PATH"; exit 1; }
    export GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true SSH_ASKPASS=true GIT_SSH_COMMAND='ssh -oBatchMode=yes' && uv lock --python 3.12
    export GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true SSH_ASKPASS=true GIT_SSH_COMMAND='ssh -oBatchMode=yes' && uv sync --python 3.12 --dev
    npm --prefix frontend install

update: sync
    command -v uv >/dev/null 2>&1 || { echo "uv not found in PATH"; exit 1; }
    command -v npm >/dev/null 2>&1 || { echo "npm not found in PATH"; exit 1; }
    export GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true SSH_ASKPASS=true GIT_SSH_COMMAND='ssh -oBatchMode=yes' && uv lock --upgrade --python 3.12
    export GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true SSH_ASKPASS=true GIT_SSH_COMMAND='ssh -oBatchMode=yes' && uv sync --python 3.12 --dev
    npm --prefix frontend update

test:
    command -v uv >/dev/null 2>&1 || { echo "uv not found in PATH"; exit 1; }
    command -v npm >/dev/null 2>&1 || { echo "npm not found in PATH"; exit 1; }
    RAGATHA_D_STORAGE=.tmp_rag uv run --python 3.12 pytest -q tests/test_workflow_events_contract.py tests/test_progress_sessions_contract.py tests/test_generation_request_contract.py tests/test_generation_unavailable_retry.py tests/test_regest_endpoint_resilience.py
    CI=true npm --prefix frontend test -- --watchAll=false --runInBand src/utils/versionSort.test.ts src/utils/workflowEvents.test.ts

build:
    command -v npm >/dev/null 2>&1 || { echo "npm not found in PATH"; exit 1; }
    npm --prefix frontend run build

run-backend:
    command -v uv >/dev/null 2>&1 || { echo "uv not found in PATH"; exit 1; }
    RAGATHA_D_STORAGE=.tmp_rag uv run --python 3.12 uvicorn src.datamodel_workflow.app:app --host 0.0.0.0 --port 8000 --workers 2

run-frontend:
    command -v npm >/dev/null 2>&1 || { echo "npm not found in PATH"; exit 1; }
    npm --prefix frontend run start

run: update test build
    command -v uv >/dev/null 2>&1 || { echo "uv not found in PATH"; exit 1; }
    command -v npm >/dev/null 2>&1 || { echo "npm not found in PATH"; exit 1; }
    RAGATHA_D_STORAGE=.tmp_rag uv run --python 3.12 uvicorn src.datamodel_workflow.app:app --host 0.0.0.0 --port 8000 --workers 2 & npm --prefix frontend run start

