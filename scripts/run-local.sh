#!/usr/bin/env sh
set -eu

UV_CMD="{{uv_exec}}"
PROJECT_DIR="$(pwd)"
DEFAULT_MEPHISTO_DIR="$(cd "$PROJECT_DIR/.." >/dev/null 2>&1 && pwd)"
DEFAULT_ONTOLOGY_URL="https://github.com/HisQu/Ontology-Development"
DEFAULT_DATAMODEL_BRANCH="local/ontology-2-barebones"
DEFAULT_ONTOLOGY_BRANCH="core2duo"
FRONTEND_PORT="${PORT:-3000}"
BACKEND_PORT="8000"
BACKEND_PID=""

say() { printf '%s\n' "$*"; }
warn() { printf 'WARN: %s\n' "$*" >&2; }
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

ask() {
    prompt="$1"
    default="${2:-}"
    if [ -n "$default" ]; then
        printf '%s [%s]: ' "$prompt" "$default" >&2
    else
        printf '%s: ' "$prompt" >&2
    fi
    IFS= read -r answer
    if [ -z "$answer" ]; then
        printf '%s' "$default"
    else
        printf '%s' "$answer"
    fi
}

ask_secret() {
    prompt="$1"
    default_present="${2:-0}"
    if [ "$default_present" = "1" ]; then
        printf '%s [vorhanden, leer lassen = behalten]: ' "$prompt" >&2
    else
        printf '%s: ' "$prompt" >&2
    fi
    stty -echo 2>/dev/null || true
    IFS= read -r answer
    stty echo 2>/dev/null || true
    printf '\n' >&2
    printf '%s' "$answer"
}

command_exists() { command -v "$1" >/dev/null 2>&1; }

ensure_tool() {
    tool="$1"
    hint="$2"
    command_exists "$tool" || fail "$tool nicht gefunden. $hint"
}

ensure_uv() {
    if command_exists "$UV_CMD"; then
        return 0
    fi
    if command_exists uv; then
        UV_CMD="uv"
        return 0
    fi
    warn "uv nicht gefunden. Versuche Installation über python -m pip install uv."
    ensure_tool python "Bitte Python installieren oder aktivieren."
    python -m pip install uv
    if command_exists "$UV_CMD"; then
        return 0
    fi
    if command_exists uv; then
        UV_CMD="uv"
        return 0
    fi
    fail "uv konnte nicht installiert oder im PATH gefunden werden."
}

normalize_path() {
    # Convert existing relative paths to absolute paths. Non-existing values remain unchanged.
    candidate="$1"
    if [ -e "$candidate" ]; then
        cd "$candidate" 2>/dev/null && pwd
    else
        printf '%s' "$candidate"
    fi
}

current_branch() {
    git -C "$1" branch --show-current 2>/dev/null || true
}

switch_branch() {
    repo_dir="$1"
    branch="$2"
    label="$3"
    current="$(current_branch "$repo_dir")"
    if [ "$current" = "$branch" ]; then
        say "$label: Branch passt ($branch)."
        return 0
    fi
    say "$label: aktueller Branch ist '${current:-unknown}', erwartet '$branch'."
    choice="$(ask "Auf '$branch' wechseln? (j/n)" "j")"
    case "$choice" in
        j|J|y|Y|yes|Yes|YES)
            git -C "$repo_dir" fetch origin || true
            if git -C "$repo_dir" show-ref --verify --quiet "refs/heads/$branch"; then
                git -C "$repo_dir" switch "$branch"
            else
                git -C "$repo_dir" switch -c "$branch" "origin/$branch"
            fi
            ;;
        *) warn "$label bleibt auf Branch '${current:-unknown}'." ;;
    esac
}

env_get() {
    key="$1"
    [ -f .env ] || return 0
    sed -n "s/^${key}=//p" .env | tail -n 1 | sed 's/^"//; s/"$//'
}

env_set() {
    key="$1"
    value="$2"
    tmp=".env.tmp.$$"
    escaped="$(printf '%s' "$value" | sed 's/[\\&]/\\&/g')"
    if [ -f .env ] && grep -q "^${key}=" .env; then
        sed "s|^${key}=.*|${key}=\"${escaped}\"|" .env > "$tmp"
        mv "$tmp" .env
    else
        [ -f .env ] || : > .env
        printf '%s="%s"\n' "$key" "$value" >> .env
    fi
}

env_set_raw() {
    key="$1"
    value="$2"
    tmp=".env.tmp.$$"
    escaped="$(printf '%s' "$value" | sed 's/[\\&]/\\&/g')"
    if [ -f .env ] && grep -q "^${key}=" .env; then
        sed "s|^${key}=.*|${key}=${escaped}|" .env > "$tmp"
        mv "$tmp" .env
    else
        [ -f .env ] || : > .env
        printf '%s=%s\n' "$key" "$value" >> .env
    fi
}

ensure_env_value() {
    key="$1"
    default="$2"
    description="$3"
    current="$(env_get "$key")"
    if [ -n "$current" ]; then
        say ".env: $key vorhanden."
        return 0
    fi
    value="$(ask "$description" "$default")"
    [ -n "$value" ] || fail "$key darf nicht leer sein."
    env_set "$key" "$value"
}

ensure_env_path() {
    key="$1"
    default="$2"
    description="$3"
    current="$(env_get "$key")"
    if [ -n "$current" ] && [ -e "$current" ]; then
        say ".env: $key existiert ($current)."
        return 0
    fi
    if [ -n "$current" ] && [ ! -e "$current" ]; then
        warn ".env: $key zeigt auf nicht vorhandenen Pfad: $current"
    fi
    value="$(ask "$description" "$default")"
    [ -e "$value" ] || fail "Pfad existiert nicht: $value"
    env_set "$key" "$value"
}

ensure_optional_api_key() {
    key="$1"
    current="$(env_get "$key")"
    if [ -n "$current" ]; then
        return 0
    fi
    answer="$(ask_secret "Optional: $key eintragen? Leer lassen zum Überspringen" 0)"
    if [ -n "$answer" ]; then
        env_set "$key" "$answer"
    fi
}

cleanup() {
    if [ -n "${BACKEND_PID}" ] && kill -0 "${BACKEND_PID}" >/dev/null 2>&1; then
        kill "${BACKEND_PID}" >/dev/null 2>&1 || true
        wait "${BACKEND_PID}" >/dev/null 2>&1 || true
    fi
}
trap cleanup EXIT INT TERM

ensure_tool git "Bitte Git installieren."
ensure_tool npm "Bitte Node/npm installieren."
ensure_tool python "Bitte Python installieren."
ensure_uv

if [ ! -d "$PROJECT_DIR/.git" ]; then
    fail "Dieses Rezept muss im datamodel-workflow-Repository ausgeführt werden."
fi

MEPHISTO_DIR="$(ask "MEPHISTO-Basisordner" "$DEFAULT_MEPHISTO_DIR")"
mkdir -p "$MEPHISTO_DIR"
MEPHISTO_DIR="$(cd "$MEPHISTO_DIR" && pwd)"

ONTOLOGY_DIR="$MEPHISTO_DIR/Ontology-Development"
if [ ! -d "$ONTOLOGY_DIR/.git" ]; then
    warn "Ontology-Development wurde nicht neben datamodel-workflow gefunden: $ONTOLOGY_DIR"
    existing="$(ask "Pfad zu existierendem Ontology-Development oder leer für Clone" "")"
    if [ -n "$existing" ]; then
        ONTOLOGY_DIR="$(normalize_path "$existing")"
        [ -d "$ONTOLOGY_DIR/.git" ] || fail "Kein Git-Repository: $ONTOLOGY_DIR"
    else
        repo_url="$(ask "Clone-URL für Ontology-Development" "$DEFAULT_ONTOLOGY_URL")"
        git clone "$repo_url" "$ONTOLOGY_DIR"
    fi
fi

switch_branch "$PROJECT_DIR" "$DEFAULT_DATAMODEL_BRANCH" "datamodel-workflow"
switch_branch "$ONTOLOGY_DIR" "$DEFAULT_ONTOLOGY_BRANCH" "Ontology-Development"

missing_required="0"
for required in \
    "reasoned.ttl" \
    "files/raw/annotation_label_classes.md"
do
    if [ ! -f "$ONTOLOGY_DIR/$required" ]; then
        warn "Fehlt in Ontology-Development: $required"
        missing_required="1"
    fi
done
[ "$missing_required" = "0" ] || fail "Pflichtdateien fehlen im Ontology-Development-Checkout."

if [ ! -f "$ONTOLOGY_DIR/files/guidelines/rg_annotation_guidelines.md" ]; then
    warn "Guidelines fehlen. Versuche Generierung mit 'just guidelines'."
    ensure_tool just "Bitte just installieren."
    (cd "$ONTOLOGY_DIR" && just guidelines)
else
    regenerate="$(ask "Guidelines aus lokaler Ontologie neu generieren? (j/n)" "j")"
    case "$regenerate" in
        j|J|y|Y|yes|Yes|YES)
            ensure_tool just "Bitte just installieren."
            (cd "$ONTOLOGY_DIR" && just guidelines)
            ;;
        *) say "Guideline-Generierung übersprungen." ;;
    esac
fi
[ -f "$ONTOLOGY_DIR/files/guidelines/rg_annotation_guidelines.md" ] || fail "Guidelines fehlen weiterhin."

[ -f .env ] || { warn ".env fehlt. Lege neue .env an."; : > .env; }

ensure_env_value "MONGO_DB" "UserData" "MongoDB-Datenbankname"
if [ -z "$(env_get MONGO_URI)" ]; then
    mongo_uri="$(ask_secret "MONGO_URI eintragen, z.B. mongodb://<user>:<password>@94.16.31.179:27017/UserData" 0)"
    [ -n "$mongo_uri" ] || fail "MONGO_URI ist erforderlich."
    env_set_raw "MONGO_URI" "$mongo_uri"
else
    say ".env: MONGO_URI vorhanden."
fi
ensure_env_value "RG_RAW_COLLECTION" "RG_raw" "Raw-Collection"
ensure_env_value "ANNOTATION_COLLECTION" "annotations_test" "Annotation-Test-Collection"
ensure_env_value "ONTOLOGIES_COLLECTION" "ontologies_test" "Ontology-Test-Collection"

ensure_env_path "LOCAL_ONTOLOGY_PATH" "$ONTOLOGY_DIR/reasoned.ttl" "Pfad zu reasoned.ttl"
ensure_env_path "LOCAL_ANNOTATION_GUIDELINES_PATH" "$ONTOLOGY_DIR/files/guidelines/rg_annotation_guidelines.md" "Pfad zu rg_annotation_guidelines.md"
ensure_env_value "LOCAL_ONTOLOGY_VERSION" "2.0" "Lokale Ontologie-Version"

ensure_env_path "FAISS_INDEX_PATH" "$PROJECT_DIR/external_data/vector_stores/paraphrase-multilingual-mpnet-resolved" "Pfad zum FAISS-Index"
ensure_env_path "RAGATHA_D_STORAGE" "$PROJECT_DIR/data/ragatha" "Pfad zu RAGATHA_D_STORAGE"
ensure_env_path "OPA_RAG_ONTO_STORAGE" "$PROJECT_DIR/external_data/current_ontology" "Pfad zu OPA_RAG_ONTO_STORAGE"

ensure_optional_api_key "GEMINI_API_KEY"
ensure_optional_api_key "OPENAI_API_KEY"

if [ ! -d ".venv" ]; then
    say "Erstelle lokale Python-venv (.venv)."
    python -m venv .venv
fi

say "Synchronisiere Backend- und Frontend-Abhängigkeiten."
just sync

if ! "$UV_CMD" run --python 3.12 python -c "import socket,sys; s=socket.socket(socket.AF_INET, socket.SOCK_STREAM); rc=s.connect_ex(('127.0.0.1', 8000)); s.close(); sys.exit(1 if rc == 0 else 0)"; then
    fail "Backend-Port ${BACKEND_PORT} ist bereits belegt. Stoppe den alten Prozess und starte erneut."
fi

say "Prüfe lokalen Ontologie-Override."
"$UV_CMD" run --python 3.12 python -c "from dotenv import load_dotenv; load_dotenv('.env'); from src.datamodel_workflow import github_io; print(github_io._get_github_tags('Ontology-Development')); print(len(github_io.get_processed_ontology_content('2.0')))"

say "Backend API:  http://localhost:${BACKEND_PORT}"
say "Frontend UI:  http://localhost:${FRONTEND_PORT}"
say "Setze OPEN_BROWSER=0, um Auto-Open zu deaktivieren."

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

"$UV_CMD" run --python 3.12 uvicorn src.datamodel_workflow.app:app --host 0.0.0.0 --port "$BACKEND_PORT" --workers "${UVICORN_WORKERS:-1}" &
BACKEND_PID=$!
cd frontend
BROWSER=none PORT="$FRONTEND_PORT" npm run start
