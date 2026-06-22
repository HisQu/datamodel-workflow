# Use POSIX `sh` to avoid resolving to WSL `bash.exe` on Windows.
# In Git Bash this resolves to the bundled MSYS shell; on Linux it uses system `sh`.
set shell := ["sh", "-lc"]
# Load variables from `.env` automatically for all recipes.
set dotenv-load := true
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

# Local-ontology dev mode: validates Ontology-Development checkout, patches .env with
# machine-local paths, syncs deps, then starts backend + frontend dev server.
# Mirrors the standard `run` launch but skips update/test/build and wires up local files first.
run-local:
    #!/usr/bin/env sh
    set -eu

    DW_DIR="$(pwd)"
    DEFAULT_ONTO_DIR="$(cd "$DW_DIR/.." && pwd)/Ontology-Development"

    # ── 1. Locate Ontology-Development ───────────────────────────────────────
    if [ -d "$DEFAULT_ONTO_DIR" ]; then
        ONTO_DIR="$DEFAULT_ONTO_DIR"
        echo "Ontology-Development found at: $ONTO_DIR"
    else
        echo ""
        echo "Ontology-Development not found at default location:"
        echo "  $DEFAULT_ONTO_DIR"
        printf "Enter path to your Ontology-Development checkout: "
        read -r ONTO_DIR
        if [ ! -d "$ONTO_DIR" ]; then
            echo "ERROR: '$ONTO_DIR' is not a directory." >&2
            exit 1
        fi
    fi

    # ── 2. Verify required ontology files ────────────────────────────────────
    MISSING=0
    for rel in "reasoned.ttl" \
                "files/guidelines/rg_annotation_guidelines.md" \
                "files/raw/annotation_label_classes.md"; do
        if [ ! -f "$ONTO_DIR/$rel" ]; then
            echo "  MISSING: $ONTO_DIR/$rel"
            MISSING=1
        fi
    done
    if [ "$MISSING" = "1" ]; then
        echo ""
        echo "Run 'just guidelines' inside Ontology-Development to generate the missing files, then retry."
        exit 1
    fi
    echo "Required ontology files: OK"

    # ── 3. Check storage paths copied from server (warn only) ────────────────
    for rel in "external_data/vector_stores/paraphrase-multilingual-mpnet-resolved" \
                "external_data/current_ontology" \
                "data/ragatha"; do
        if [ ! -e "$DW_DIR/$rel" ]; then
            echo "WARNING: storage path missing (copy from server if needed): $DW_DIR/$rel"
        fi
    done

    # ── 4. Patch .env with resolved machine-local paths ──────────────────────
    # Python handles path normalisation (MSYS /c/… → C:/…, backslash → slash)
    # and the key-exists-or-append logic so sed quoting issues are avoided.
    {{uv_exec}} run --python 3.12 python - "$ONTO_DIR" "$DW_DIR" <<'PYEOF'
import sys, re

def normalize(p):
    m = re.match(r'^/([a-zA-Z])/(.*)', p)
    if m:
        p = m.group(1).upper() + ':/' + m.group(2)
    return p.replace('\\', '/').rstrip('/')

onto = normalize(sys.argv[1])
dw   = normalize(sys.argv[2])

updates = {
    "LOCAL_ONTOLOGY_PATH":              f'"{onto}/reasoned.ttl"',
    "LOCAL_ANNOTATION_GUIDELINES_PATH": f'"{onto}/files/guidelines/rg_annotation_guidelines.md"',
    "LOCAL_ONTOLOGY_VERSION":           '"2.0"',
    "FAISS_INDEX_PATH":                 f'"{dw}/external_data/vector_stores/paraphrase-multilingual-mpnet-resolved"',
    "OPA_RAG_ONTO_STORAGE":             f'"{dw}/external_data/current_ontology"',
    "RAGATHA_D_STORAGE":                f'"{dw}/data/ragatha"',
}

with open(".env") as f:
    content = f.read()

for key, val in updates.items():
    pattern = rf'^{re.escape(key)}\s*=.*'
    if re.search(pattern, content, re.MULTILINE):
        content = re.sub(pattern, f'{key}={val}', content, flags=re.MULTILINE)
    else:
        content += f'\n{key}={val}\n'

with open(".env", "w") as f:
    f.write(content)
print(".env patched with local paths")
PYEOF

    # ── 5. Sync dependencies ─────────────────────────────────────────────────
    just sync

    # ── 6. Launch backend + frontend (same as `run`, no update/test/build) ───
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
        echo "ERROR: Backend port ${BACKEND_PORT} already in use. Stop the old backend and retry." >&2
        exit 1
    fi

    echo ""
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
