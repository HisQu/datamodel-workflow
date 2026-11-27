# Datamodel Workflow

Datamodel Workflow is a web app for historical regests: annotate entities (NER), generate/review ontology snippets (explanation, TBox, ABox), and export curated results. The frontend provides the reviewer workflow UI, while the FastAPI backend runs generation, acceptance, batch orchestration, and streaming workflow events. MongoDB stores users, regests, annotations, ontologies, progress, and event outbox data.

## What This Repository Contains
- A React + TypeScript frontend (`frontend/`) for reviewer workflows.
- A FastAPI backend (`src/datamodel_workflow/`) with domain routes (`ner`, `ontology`, `e2e`, `regests`, `events`).
- Process-isolated background execution for long-running generation.
- Shared EN/DE localization (frontend locale files are also used by backend i18n).
- Centralized theme system (light, dark, retro, neon) and reusable UI primitives.

## Architecture Notes

Detailed developer notes for architecture decisions and workflow-specific
behavior live in `docs/`. Start with:

- `docs/ontology_merging.md` for the generated ontology merge-review flow.
- `docs/branch_versioning.md` for ontology branch, MongoDB collection, GitHub
  branch, and version-tag behavior.

## Quick Start (Contributor Path)

### Prerequisites
- Python `>=3.12`
- `uv`
- Node.js `>=20` + `npm`
- MongoDB
- `just` (recommended)

### 1) Prepare environment
Create a virtual environment:
```bash
python -m venv .venv
source .venv/bin/activate
```

And install the necessary dependencies:
```bash
uv sync
cd frontend
npm i

# Or with just
just sync
```


### 2) Populate local environment files
All private configuration lives in one Git-ignored file: `.env` in the repo
root. Create it by copying `.env.example`:
  ```bash
  cp .env.example .env
  ```
Open `.env` and fill in the required private values. At a minimum, you will need:
  - `MONGO_URI`: The connection string for your running MongoDB (hosted server
    or localhost). The app does not ship its own MongoDB; both start modes below
    connect to this database.
  - `JWT_SECRET`: A long, random string for signing authentication tokens.
  - GitHub App credentials for ontology repo access and DMW issue creation:
    `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, and either
    `GITHUB_APP_PRIVATE_KEY` or `GITHUB_APP_PRIVATE_KEY_PATH`.
  - `FAISS_INDEX_PATH`: Path to the local FAISS index used by OPA/NER few-shot example retrieval.

Optional: server-wide provider keys (`OPENAI_API_KEY`, `GOOGLE_API_KEY`,
`KISSKI_API_KEY`, `HAIU_OPENAI_API_KEY`), see below.

The backend and DMW CLI load only `.env`. `OPA_RAG_ONTO_STORAGE` and
`RAGATHA_D_STORAGE` are legacy path knobs and are not needed for the current
haiu-managed OPA RAG workflow. `FAISS_INDEX_PATH` is separate and still used
by OPA and NER example retrieval.

### Provider API keys: user-owned keys and `.env` fallback
Model calls (OpenAI, Google, KISSKI) need a provider API key. There are two
sources, checked in this order for every request:

1. **User-owned key (BYOK)**: each user can enter their own key under
   *Profile -> API keys*. It is validated against the provider, encrypted by
   HashiCorp Vault (Transit engine) and only the ciphertext is stored in
   MongoDB. This requires the Vault service, i.e. `just run-project`.
2. **Server-wide fallback**: `OPENAI_API_KEY`, `GOOGLE_API_KEY`,
   `KISSKI_API_KEY` in `.env`. If a user has not stored an own key for a
   provider (or Vault is not available), the backend uses this fallback. Leave
   them empty if every user should bring their own key.

Why the extra pieces? Vault keeps the encryption key outside the application
and MongoDB, so a leaked database dump does not expose user keys. `.secrets/`
holds the local Vault token, TLS certificates and unseal key (Git-ignored,
created automatically by `just run-project`). Details, security model and
operations: [docs/user-owned-api-keys.md](docs/user-owned-api-keys.md).

### 3) Run app
Two start modes, both using the MongoDB from `MONGO_URI`:

```bash
# Local development (no Docker): Python backend + React dev server
just run-dev

# Full stack in Docker: backend, frontend and Vault for user-owned keys
just run-project
```

`just run-dev` is the lightweight option for development and testing (e.g. on
a laptop): no Docker, no Vault. Provider keys come from the `.env` fallback;
storing user-owned keys in the profile is not available in this mode. Logs are
written to `backend_dev_8000.*.log` and `frontend_dev_3000.*.log`. Without
`just`:
```bash
python -m src.datamodel_workflow.app

# In another Terminal
cd frontend
npm run start
```

`just run-project` builds and starts the Docker containers and sets up Vault
on first run. Inside the backend container `localhost` is the container
itself: for a MongoDB on the same machine use
`MONGO_URI=mongodb://host.docker.internal:27017/...` (MongoDB must listen on
an interface reachable from Docker).

### Local URLs
- `just run-dev`: frontend `http://localhost:3000`, backend `http://localhost:8000`
- `just run-project`: frontend `http://localhost:3002` (opens automatically), backend `http://localhost:8000`

### Most used `just` commands
```bash
just sync            # install/sync backend + frontend dependencies
just update          # upgrade backend/frontend dependencies
just test            # backend contract tests + targeted frontend tests
just build           # production frontend build
just run-dev         # local development: backend + frontend, no Docker
just run-project     # Docker stack: frontend, backend and Vault (user-owned keys)
just run-backend     # only backend (no Docker)
just run-frontend    # only frontend dev server
just project-status  # status of the Docker stack
just project-logs    # follow the Docker stack logs
```

## Important Configuration Knobs (Source of Truth)

### Core runtime knobs
| Knob | Default | Effect | Owner file |
|---|---|---|---|
| `MONGO_DB` | `UserData` | Logical DB name | `src/datamodel_workflow/app.py` |
| `RG_RAW_COLLECTION` | `RG_raw` | Raw regest collection name | `src/datamodel_workflow/app.py` |
| `ANNOTATION_COLLECTION` | `annotations` | Annotation collection name | `src/datamodel_workflow/app.py` |
| `ONTOLOGIES_COLLECTION` | `ontologies` | Ontology collection name | `src/datamodel_workflow/app.py` |
| `ALLOWED_ORIGINS` | local ports `3000`/`3002` | CORS origin allow-list | `src/datamodel_workflow/app.py` |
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
| `FRONTEND_ORIGIN` | `http://localhost:3000` (Docker: `3002`) | URL used in auth flows/emails | `src/datamodel_workflow/auth.py` |

### Workflow + model knobs
| Knob | Default | Effect | Owner file |
|---|---|---|---|
| `DEFAULT_MODEL_NAME` | `gpt-oss-120b` | Generic fallback model selection | `src/datamodel_workflow/settings.py` |
| `DEFAULT_ANNOTATION_MODEL_NAME` | `gpt-oss-120b` | Default NER/annotation model selection | `src/datamodel_workflow/settings.py` |
| `DEFAULT_ONTOLOGY_MODEL_NAME` | `gpt-oss-120b` | Default ontology generation model selection | `src/datamodel_workflow/settings.py` |
| `BATCH_WARNING_REGEST_THRESHOLD` | `15` | Batch warning threshold | `src/datamodel_workflow/settings.py` |
| `BATCH_ESTIMATED_MINUTES_PER_REGEST` | `5.0` | Batch runtime estimate | `src/datamodel_workflow/settings.py` |
| `WORKFLOW_PROGRESS_COLLECTION` | `workflow_progress` | Progress storage collection | `src/datamodel_workflow/progress_sessions.py` |
| `WORKFLOW_PROGRESS_TTL_SECONDS` | `21600` | Progress TTL | `src/datamodel_workflow/progress_sessions.py` |
| `WORKFLOW_EVENTS_COLLECTION` | `workflow_events` | SSE outbox collection | `src/datamodel_workflow/workflow_events.py` |
| `WORKFLOW_EVENTS_TTL_SECONDS` | `604800` | SSE outbox TTL | `src/datamodel_workflow/workflow_events.py` |

### Integration knobs
| Knob | Effect | Owner file |
|---|---|---|
| `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, `GITHUB_APP_PRIVATE_KEY`, `GITHUB_APP_PRIVATE_KEY_PATH`, `GITHUB_CACHE_PATH` | GitHub App integration for ontology reads/writes and tags | `src/datamodel_workflow/github_io.py` |
| `GITHUB_ISSUE_REPO_OWNER`, `GITHUB_ISSUE_REPO_NAME` | Target repo for profile issue reports | `src/datamodel_workflow/routes/issues.py` |
| Provider API keys resolved by GTA (`OPENAI`/`GOOGLE`/`KISSKI`) | Server-wide fallback when a user has no own key | `src/datamodel_workflow/model_catalog.py` + GTA |
| `VAULT_ADDR`, `VAULT_TOKEN_FILE`, `VAULT_CACERT`, `VAULT_TRANSIT_KEY` | Vault Transit for user-owned API keys (set by `docker-compose.byok.yml`) | `src/datamodel_workflow/user_secrets.py` |
| `HAIU_STORAGE` | Optional root directory for haiu-managed RAG workdirs and caches | haiu + `opa.rag.runtime` |

### OPA/haiu RAG storage

DMW no longer points OPA at a manually managed ontology vectorstore path. Instead:

1. DMW sends a branch/version `ontology_ref`.
2. OPA derives a branch/ref-specific workdir base like `DMW/ontologies/<repo>/<ref>`.
3. OPA passes that workdir base into haiu.
4. haiu owns the final workspace layout, embedding-model suffix, manifests, and embedding cache.

Deprecated local path variables that should not be used for the current flow:

- `OPA_RAG_ONTO_STORAGE`
- `RAGATHA_D_STORAGE`

`FAISS_INDEX_PATH` is not part of OPA/haiu ontology RAG storage. It points OPA and NER generation at the local FAISS index used for few-shot example retrieval through the Embedding module.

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
