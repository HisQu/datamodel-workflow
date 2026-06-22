$ErrorActionPreference = "Stop"

function Say([string]$msg) { Write-Host $msg }
function Warn([string]$msg) { Write-Warning $msg }
function Fail([string]$msg) { Write-Error $msg; exit 1 }
function Ask([string]$Prompt, [string]$Default = "") {
    if ($Default) { $r = Read-Host "$Prompt [$Default]" } else { $r = Read-Host $Prompt }
    if ([string]::IsNullOrWhiteSpace($r)) { return $Default }
    return $r
}
function Ask-Secret([string]$Prompt) {
    $s = Read-Host $Prompt -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}
function Test-Cmd([string]$cmd) { return [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
function Ensure-Cmd([string]$cmd, [string]$hint) { if (-not (Test-Cmd $cmd)) { Fail "$cmd nicht gefunden. $hint" } }
function Env-Get([string]$Key) {
    if (-not (Test-Path ".env")) { return "" }
    $line = Get-Content ".env" | Where-Object { $_ -match "^$([regex]::Escape($Key))=" } | Select-Object -Last 1
    if (-not $line) { return "" }
    $v = $line -replace "^$([regex]::Escape($Key))=", ""
    return ($v.Trim('"'))
}
function Env-Set([string]$Key, [string]$Value, [switch]$Raw) {
    if (-not (Test-Path ".env")) { New-Item -ItemType File -Path ".env" | Out-Null }
    $line = if ($Raw) { "$Key=$Value" } else { "$Key=`"$Value`"" }
    $content = Get-Content ".env"
    $found = $false
    $new = foreach ($l in $content) {
        if ($l -match "^$([regex]::Escape($Key))=") { $found = $true; $line } else { $l }
    }
    if ($found) { Set-Content -Path ".env" -Value $new }
    else { Add-Content -Path ".env" -Value $line }
}
function Ensure-EnvValue([string]$Key, [string]$Default, [string]$Prompt) {
    $current = Env-Get $Key
    if ($current) { Say ".env: $Key vorhanden."; return }
    $value = Ask $Prompt $Default
    if (-not $value) { Fail "$Key darf nicht leer sein." }
    Env-Set $Key $value
}
function Ensure-EnvPath([string]$Key, [string]$Default, [string]$Prompt) {
    $current = Env-Get $Key
    if ($current -and (Test-Path $current)) { Say ".env: $Key existiert ($current)."; return }
    if ($current -and -not (Test-Path $current)) { Warn ".env: $Key zeigt auf nicht vorhandenen Pfad: $current" }
    $value = Ask $Prompt $Default
    if (-not (Test-Path $value)) { Fail "Pfad existiert nicht: $value" }
    Env-Set $Key (Resolve-Path $value).Path
}
function Current-Branch([string]$Repo) {
    try { return (git -C $Repo branch --show-current 2>$null).Trim() } catch { return "" }
}
function Switch-Branch([string]$Repo, [string]$Branch, [string]$Label) {
    $current = Current-Branch $Repo
    if ($current -eq $Branch) { Say "${Label}: Branch passt ($Branch)."; return }
    Say "${Label}: aktueller Branch ist '$current', erwartet '$Branch'."
    $choice = Ask "Auf '$Branch' wechseln? (j/n)" "j"
    if ($choice -match '^(j|J|y|Y|yes|Yes|YES)$') {
        git -C $Repo fetch origin
        git -C $Repo show-ref --verify --quiet "refs/heads/$Branch"
        if ($LASTEXITCODE -eq 0) { git -C $Repo switch $Branch }
        else { git -C $Repo switch -c $Branch "origin/$Branch" }
    }
}

Ensure-Cmd git "Bitte Git installieren."
Ensure-Cmd npm "Bitte Node/npm installieren."
Ensure-Cmd python "Bitte Python installieren."
if (-not (Test-Cmd uv)) {
    Warn "uv nicht gefunden. Versuche Installation über python -m pip install uv."
    python -m pip install uv
}
Ensure-Cmd uv "Bitte uv installieren oder PATH prüfen."

$ProjectDir = (Get-Location).Path
if (-not (Test-Path (Join-Path $ProjectDir ".git"))) { Fail "Dieses Rezept muss im datamodel-workflow-Repository ausgeführt werden." }
$DefaultMephistoDir = (Resolve-Path (Join-Path $ProjectDir "..")).Path
$MephistoDir = Ask "MEPHISTO-Basisordner" $DefaultMephistoDir
if (-not (Test-Path $MephistoDir)) { New-Item -ItemType Directory -Path $MephistoDir | Out-Null }
$MephistoDir = (Resolve-Path $MephistoDir).Path

$OntologyDir = Join-Path $MephistoDir "Ontology-Development"
if (-not (Test-Path (Join-Path $OntologyDir ".git"))) {
    Warn "Ontology-Development wurde nicht neben datamodel-workflow gefunden: $OntologyDir"
    $existing = Ask "Pfad zu existierendem Ontology-Development oder leer für Clone" ""
    if ($existing) {
        $OntologyDir = (Resolve-Path $existing).Path
        if (-not (Test-Path (Join-Path $OntologyDir ".git"))) { Fail "Kein Git-Repository: $OntologyDir" }
    } else {
        $repoUrl = Ask "Clone-URL für Ontology-Development" "https://github.com/HisQu/Ontology-Development"
        git clone $repoUrl $OntologyDir
    }
}

Switch-Branch $ProjectDir "local/ontology-2-barebones" "datamodel-workflow"
Switch-Branch $OntologyDir "core2duo" "Ontology-Development"

$required = @("reasoned.ttl", "files/raw/annotation_label_classes.md")
foreach ($r in $required) {
    if (-not (Test-Path (Join-Path $OntologyDir $r))) { Fail "Fehlt in Ontology-Development: $r" }
}
$guidelines = Join-Path $OntologyDir "files/guidelines/rg_annotation_guidelines.md"
if (-not (Test-Path $guidelines)) {
    Warn "Guidelines fehlen. Versuche Generierung mit 'just guidelines'."
    Ensure-Cmd just "Bitte just installieren."
    Push-Location $OntologyDir; just guidelines; Pop-Location
} else {
    $regen = Ask "Guidelines aus lokaler Ontologie neu generieren? (j/n)" "j"
    if ($regen -match '^(j|J|y|Y|yes|Yes|YES)$') { Push-Location $OntologyDir; just guidelines; Pop-Location }
}
if (-not (Test-Path $guidelines)) { Fail "Guidelines fehlen weiterhin." }

if (-not (Test-Path ".env")) { Warn ".env fehlt. Lege neue .env an."; New-Item -ItemType File -Path ".env" | Out-Null }
Ensure-EnvValue "MONGO_DB" "UserData" "MongoDB-Datenbankname"
if (-not (Env-Get "MONGO_URI")) {
    $mongo = Ask-Secret "MONGO_URI eintragen, z.B. mongodb://<user>:<password>@94.16.31.179:27017/UserData"
    if (-not $mongo) { Fail "MONGO_URI ist erforderlich." }
    Env-Set "MONGO_URI" $mongo -Raw
} else { Say ".env: MONGO_URI vorhanden." }
Ensure-EnvValue "RG_RAW_COLLECTION" "RG_raw" "Raw-Collection"
Ensure-EnvValue "ANNOTATION_COLLECTION" "annotations_test" "Annotation-Test-Collection"
Ensure-EnvValue "ONTOLOGIES_COLLECTION" "ontologies_test" "Ontology-Test-Collection"
Ensure-EnvPath "LOCAL_ONTOLOGY_PATH" (Join-Path $OntologyDir "reasoned.ttl") "Pfad zu reasoned.ttl"
Ensure-EnvPath "LOCAL_ANNOTATION_GUIDELINES_PATH" $guidelines "Pfad zu rg_annotation_guidelines.md"
Ensure-EnvValue "LOCAL_ONTOLOGY_VERSION" "2.0" "Lokale Ontologie-Version"
Ensure-EnvPath "FAISS_INDEX_PATH" (Join-Path $ProjectDir "external_data/vector_stores/paraphrase-multilingual-mpnet-resolved") "Pfad zum FAISS-Index"
Ensure-EnvPath "RAGATHA_D_STORAGE" (Join-Path $ProjectDir "data/ragatha") "Pfad zu RAGATHA_D_STORAGE"
Ensure-EnvPath "OPA_RAG_ONTO_STORAGE" (Join-Path $ProjectDir "external_data/current_ontology") "Pfad zu OPA_RAG_ONTO_STORAGE"

foreach ($key in @("GEMINI_API_KEY", "OPENAI_API_KEY")) {
    if (-not (Env-Get $key)) {
        $answer = Ask-Secret "Optional: $key eintragen? Leer lassen zum Überspringen"
        if ($answer) { Env-Set $key $answer }
    }
}

if (-not (Test-Path ".venv")) {
    Say "Erstelle lokale Python-venv (.venv)."
    python -m venv .venv
}

Say "Synchronisiere Backend-Abhängigkeiten."
$env:GIT_TERMINAL_PROMPT="0"; $env:GIT_ASKPASS="true"; $env:SSH_ASKPASS="true"; $env:GIT_SSH_COMMAND="ssh -oBatchMode=yes"
uv lock --python 3.12
uv sync --python 3.12 --dev
Say "Synchronisiere Frontend-Abhängigkeiten."
Push-Location "frontend"; npm install; Pop-Location

$BackendPort = 8000
$FrontendPort = if ($env:PORT) { $env:PORT } else { "3000" }
$busy = uv run --python 3.12 python -c "import socket,sys; s=socket.socket(socket.AF_INET, socket.SOCK_STREAM); rc=s.connect_ex(('127.0.0.1', 8000)); s.close(); sys.exit(0 if rc == 0 else 1)"
if ($LASTEXITCODE -eq 0) { Fail "Backend-Port $BackendPort ist bereits belegt. Stoppe den alten Prozess und starte erneut." }

Say "Prüfe lokalen Ontologie-Override."
uv run --python 3.12 python -c "from dotenv import load_dotenv; load_dotenv('.env'); from src.datamodel_workflow import github_io; print(github_io._get_github_tags('Ontology-Development')); print(len(github_io.get_processed_ontology_content('2.0')))"

Say "Backend API:  http://localhost:$BackendPort"
Say "Frontend UI:  http://localhost:$FrontendPort"
Say "Setze OPEN_BROWSER=0, um Auto-Open zu deaktivieren."

$backend = Start-Process -FilePath "uv" -ArgumentList @("run", "--python", "3.12", "uvicorn", "src.datamodel_workflow.app:app", "--host", "0.0.0.0", "--port", "$BackendPort", "--workers", "1") -PassThru -NoNewWindow
Start-Sleep -Seconds 2
if ($env:OPEN_BROWSER -ne "0") { Start-Process "http://localhost:$FrontendPort" }
try {
    Push-Location "frontend"
    $env:BROWSER="none"
    $env:PORT="$FrontendPort"
    npm run start
} finally {
    Pop-Location
    if ($backend -and -not $backend.HasExited) { Stop-Process -Id $backend.Id -Force }
}
