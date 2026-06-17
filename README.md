# Datamodel Workflow

Datamodel Workflow is a web app for historical regests: annotate entities (NER), generate/review ontology snippets (explanation, TBox, ABox), and export curated results. The frontend provides the reviewer workflow UI, while the FastAPI backend runs generation, acceptance, batch orchestration, and streaming workflow events. MongoDB stores users, regests, annotations, ontologies, progress, and event outbox data.

## What This Repository Contains
- A React + TypeScript frontend (`frontend/`) for reviewer workflows.
- A FastAPI backend (`src/datamodel_workflow/`) with domain routes (`ner`, `ontology`, `e2e`, `regests`, `events`).
- Process-isolated background execution for long-running generation.
- Shared EN/DE localization (frontend locale files are also used by backend i18n).
- Centralized theme system (light, dark, retro, neon) and reusable UI primitives.

<br>

## Quick Start (Contributor Path)

### Prerequisites
- Python `>=3.12`
- `uv`
- Node.js `>=20` + `npm`
- MongoDB
- `just` (recommended)

<br>

### 1) Prepare environment
- Create/update `.env` in repo root.
- Keep local defaults safe for dev:
  - `SEND_EMAILS=false`
  - `COOKIE_SECURE=false`
  - `FRONTEND_ORIGIN=http://localhost:3000`
  - `ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1`
- Choose one Haiu storage root. The packaged default is
  `~/.local/share/haiu/default`; create it before runtime:

```bash
mkdir -p ~/.local/share/haiu/default
```

- If this deployment uses another absolute path, create that directory and set
  `HAIU_STORAGE` in `.env` to the same path.
- Configure Haiu-specific provider/model/RAG settings:

```bash
haiu config edit
```

Datamodel Workflow owns application bootstrapping. Haiu owns Haiu-specific
model, provider, RAG, LightRAG, and storage-local settings in the configured
Haiu storage root's `.env.local`. `haiu config edit` creates that file if it
is missing. `haiu config setup` is an optional
convenience that can create/check the root and write `.env.local`; runtime
bootstrap expects the selected root to already exist.

<br>

### 2) Install dependencies
```bash
python -m venv .venv
source .venv/bin/activate
```

And install the necessary dependencies:
```bash
uv sync --all-extras
cd frontend
npm i
```

Or with just, this runs `uv sync --python 3.12 --all-extras --all-groups`:
```bash
just sync   
```

> [!NOTE]
> `just sync` is currently equivalent to `pip install -e . --group dev`:
> 
> **`--all-groups`** Installs all `[dependency-groups]`, currently includes only `dev` tools group, hence is equivalent to `--group dev`.
> 
> **`--all-extras`** Installs all `[project.optional-dependencies]`, currently unused but would include any optional dependency extras defined there, installable via `pip install -e .[<group>]`.

If GitHub-hosted dependencies fail to resolve because `gh` is not authenticated,
install the GitHub CLI and log in:

```bash
sudo apt install gh
gh auth login
```

<br>

### 3) Setup `haiu`

Use a single Haiu storage root for the project's RAG database. The default
root is `~/.local/share/haiu/default`:

```bash
mkdir -p ~/.local/share/haiu/default
```

For a server path such as `/srv/haiu_storage`, create the directory and set
`HAIU_STORAGE` in `.env`:

```bash
mkdir -p /srv/haiu_storage
HAIU_STORAGE=/srv/haiu_storage
```

Optionally run the setup wizard to create/check the same root and initialize
its storage-local `.env.local`:

```bash
haiu config setup --yes --storage-root "${HAIU_STORAGE:-$HOME/.local/share/haiu/default}"
```

> [!NOTE]
> Datamodel Workflow expects a single Haiu storage root. Set `HAIU_STORAGE`
> only when the deployment should use a path other than Haiu's packaged
> `~/.local/share/haiu/default`.

Enter config interface and set `HAIU_OPENAI_API_KEY` and `HAIU_OPENAI_BASE_URL`:

```bash
haiu config edit
```

> [!TIP]
> Edit further settings if needed.
> This edits `<path/to/storage>/.env.local`, creating the file if it is
> missing. That overrides haiu's defaults, but not user exported env vars or
> the repo's main `.env`.

> [!WARNING]
> Please do not place `HAIU_OPENAI_API_KEY` into the main repo .env to avoid leakage.

<br>

### 4) Populate `.env` file
Create `.env` in the repo root by copying `.env.example`:
  ```bash
  cp .env.example .env
  ```
Open `.env` and fill in the required secrets. At a minimum, you will need:
  - `MONGO_URI`: The connection string for your MongoDB instance.
  - `JWT_SECRET`: A long, random string for signing authentication tokens.
  - API keys for the services you intend to use (`GOOGLE_API_KEY`, `OPENAI_API_KEY`, etc.).
  - `FAISS_INDEX_PATH`: The path to the multilingual Vectorstore
  - `HAIU_STORAGE`: The absolute path to the Haiu storage root.

> [!TIP]
> Use `haiu config edit` to edit `<HAIU_STORAGE>/.env.local` for Haiu provider, model, RAG, and LightRAG settings.

<br>

### 5) Run app
```bash
python -m src.datamodel_workflow.app

# In another Terminal
cd frontend
npm run start

# Or with just
just run-project
```

### Local URLs
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`

### Most used `just` commands
```bash
just sync         # install/sync backend, frontend, extras, and default dev tools
just update       # upgrade backend/frontend dependencies
just test         # backend contract tests + targeted frontend tests
just build        # production frontend build
just run-backend  # only backend
just run-frontend # only frontend
just run          # update + test + build, then start backend and frontend
```

## Important Configuration Knobs (Source of Truth)

### Core runtime knobs
| Knob | Default | Effect | Owner file |
|---|---|---|---|
| `MONGO_DB` | `UserData` | Logical DB name | `src/datamodel_workflow/app.py` |
| `RG_RAW_COLLECTION` | `RG_raw` | Raw regest collection name | `src/datamodel_workflow/app.py` |
| `ANNOTATION_COLLECTION` | `annotations` | Annotation collection name | `src/datamodel_workflow/app.py` |
| `ONTOLOGIES_COLLECTION` | `ontologies` | Ontology collection name | `src/datamodel_workflow/app.py` |
| `ALLOWED_ORIGINS` | `*` | CORS origin allow-list | `src/datamodel_workflow/app.py` |
| `UVICORN_WORKERS` | `1` | API worker count | `src/datamodel_workflow/app.py` |
| `BACKGROUND_WORKER_PROCESSES` | adaptive (`2..8`) | Process pool for long jobs | `src/datamodel_workflow/background_workers.py` |
| `ONTOLOGY_WORKER_TIMEOUT_SECONDS` | `1200` | Ontology worker timeout | `src/datamodel_workflow/routes/ontology.py` |

### Auth + session knobs
| Knob | Default | Effect | Owner file |
|---|---|---|---|
| `JWT_SECRET` | `please-change-me` | JWT signing key | `src/datamodel_workflow/auth.py` |
| `ACCESS_TTL_SECONDS` | `900` | Access token TTL | `src/datamodel_workflow/auth.py` |
| `REFRESH_TTL_SECONDS` | `1209600` | Refresh token TTL | `src/datamodel_workflow/auth.py` |
| `COOKIE_DOMAIN` | `datamodel.hisqu.de` | Cookie domain | `src/datamodel_workflow/auth.py` |
| `COOKIE_SECURE` | `true` | Secure cookies on/off | `src/datamodel_workflow/auth.py` |
| `COOKIE_SAMESITE` | `lax` | SameSite policy | `src/datamodel_workflow/auth.py` |
| `FRONTEND_ORIGIN` | `http://localhost:3000` | URL used in auth flows/emails | `src/datamodel_workflow/auth.py` |

### Workflow + model knobs
| Knob | Default | Effect | Owner file |
|---|---|---|---|
| `DEFAULT_MODEL_NAME` | `gemini-2.5-pro` | Fallback model selection | `src/datamodel_workflow/settings.py` |
| `BATCH_WARNING_REGEST_THRESHOLD` | `15` | Batch warning threshold | `src/datamodel_workflow/settings.py` |
| `BATCH_ESTIMATED_MINUTES_PER_REGEST` | `5.0` | Batch runtime estimate | `src/datamodel_workflow/settings.py` |
| `WORKFLOW_PROGRESS_COLLECTION` | `workflow_progress` | Progress storage collection | `src/datamodel_workflow/progress_sessions.py` |
| `WORKFLOW_PROGRESS_TTL_SECONDS` | `21600` | Progress TTL | `src/datamodel_workflow/progress_sessions.py` |
| `WORKFLOW_EVENTS_COLLECTION` | `workflow_events` | SSE outbox collection | `src/datamodel_workflow/workflow_events.py` |
| `WORKFLOW_EVENTS_TTL_SECONDS` | `604800` | SSE outbox TTL | `src/datamodel_workflow/workflow_events.py` |

### Integration knobs
| Knob | Effect | Owner file |
|---|---|---|
| `GITHUB_TOKEN`, `GITHUB_CACHE_PATH` | Annotation guideline GitHub integration | `src/datamodel_workflow/github_io.py` |
| Provider API keys resolved by GTA (`OPENAI`/`GOOGLE`) | Model availability/catalog and generation backends | `src/datamodel_workflow/model_catalog.py` + GTA |
| Haiu storage and RAG settings | Use one existing Haiu storage root; optionally run `haiu config setup`, then edit Haiu settings with `haiu config edit` | Haiu storage `.env.local` |

## Core Systems (How They Work)

### 1) Data access and data management

**Frontend data access path**
- `frontend/src/config/api.ts`: resolves base URL (`localhost` -> `http://localhost:8000`, otherwise relative path).
- `frontend/src/api/client.ts`: `createApiClient(fetchJSON)` builds typed `get/post` helpers used by components/hooks.
- `frontend/src/App.tsx` + `frontend/src/components/Drawer.tsx` orchestrate list/detail fetching and URL-backed selection state.

**Backend data access path**
- Domain routes live in `src/datamodel_workflow/routes/*` and are wired in `src/datamodel_workflow/app.py`.
- Mongo access uses `MongoDBAPI`:
  - domain helpers (`RG_raw`, `annotated`, `ontologies`) in route modules,
  - low-level collection access via `MongoDBAPI.database_connector.get_collection(...)` for pipelines/custom queries.
- Cross-worker state:
  - progress: `src/datamodel_workflow/progress_sessions.py`
  - SSE outbox/replay/ack: `src/datamodel_workflow/workflow_events.py`

**Where to change what**
- New read/export/filter behavior for regests: `src/datamodel_workflow/routes/regests.py`
- NER persistence/acceptance behavior: `src/datamodel_workflow/routes/ner.py`
- Ontology persistence/acceptance behavior: `src/datamodel_workflow/routes/ontology.py`
- Batch E2E orchestration behavior: `src/datamodel_workflow/routes/e2e.py`

### 2) Theme system (switch, configure, add your own)

**Current theme source of truth**
- Theme list + default: `frontend/src/theme/themeTypes.ts`
- Runtime theme state (`localStorage` + `data-theme` on document root): `frontend/src/theme/ThemeContext.tsx`
- Theme import hub: `frontend/src/theme/theme.css`
- Theme variants: `frontend/src/theme/themes/light.css`, `dark.css`, `retro.css`, `neon.css`
- Shared non-theme-specific styling modules: `frontend/src/theme/base/*`

**How to add a new theme**
1. Add `<name>.css` in `frontend/src/theme/themes/`.
2. Import it in `frontend/src/theme/theme.css`.
3. Register it in `APP_THEMES` in `frontend/src/theme/themeTypes.ts`.
4. Ensure theme selector UI and labels are available (theme control component + locale labels).

### 3) Language system (frontend + backend single source of truth)

**Single source of truth for keys**
- `frontend/src/i18n/locales/en/common.json`
- `frontend/src/i18n/locales/de/common.json`

**Frontend usage**
- i18n initialization: `frontend/src/i18n/index.ts`
- UI reads keys via `react-i18next` (`t("...")`) from `common.json`.

**Backend usage**
- `src/datamodel_workflow/i18n.py` reads the same frontend locale JSON files.
- Backend routes/auth use `tr(...)` / `t(...)` so backend messages resolve from the same key set.
- `frontend/src/i18n/backendMessages.ts` maps specific backend free-text batch messages to stable i18n keys when needed.

## Project Map (Where to Start Contributing)

### Backend map
- App wiring + startup: `src/datamodel_workflow/app.py`
- Auth routes/logic: `src/datamodel_workflow/auth.py`
- NER domain: `src/datamodel_workflow/routes/ner.py`
- Ontology domain: `src/datamodel_workflow/routes/ontology.py`
- Batch E2E domain: `src/datamodel_workflow/routes/e2e.py`
- Regest list/get/export endpoints: `src/datamodel_workflow/routes/regests.py`
- Workflow event stream + ACK: `src/datamodel_workflow/routes/events.py`
- Shared API models/contracts: `src/datamodel_workflow/api_models.py`, `ontology_contracts.py`
- Progress/event persistence: `src/datamodel_workflow/progress_sessions.py`, `workflow_events.py`
- Upstream compatibility shims: `src/datamodel_workflow/upstream_compat.py`, `thread_logging_resilience.py`, `generation_retry.py`

### Frontend map
- Routing and URL-driven app state: `frontend/src/App.tsx`
- Main workspace shell: `frontend/src/components/Drawer.tsx`, `MainContent.tsx`
- NER UI flow: `frontend/src/components/AnnotationField.tsx`, `NerDialog.tsx`, `AnnotationReviewDialog.tsx`
- Ontology UI flow: `frontend/src/components/OntologyField.tsx`, `OntologyGenerationDialog.tsx`, `OntologyReviewDialog.tsx`
- Batch + export UI: `frontend/src/components/BatchE2EDialog.tsx`, `RegestExportDialog.tsx`
- API adapter layer: `frontend/src/config/api.ts`, `frontend/src/api/client.ts`
- Shared hooks: `frontend/src/hooks/*`
- Reusable UI primitives: `frontend/src/components/ui/*`

### Frontend docs quick links
- Component usage overview (feature-grouped): `frontend/docs/frontend-component-guide.md`
- UI primitive catalog (atomic building blocks): `frontend/docs/ui-primitives.md`
- Refactor/code-review checks: `frontend/docs/refactor-review-checklist.md`

### Language and theming map
- Locale files: `frontend/src/i18n/locales/en/common.json`, `frontend/src/i18n/locales/de/common.json`
- Backend i18n bridge: `src/datamodel_workflow/i18n.py`
- Theme state: `frontend/src/theme/ThemeContext.tsx`
- Base semantic theme layer: `frontend/src/theme/theme.css`
- Theme variants: `frontend/src/theme/themes/light.css`, `dark.css`, `retro.css`, `neon.css`
- Shared theme modules: `frontend/src/theme/base/*`

## Server Setup and Maintenance

### Standard update flow
```bash
git fetch origin
git checkout dev
git pull --ff-only origin dev
docker compose up -d --build
```

### Long-running generation requirements
- Prefer backend worker count `>=2` in production.
- Set reverse-proxy `read/send` timeouts to at least `900s`.
- Disable proxy buffering for `/api/workflow/events/stream`.

### Full maintenance cookbook
- See `SERVER_MAINTAINANCE.md` for restart/log/cleanup/deep-rebuild command sets.

## Dependencies and Upstream Work
- Backend dependency state: `pyproject.toml`, `uv.lock`
- Frontend dependency state: `frontend/package.json`, `frontend/package-lock.json`
- Upgrade all local deps:
```bash
just update
```
- Upstream workaround tracking/removal checklist:
  - `UPSTREAM_ISSUES.md`

## Tech Stack
- Frontend: React 19, TypeScript, CRA (`react-scripts`)
- Styling: Tailwind utilities + centralized theme CSS
- Backend: FastAPI, Pydantic, Uvicorn, asyncio/process workers
- Storage: MongoDB
- Auth/security: JWT + refresh rotation + Argon2
- Integrations: HisQu VCS dependencies (`NER`, `OPA`, `GTA`, `Ontology-Development`, `MongoDBAPI`)
