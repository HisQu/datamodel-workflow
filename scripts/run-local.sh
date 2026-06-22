#!/usr/bin/env sh
set -eu

PROJECT_DIR="$(pwd)"
CURRENT_WORKSPACE="$(cd "$PROJECT_DIR/.." && pwd)"
DEFAULT_WORKSPACE_NAME="$(basename "$CURRENT_WORKSPACE")"
DEFAULT_WORKSPACE_PARENT="$(cd "$CURRENT_WORKSPACE/.." && pwd)"
DEFAULT_DATAMODEL_BRANCH="local/ontology-2-barebones"
DEFAULT_ONTOLOGY_BRANCH="core2duo"
FRONTEND_PORT="${PORT:-3000}"
BACKEND_PORT="8000"
BACKEND_PID=""
UV_CMD="uv"
MISSING_ADMIN_FILE=""

if [ -t 1 ]; then
    CYAN='\033[36m'; GREEN='\033[32m'; YELLOW='\033[33m'; RED='\033[31m'; GRAY='\033[90m'; RESET='\033[0m'
else
    CYAN=''; GREEN=''; YELLOW=''; RED=''; GRAY=''; RESET=''
fi

banner() {
    printf '\n%s============================================================%s\n' "$CYAN" "$RESET"
    printf '%s  Local Ontology Setup%s\n' "$CYAN" "$RESET"
    printf '%s============================================================%s\n' "$CYAN" "$RESET"
}
step() { printf '\n%s-- %s%s\n' "$CYAN" "$*" "$RESET"; }
info() { printf '%s   %s%s\n' "$GRAY" "$*" "$RESET"; }
success() { printf '%s   OK: %s%s\n' "$GREEN" "$*" "$RESET"; }
warn() { printf '%s   WARNUNG: %s%s\n' "$YELLOW" "$*" "$RESET" >&2; }
fail() { printf '%s   FEHLER: %s%s\n' "$RED" "$*" "$RESET" >&2; exit 1; }
ask() {
    prompt="$1"; default="${2:-}"
    if [ -n "$default" ]; then printf '   > %s [%s]: ' "$prompt" "$default" >&2
    else printf '   > %s: ' "$prompt" >&2; fi
    IFS= read -r answer
    if [ -n "$answer" ]; then printf '%s' "$answer"; else printf '%s' "$default"; fi
}
ask_secret() {
    printf '   > %s: ' "$1" >&2
    stty -echo 2>/dev/null || true
    IFS= read -r answer
    stty echo 2>/dev/null || true
    printf '\n' >&2
    printf '%s' "$answer"
}
command_exists() { command -v "$1" >/dev/null 2>&1; }
ensure_tool() { command_exists "$1" || fail "$1 nicht gefunden. $2"; }
is_template_value() {
    value="${1:-}"
    [ -z "$value" ] || printf '%s' "$value" | grep -Eq '<[^>]+>|^[Cc]:/path/to/|^some-long-random-secret$'
}
env_get() {
    key="$1"; [ -f .env ] || return 0
    sed -n "s/^${key}=//p" .env | tail -n 1 | sed 's/^"//; s/"$//'
}
env_set() {
    key="$1"; value="$2"; tmp=".env.tmp.$$"
    escaped="$(printf '%s' "$value" | sed 's/[\\&]/\\&/g')"
    if grep -q "^${key}=" .env; then
        sed "s|^${key}=.*|${key}=\"${escaped}\"|" .env > "$tmp" && mv "$tmp" .env
    else printf '%s="%s"\n' "$key" "$value" >> .env; fi
}
env_set_raw() {
    key="$1"; value="$2"; tmp=".env.tmp.$$"
    escaped="$(printf '%s' "$value" | sed 's/[\\&]/\\&/g')"
    if grep -q "^${key}=" .env; then
        sed "s|^${key}=.*|${key}=${escaped}|" .env > "$tmp" && mv "$tmp" .env
    else printf '%s=%s\n' "$key" "$value" >> .env; fi
}
ensure_env_value() {
    key="$1"; default="$2"; prompt="$3"; current="$(env_get "$key")"
    if ! is_template_value "$current"; then success ".env: $key ist gesetzt."; return; fi
    value="$(ask "$prompt" "$default")"; [ -n "$value" ] || fail "$key darf nicht leer sein."
    env_set "$key" "$value"
}
ensure_env_path() {
    key="$1"; default="$2"; prompt="$3"; current="$(env_get "$key")"
    if ! is_template_value "$current" && [ -e "$current" ]; then success ".env: $key -> $current"; return; fi
    if ! is_template_value "$current"; then warn "$key zeigt auf einen nicht vorhandenen Pfad: $current"; fi
    value="$(ask "$prompt" "$default")"; [ -e "$value" ] || fail "Pfad existiert nicht: $value"
    absolute="$(cd "$(dirname "$value")" && pwd)/$(basename "$value")"
    env_set "$key" "$absolute"
}
ensure_deferred_file_path() {
    key="$1"; default="$2"; prompt="$3"; current="$(env_get "$key")"
    if ! is_template_value "$current" && [ -f "$current" ]; then success ".env: $key -> $current"; return; fi
    if ! is_template_value "$current"; then warn "$key zeigt auf eine fehlende Datei: $current"; fi
    value="$(ask "$prompt" "$default")"; [ -n "$value" ] || fail "$key darf nicht leer sein."
    parent="$(dirname "$value")"; [ -d "$parent" ] || fail "Zielordner existiert nicht: $parent"
    absolute="$(cd "$parent" && pwd)/$(basename "$value")"
    env_set "$key" "$absolute"
    if [ -f "$absolute" ]; then success ".env: $key -> $absolute"
    else warn "Die benoetigte Vektordatei fehlt noch: $absolute"; MISSING_ADMIN_FILE="$absolute"; fi
}
current_branch() { git -C "$1" branch --show-current 2>/dev/null || true; }
switch_branch() {
    repo="$1"; branch="$2"; label="$3"; required="${4:-0}"; current="$(current_branch "$repo")"
    if [ "$current" = "$branch" ]; then success "$label: Branch $branch ist aktiv."; return; fi
    warn "$label verwendet '${current:-unbekannt}'; erwartet wird '$branch'."
    choice="$(ask "Auf '$branch' wechseln? (j/n)" "j")"
    case "$choice" in
        j|J|y|Y|yes|Yes|YES)
            git -C "$repo" fetch origin || fail "Git fetch fuer $label ist fehlgeschlagen."
            if git -C "$repo" show-ref --verify --quiet "refs/heads/$branch"; then git -C "$repo" switch "$branch"
            else git -C "$repo" switch -c "$branch" "origin/$branch"; fi
            ;;
        *)
            if [ "$required" = "1" ]; then fail "Branch $branch ist fuer das lokale Ontologie-Setup erforderlich."
            else warn "$label bleibt auf Branch '${current:-unbekannt}'."; fi
            ;;
    esac
}
clone_ontology_repository() {
    destination="$1"; ssh_url='git@github.com:HisQu/Ontology-Development.git'; https_url='https://github.com/HisQu/Ontology-Development.git'
    info "Pruefe GitHub-Zugriff per SSH (empfohlen)."
    if GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND='ssh -o BatchMode=yes -o ConnectTimeout=8 -o StrictHostKeyChecking=accept-new' git ls-remote "$ssh_url" HEAD >/dev/null 2>&1; then
        info "Klone Ontology-Development per SSH."
        GIT_SSH_COMMAND='ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new' git clone --branch "$DEFAULT_ONTOLOGY_BRANCH" "$ssh_url" "$destination" && return
    fi
    warn "SSH ist nicht eingerichtet. Versuche HTTPS als Fallback."
    GIT_TERMINAL_PROMPT=0 git clone --branch "$DEFAULT_ONTOLOGY_BRANCH" "$https_url" "$destination" || fail "Clone fehlgeschlagen. Richte einen GitHub-SSH-Key oder Git Credential Manager ein und starte erneut."
}
cleanup() {
    if [ -n "$BACKEND_PID" ] && kill -0 "$BACKEND_PID" >/dev/null 2>&1; then
        kill "$BACKEND_PID" >/dev/null 2>&1 || true; wait "$BACKEND_PID" >/dev/null 2>&1 || true
    fi
}
trap cleanup EXIT INT TERM

banner
[ -d "$PROJECT_DIR/.git" ] || fail "Dieses Rezept muss im datamodel-workflow-Repository ausgefuehrt werden."

ensure_tool python "Bitte Python installieren."
instance_json="$(python "$PROJECT_DIR/scripts/select-local-instance.py" "$PROJECT_DIR")" || fail "Die lokale Instanz konnte nicht ausgewaehlt werden."
MEPHISTO_DIR="$(printf '%s' "$instance_json" | python -c 'import json,sys; print(json.load(sys.stdin)["workspace"])')"
ONTOLOGY_VERSION="$(printf '%s' "$instance_json" | python -c 'import json,sys; print(json.load(sys.stdin)["ontology_version"])')"
success "Instanz: $MEPHISTO_DIR (Ontologie v$ONTOLOGY_VERSION)"

step "1/7 Grundkonfiguration"
[ -f .env.example ] || fail ".env.example fehlt."
if [ ! -f .env ]; then
    cp .env.example .env
    success ".env wurde aus .env.example erstellt."
else
    overwrite_env="$(ask "Vorhandene .env mit .env.example ueberschreiben? (j/n)" "n")"
    case "$overwrite_env" in
        j|J|y|Y|yes|Yes|YES) cp .env.example .env; success ".env wurde mit .env.example ueberschrieben." ;;
        *) success "Vorhandene .env wird beibehalten." ;;
    esac
fi

step "2/7 Werkzeuge und Repositories"
ensure_tool git "Bitte Git installieren."
ensure_tool npm "Bitte Node.js/npm installieren."
ensure_tool python "Bitte Python installieren."
if ! command_exists uv; then
    warn "uv wurde nicht gefunden. Installation ueber python -m pip install uv wird versucht."
    python -m pip install uv
fi
ensure_tool uv "Bitte uv installieren oder PATH pruefen."
ONTOLOGY_DIR="$MEPHISTO_DIR/Ontology-Development"
if [ ! -d "$ONTOLOGY_DIR/.git" ]; then
    warn "Ontology-Development wurde nicht gefunden: $ONTOLOGY_DIR"
    existing="$(ask "Pfad zu einem vorhandenen Checkout (leer = automatisch klonen)" "")"
    if [ -n "$existing" ]; then [ -d "$existing/.git" ] || fail "Kein Git-Repository: $existing"; ONTOLOGY_DIR="$(cd "$existing" && pwd)"
    else clone_ontology_repository "$ONTOLOGY_DIR"; fi
fi
switch_branch "$PROJECT_DIR" "$DEFAULT_DATAMODEL_BRANCH" "datamodel-workflow"
switch_branch "$ONTOLOGY_DIR" "$DEFAULT_ONTOLOGY_BRANCH" "Ontology-Development" "1"

step "3/7 Lokale Ontologie und Guidelines"
for required in reasoned.ttl files/raw/annotation_label_classes.md; do
    [ -f "$ONTOLOGY_DIR/$required" ] || fail "Fehlt in Ontology-Development: $required"
done
guidelines="$ONTOLOGY_DIR/files/guidelines/rg_annotation_guidelines.md"
regenerate="j"
if [ -f "$guidelines" ]; then regenerate="$(ask "Guidelines neu generieren? (j/n)" "j")"; fi
case "$regenerate" in
    j|J|y|Y|yes|Yes|YES)
        info "Erzeuge Annotation-Label-TTL."
        (cd "$ONTOLOGY_DIR" && uv run --no-project --python 3.12 --with rdflib python src/rg_ontology_processor/mark_annotation_labels.py reasoned.ttl --class-list files/raw/annotation_label_classes.md --output files/processed/rg_ontology_annotation_labels.ttl)
        info "Erzeuge Annotationsrichtlinien."
        (cd "$ONTOLOGY_DIR" && uv run --no-project --python 3.12 --with rdflib python src/rg_ontology_processor/generate_annotation_guidelines.py files/processed/rg_ontology_annotation_labels.ttl --output_file files/guidelines/rg_annotation_guidelines.md)
        ;;
esac
[ -f "$guidelines" ] || fail "Guidelines fehlen weiterhin: $guidelines"
success "Ontologie und Guidelines sind vorhanden."

step "4/7 .env konfigurieren"
ensure_env_value MONGO_DB UserData "MongoDB-Datenbankname"
mongo_uri="$(env_get MONGO_URI)"
if is_template_value "$mongo_uri"; then
    mongo_uri="$(ask_secret "MONGO_URI (bei Bedarf bei den Admins erfragen)")"; [ -n "$mongo_uri" ] || fail "MONGO_URI ist erforderlich."
    env_set_raw MONGO_URI "$mongo_uri"
else success ".env: MONGO_URI ist gesetzt."; fi
ensure_env_value RG_RAW_COLLECTION RG_raw "Raw-Collection"
ensure_env_value ANNOTATION_COLLECTION annotations_test "Annotation-Test-Collection"
ensure_env_value ONTOLOGIES_COLLECTION ontologies_test "Ontology-Test-Collection"
env_set LOCAL_ONTOLOGY_PATH "$ONTOLOGY_DIR/reasoned.ttl"
env_set LOCAL_ANNOTATION_GUIDELINES_PATH "$guidelines"
env_set LOCAL_ONTOLOGY_VERSION "$ONTOLOGY_VERSION"
success ".env: lokale Instanz und Ontologie v$ONTOLOGY_VERSION sind gesetzt."
faiss_directory="$PROJECT_DIR/external_data/paraphrase-multilingual-mpnet_resolved"
mkdir -p "$faiss_directory"
ensure_deferred_file_path FAISS_INDEX_PATH "$faiss_directory/paraphrase-multilingual-mpnet_resolved" "Zielpfad der Save-Vector-/FAISS-Datei"
ensure_env_path RAGATHA_D_STORAGE "$PROJECT_DIR/data/ragatha" "Pfad zu RAGATHA_D_STORAGE"
ensure_env_path OPA_RAG_ONTO_STORAGE "$PROJECT_DIR/data/opa" "Pfad zu OPA_RAG_ONTO_STORAGE"
for key in GOOGLE_API_KEY OPENAI_API_KEY; do
    current="$(env_get "$key")"
    if is_template_value "$current"; then answer="$(ask_secret "Optional: $key (leer lassen zum Ueberspringen)")"; [ -z "$answer" ] || env_set "$key" "$answer"; fi
done

if [ -n "$MISSING_ADMIN_FILE" ]; then
    step "Aktion erforderlich"
    warn "Der lokale Start wird pausiert, bis die Vektordatei vorhanden ist."
    info "Kontaktiere die Admins und fordere folgende Save-Vector-/FAISS-Datei an:"
    printf '      %s\n' "$MISSING_ADMIN_FILE"
    info "Lege die Datei exakt unter diesem Pfad ab und starte danach erneut: just run-local"
    exit 0
fi

step "5/7 Abhaengigkeiten installieren"
if [ ! -d .venv ]; then info "Erstelle lokale Python-Umgebung .venv."; python -m venv .venv; fi
GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true SSH_ASKPASS=true GIT_SSH_COMMAND='ssh -o BatchMode=yes' uv lock --python 3.12
GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=true SSH_ASKPASS=true GIT_SSH_COMMAND='ssh -o BatchMode=yes' uv sync --python 3.12 --dev
(cd frontend && npm install)

step "6/7 Konfiguration pruefen"
if ! uv run --python 3.12 python -c "import socket,sys; s=socket.socket(socket.AF_INET, socket.SOCK_STREAM); rc=s.connect_ex(('127.0.0.1', 8000)); s.close(); sys.exit(1 if rc == 0 else 0)"; then
    fail "Backend-Port $BACKEND_PORT ist bereits belegt. Stoppe den alten Prozess und starte erneut."
fi
uv run --python 3.12 python -c "from dotenv import load_dotenv; load_dotenv('.env'); from src.datamodel_workflow import github_io; print(github_io._get_github_tags('Ontology-Development')); print(len(github_io.get_processed_ontology_content('$ONTOLOGY_VERSION')))" || fail "Der lokale Ontologie-Override konnte nicht geladen werden."

step "7/7 Anwendung starten"
success "Backend API: http://localhost:$BACKEND_PORT"
success "Frontend UI: http://localhost:$FRONTEND_PORT"
info "Mit Ctrl+C werden beide Server beendet. OPEN_BROWSER=0 deaktiviert das automatische Oeffnen."
if [ "${OPEN_BROWSER:-1}" = "1" ]; then
    (sleep 2; if [ "$(uname -s)" = Darwin ]; then open "http://localhost:$FRONTEND_PORT" >/dev/null 2>&1 || true
    elif command_exists xdg-open; then xdg-open "http://localhost:$FRONTEND_PORT" >/dev/null 2>&1 || true; fi) &
fi
uv run --python 3.12 uvicorn src.datamodel_workflow.app:app --host 0.0.0.0 --port "$BACKEND_PORT" --workers "${UVICORN_WORKERS:-1}" &
BACKEND_PID=$!
cd frontend
BROWSER=none PORT="$FRONTEND_PORT" npm run start
