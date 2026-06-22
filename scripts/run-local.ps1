$ErrorActionPreference = "Stop"

try {
    $utf8 = [System.Text.UTF8Encoding]::new($false)
    [Console]::InputEncoding = $utf8
    [Console]::OutputEncoding = $utf8
    $global:OutputEncoding = $utf8
} catch {
    # ASCII-only status messages remain readable on older terminals.
}

$script:MissingAdminFiles = [System.Collections.Generic.List[string]]::new()

function Write-Banner {
    Write-Host ""
    Write-Host "============================================================" -ForegroundColor DarkCyan
    Write-Host "  Local Ontology Setup" -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor DarkCyan
}
function Write-Step([string]$Title) {
    Write-Host ""
    Write-Host "-- $Title" -ForegroundColor Cyan
}
function Info([string]$Message) { Write-Host "   $Message" -ForegroundColor DarkGray }
function Success([string]$Message) { Write-Host "   OK: $Message" -ForegroundColor Green }
function Warn([string]$Message) { Write-Host "   WARNUNG: $Message" -ForegroundColor Yellow }
function Fail([string]$Message) { Write-Host "   FEHLER: $Message" -ForegroundColor Red; exit 1 }
function Ask([string]$Prompt, [string]$Default = "") {
    $suffix = if ($Default) { " [$Default]" } else { "" }
    Write-Host "   > $Prompt$suffix`: " -NoNewline -ForegroundColor White
    $answer = Read-Host
    if ([string]::IsNullOrWhiteSpace($answer)) { return $Default }
    return $answer.Trim()
}
function Ask-Secret([string]$Prompt) {
    Write-Host "   > $Prompt`: " -NoNewline -ForegroundColor White
    $secret = Read-Host -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}
function Test-Cmd([string]$Command) {
    return [bool](Get-Command $Command -ErrorAction SilentlyContinue)
}
function Ensure-Cmd([string]$Command, [string]$Hint) {
    if (-not (Test-Cmd $Command)) { Fail "$Command nicht gefunden. $Hint" }
}
function Test-TemplateValue([string]$Value) {
    if ([string]::IsNullOrWhiteSpace($Value)) { return $true }
    return $Value -match '<[^>]+>' -or
        $Value -match '(?i)^C:/path/to/' -or
        $Value -eq 'some-long-random-secret'
}
function Env-Get([string]$Key) {
    if (-not (Test-Path -LiteralPath '.env')) { return "" }
    $line = Get-Content -LiteralPath '.env' -Encoding UTF8 |
        Where-Object { $_ -match "^$([regex]::Escape($Key))=" } |
        Select-Object -Last 1
    if (-not $line) { return "" }
    $value = $line -replace "^$([regex]::Escape($Key))=", ""
    return $value.Trim().Trim('"')
}
function Env-Set([string]$Key, [string]$Value, [switch]$Raw) {
    $line = if ($Raw) { "$Key=$Value" } else { "$Key=`"$Value`"" }
    $lines = if (Test-Path -LiteralPath '.env') {
        [System.IO.File]::ReadAllLines((Resolve-Path '.env'))
    } else {
        @()
    }
    $found = $false
    $updated = foreach ($existingLine in $lines) {
        if ($existingLine -match "^$([regex]::Escape($Key))=") {
            $found = $true
            $line
        } else {
            $existingLine
        }
    }
    if (-not $found) { $updated = @($updated) + $line }
    [System.IO.File]::WriteAllLines((Join-Path (Get-Location) '.env'), $updated, [System.Text.UTF8Encoding]::new($false))
}
function Ensure-EnvValue([string]$Key, [string]$Default, [string]$Prompt) {
    $current = Env-Get $Key
    if (-not (Test-TemplateValue $current)) { Success ".env: $Key ist gesetzt."; return }
    $value = Ask $Prompt $Default
    if ([string]::IsNullOrWhiteSpace($value)) { Fail "$Key darf nicht leer sein." }
    Env-Set $Key $value
}
function Ensure-EnvPath([string]$Key, [string]$Default, [string]$Prompt) {
    $current = Env-Get $Key
    if (-not (Test-TemplateValue $current) -and (Test-Path -LiteralPath $current)) {
        Success ".env: $Key -> $current"
        return
    }
    if (-not (Test-TemplateValue $current)) { Warn "$Key zeigt auf einen nicht vorhandenen Pfad: $current" }
    $value = Ask $Prompt $Default
    if (-not (Test-Path -LiteralPath $value)) { Fail "Pfad existiert nicht: $value" }
    $envPath = (Resolve-Path -LiteralPath $value).Path.Replace('\', '/')
    Env-Set $Key $envPath
}
function Ensure-DeferredFilePath([string]$Key, [string]$Default, [string]$Prompt) {
    $current = Env-Get $Key
    if (-not (Test-TemplateValue $current) -and (Test-Path -LiteralPath $current -PathType Leaf)) {
        Success ".env: $Key -> $current"
        return
    }
    if (-not (Test-TemplateValue $current)) { Warn "$Key zeigt auf eine fehlende Datei: $current" }
    $value = Ask $Prompt $Default
    if ([string]::IsNullOrWhiteSpace($value)) { Fail "$Key darf nicht leer sein." }
    $absolutePath = [System.IO.Path]::GetFullPath($value)
    Env-Set $Key $absolutePath.Replace('\', '/')
    if (Test-Path -LiteralPath $absolutePath -PathType Leaf) {
        Success ".env: $Key -> $absolutePath"
    } else {
        Warn "Die benoetigte Vektordatei fehlt noch: $absolutePath"
        $script:MissingAdminFiles.Add($absolutePath)
    }
}
function Current-Branch([string]$Repo) {
    $branch = & git -C $Repo branch --show-current 2>$null
    if ($LASTEXITCODE -ne 0) { return "" }
    return "$branch".Trim()
}
function Switch-Branch([string]$Repo, [string]$Branch, [string]$Label, [switch]$Required) {
    $current = Current-Branch $Repo
    if ($current -eq $Branch) { Success "${Label}: Branch $Branch ist aktiv."; return }
    Warn "$Label verwendet '$current'; erwartet wird '$Branch'."
    $choice = Ask "Auf '$Branch' wechseln? (j/n)" "j"
    if ($choice -notmatch '^(j|J|y|Y|yes|Yes|YES)$') {
        if ($Required) { Fail "Branch $Branch ist fuer das lokale Ontologie-Setup erforderlich." }
        return
    }
    & git -C $Repo fetch origin
    if ($LASTEXITCODE -ne 0) { Fail "Git fetch fuer $Label ist fehlgeschlagen." }
    & git -C $Repo show-ref --verify --quiet "refs/heads/$Branch"
    if ($LASTEXITCODE -eq 0) { & git -C $Repo switch $Branch }
    else { & git -C $Repo switch -c $Branch "origin/$Branch" }
    if ($LASTEXITCODE -ne 0) { Fail "Branch $Branch konnte fuer $Label nicht aktiviert werden." }
}
function Clone-OntologyRepository([string]$Destination) {
    $sshUrl = 'git@github.com:HisQu/Ontology-Development.git'
    $httpsUrl = 'https://github.com/HisQu/Ontology-Development.git'
    $oldPrompt = $env:GIT_TERMINAL_PROMPT
    $oldSshCommand = $env:GIT_SSH_COMMAND
    $oldErrorActionPreference = $ErrorActionPreference
    try {
        $env:GIT_TERMINAL_PROMPT = '0'
        $env:GIT_SSH_COMMAND = 'ssh -o BatchMode=yes -o ConnectTimeout=8 -o StrictHostKeyChecking=accept-new'
        Info "Pruefe GitHub-Zugriff per SSH (empfohlen)."
        $ErrorActionPreference = 'SilentlyContinue'
        & git ls-remote $sshUrl HEAD >$null 2>&1
        $sshAvailable = $LASTEXITCODE -eq 0
        $ErrorActionPreference = $oldErrorActionPreference
        if ($sshAvailable) {
            Info "Klone Ontology-Development per SSH."
            & git clone --branch core2duo $sshUrl $Destination
            if ($LASTEXITCODE -eq 0) { return }
        }
        Warn "SSH ist nicht eingerichtet. Versuche HTTPS als Fallback."
        & git clone --branch core2duo $httpsUrl $Destination
        if ($LASTEXITCODE -ne 0) {
            Fail "Clone fehlgeschlagen. Richte einen GitHub-SSH-Key oder den Git Credential Manager ein und starte erneut."
        }
    } finally {
        $ErrorActionPreference = $oldErrorActionPreference
        $env:GIT_TERMINAL_PROMPT = $oldPrompt
        $env:GIT_SSH_COMMAND = $oldSshCommand
    }
}

Write-Banner

$ProjectDir = (Get-Location).Path
if (-not (Test-Path -LiteralPath (Join-Path $ProjectDir '.git'))) {
    Fail "Dieses Rezept muss im datamodel-workflow-Repository ausgefuehrt werden."
}

Write-Step "1/7 Grundkonfiguration"
if (-not (Test-Path -LiteralPath '.env.example')) { Fail ".env.example fehlt." }
if (-not (Test-Path -LiteralPath '.env')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
    Success ".env wurde aus .env.example erstellt."
} else {
    $overwriteEnv = Ask "Vorhandene .env mit .env.example ueberschreiben? (j/n)" "n"
    if ($overwriteEnv -match '^(j|J|y|Y|yes|Yes|YES)$') {
        Copy-Item -LiteralPath '.env.example' -Destination '.env' -Force
        Success ".env wurde mit .env.example ueberschrieben."
    } else {
        Success "Vorhandene .env wird beibehalten."
    }
}

$currentWorkspace = Split-Path $ProjectDir -Parent
$defaultWorkspaceName = Split-Path $currentWorkspace -Leaf
$workspaceParent = Split-Path $currentWorkspace -Parent
$workspaceName = Ask "Name des Arbeitsordners" $defaultWorkspaceName
if ($workspaceName.IndexOfAny([System.IO.Path]::GetInvalidFileNameChars()) -ge 0) {
    Fail "Der Ordnername enthaelt ungueltige Zeichen: $workspaceName"
}
$MephistoDir = Join-Path $workspaceParent $workspaceName
if (-not (Test-Path -LiteralPath $MephistoDir)) {
    New-Item -ItemType Directory -Path $MephistoDir | Out-Null
    Success "Arbeitsordner angelegt: $MephistoDir"
} else {
    Success "Arbeitsordner verwendet: $MephistoDir"
}
$MephistoDir = (Resolve-Path -LiteralPath $MephistoDir).Path

Write-Step "2/7 Werkzeuge und Repositories"
Ensure-Cmd git "Bitte Git installieren."
Ensure-Cmd npm "Bitte Node.js/npm installieren."
Ensure-Cmd python "Bitte Python installieren."
if (-not (Test-Cmd uv)) {
    Warn "uv wurde nicht gefunden. Installation ueber python -m pip install uv wird versucht."
    & python -m pip install uv
}
Ensure-Cmd uv "Bitte uv installieren oder PATH pruefen."

$OntologyDir = Join-Path $MephistoDir 'Ontology-Development'
if (-not (Test-Path -LiteralPath (Join-Path $OntologyDir '.git'))) {
    Warn "Ontology-Development wurde nicht gefunden: $OntologyDir"
    $existing = Ask "Pfad zu einem vorhandenen Checkout (leer = automatisch klonen)" ""
    if ($existing) {
        if (-not (Test-Path -LiteralPath (Join-Path $existing '.git'))) { Fail "Kein Git-Repository: $existing" }
        $OntologyDir = (Resolve-Path -LiteralPath $existing).Path
    } else {
        Clone-OntologyRepository $OntologyDir
    }
}
Switch-Branch $ProjectDir 'local/ontology-2-barebones' 'datamodel-workflow'
Switch-Branch $OntologyDir 'core2duo' 'Ontology-Development' -Required

Write-Step "3/7 Lokale Ontologie und Guidelines"
$required = @('reasoned.ttl', 'files/raw/annotation_label_classes.md')
foreach ($requiredFile in $required) {
    if (-not (Test-Path -LiteralPath (Join-Path $OntologyDir $requiredFile))) {
        Fail "Fehlt in Ontology-Development: $requiredFile"
    }
}
$guidelines = Join-Path $OntologyDir 'files/guidelines/rg_annotation_guidelines.md'
$regenerate = $true
if (Test-Path -LiteralPath $guidelines) {
    $answer = Ask "Guidelines neu generieren? (j/n)" "j"
    $regenerate = $answer -match '^(j|J|y|Y|yes|Yes|YES)$'
}
if ($regenerate) {
    Push-Location $OntologyDir
    try {
        Info "Erzeuge Annotation-Label-TTL."
        & uv run --no-project --python 3.12 --with rdflib python src/rg_ontology_processor/mark_annotation_labels.py reasoned.ttl --class-list files/raw/annotation_label_classes.md --output files/processed/rg_ontology_annotation_labels.ttl
        if ($LASTEXITCODE -ne 0) { Fail "Annotation-Label-TTL konnte nicht erzeugt werden." }
        Info "Erzeuge Annotationsrichtlinien."
        & uv run --no-project --python 3.12 --with rdflib python src/rg_ontology_processor/generate_annotation_guidelines.py files/processed/rg_ontology_annotation_labels.ttl --output_file files/guidelines/rg_annotation_guidelines.md
        if ($LASTEXITCODE -ne 0) { Fail "Guideline-Generierung ist fehlgeschlagen." }
    } finally {
        Pop-Location
    }
}
if (-not (Test-Path -LiteralPath $guidelines)) { Fail "Guidelines fehlen weiterhin: $guidelines" }
Success "Ontologie und Guidelines sind vorhanden."

Write-Step "4/7 .env konfigurieren"
Ensure-EnvValue 'MONGO_DB' 'UserData' 'MongoDB-Datenbankname'
$mongoUri = Env-Get 'MONGO_URI'
if (Test-TemplateValue $mongoUri) {
    $mongoUri = Ask-Secret "MONGO_URI (bei Bedarf bei den Admins erfragen)"
    if ([string]::IsNullOrWhiteSpace($mongoUri)) { Fail "MONGO_URI ist erforderlich." }
    Env-Set 'MONGO_URI' $mongoUri -Raw
} else {
    Success ".env: MONGO_URI ist gesetzt."
}
Ensure-EnvValue 'RG_RAW_COLLECTION' 'RG_raw' 'Raw-Collection'
Ensure-EnvValue 'ANNOTATION_COLLECTION' 'annotations_test' 'Annotation-Test-Collection'
Ensure-EnvValue 'ONTOLOGIES_COLLECTION' 'ontologies_test' 'Ontology-Test-Collection'
Ensure-EnvPath 'LOCAL_ONTOLOGY_PATH' (Join-Path $OntologyDir 'reasoned.ttl') 'Pfad zu reasoned.ttl'
Ensure-EnvPath 'LOCAL_ANNOTATION_GUIDELINES_PATH' $guidelines 'Pfad zu rg_annotation_guidelines.md'
Ensure-EnvValue 'LOCAL_ONTOLOGY_VERSION' '2.0' 'Lokale Ontologie-Version'

$faissDirectory = Join-Path $ProjectDir 'external_data/paraphrase-multilingual-mpnet_resolved'
if (-not (Test-Path -LiteralPath $faissDirectory)) {
    New-Item -ItemType Directory -Path $faissDirectory -Force | Out-Null
}
$faissDefault = Join-Path $faissDirectory 'paraphrase-multilingual-mpnet_resolved'
Ensure-DeferredFilePath 'FAISS_INDEX_PATH' $faissDefault 'Zielpfad der Save-Vector-/FAISS-Datei'
Ensure-EnvPath 'RAGATHA_D_STORAGE' (Join-Path $ProjectDir 'data/ragatha') 'Pfad zu RAGATHA_D_STORAGE'
Ensure-EnvPath 'OPA_RAG_ONTO_STORAGE' (Join-Path $ProjectDir 'data/opa') 'Pfad zu OPA_RAG_ONTO_STORAGE'

foreach ($key in @('GOOGLE_API_KEY', 'OPENAI_API_KEY')) {
    if (Test-TemplateValue (Env-Get $key)) {
        $answer = Ask-Secret "Optional: $key (leer lassen zum Ueberspringen)"
        if ($answer) { Env-Set $key $answer }
    }
}

if ($script:MissingAdminFiles.Count -gt 0) {
    Write-Step "Aktion erforderlich"
    Warn "Der lokale Start wird pausiert, bis die Vektordatei vorhanden ist."
    Info "Kontaktiere die Admins und fordere folgende Save-Vector-/FAISS-Datei an:"
    foreach ($missingFile in $script:MissingAdminFiles) { Write-Host "      $missingFile" -ForegroundColor White }
    Info "Lege die Datei exakt unter diesem Pfad ab und starte danach erneut: just run-local"
    exit 0
}

Write-Step "5/7 Abhaengigkeiten installieren"
if (-not (Test-Path -LiteralPath '.venv')) {
    Info "Erstelle lokale Python-Umgebung .venv."
    & python -m venv .venv
    if ($LASTEXITCODE -ne 0) { Fail "Die virtuelle Umgebung konnte nicht erstellt werden." }
}
$env:GIT_TERMINAL_PROMPT = '0'
$env:GIT_ASKPASS = 'true'
$env:SSH_ASKPASS = 'true'
$env:GIT_SSH_COMMAND = 'ssh -o BatchMode=yes'
& uv lock --python 3.12
if ($LASTEXITCODE -ne 0) { Fail "uv lock ist fehlgeschlagen." }
& uv sync --python 3.12 --dev
if ($LASTEXITCODE -ne 0) { Fail "uv sync ist fehlgeschlagen." }
Push-Location 'frontend'
try { & npm install } finally { Pop-Location }
if ($LASTEXITCODE -ne 0) { Fail "npm install ist fehlgeschlagen." }

Write-Step "6/7 Konfiguration pruefen"
$BackendPort = 8000
$FrontendPort = if ($env:PORT) { $env:PORT } else { '3000' }
& uv run --python 3.12 python -c "import socket,sys; s=socket.socket(socket.AF_INET, socket.SOCK_STREAM); rc=s.connect_ex(('127.0.0.1', 8000)); s.close(); sys.exit(0 if rc == 0 else 1)"
if ($LASTEXITCODE -eq 0) { Fail "Backend-Port $BackendPort ist bereits belegt. Stoppe den alten Prozess und starte erneut." }
& uv run --python 3.12 python -c "from dotenv import load_dotenv; load_dotenv('.env'); from src.datamodel_workflow import github_io; print(github_io._get_github_tags('Ontology-Development')); print(len(github_io.get_processed_ontology_content('2.0')))"
if ($LASTEXITCODE -ne 0) { Fail "Der lokale Ontologie-Override konnte nicht geladen werden." }

Write-Step "7/7 Anwendung starten"
Success "Backend API: http://localhost:$BackendPort"
Success "Frontend UI: http://localhost:$FrontendPort"
Info "Mit Ctrl+C werden beide Server beendet. OPEN_BROWSER=0 deaktiviert das automatische Oeffnen."
$backend = Start-Process -FilePath 'uv' -ArgumentList @('run', '--python', '3.12', 'uvicorn', 'src.datamodel_workflow.app:app', '--host', '0.0.0.0', '--port', "$BackendPort", '--workers', '1') -PassThru -NoNewWindow
Start-Sleep -Seconds 2
if ($env:OPEN_BROWSER -ne '0') { Start-Process "http://localhost:$FrontendPort" }
try {
    Push-Location 'frontend'
    $env:BROWSER = 'none'
    $env:PORT = "$FrontendPort"
    & npm run start
} finally {
    Pop-Location
    if ($backend -and -not $backend.HasExited) { Stop-Process -Id $backend.Id -Force }
}
