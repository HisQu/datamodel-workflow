# Datamodel Workflow

Datamodel Workflow develops and reviews a datamodel alongside source material, with RG as its first corpus. The React workspace uses the FastAPI backend for source revisions, research threads, configurable generation and checked review. Individual and cohort runs use the durable thread worker; see the [binding contracts](docs/Contracts.md) and [current implementation and limits](docs/Status.md).

## What This Repository Contains
- A React + TypeScript frontend (`frontend/`) for reviewer workflows.
- A FastAPI backend (`src/datamodel_workflow/`) with corpus, thread, validation and publication contracts.
- Durable queued execution for generation and reviewable drafts.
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

If `uv sync` cannot authenticate while fetching a private GitHub dependency,
install [GitHub CLI](https://github.com/cli/cli#installation) for your operating
system, then run these commands in PowerShell or your usual terminal:

```text
gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git --hostname github.com
```

Sign in with an account that has access to the required HisQu repositories, then
retry `uv sync` from the repository root. `gh auth setup-git` configures Git to
use your GitHub CLI login for HTTPS access. This fixes dependency installation;
the application's GitHub App settings are configured separately in step 2.


### 2) Populate local environment files
Environment configuration is split into two layers:

- `env.shared`: committed, non-secret defaults shared by the team.
- `.env`: ignored, private local overrides and secrets.

Create `.env` in the repo root by copying `.env.example`:
  ```bash
  cp .env.example .env
  ```
Open `.env` and fill in the required private values. At a minimum, you will need:
  - `MONGO_URI`: The connection string for your MongoDB instance.
  - `JWT_SECRET`: A long, random string for signing authentication tokens.
  - GitHub App credentials for ontology repo access and DMW issue creation:
    `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, and either
    `GITHUB_APP_PRIVATE_KEY` or `GITHUB_APP_PRIVATE_KEY_PATH`.
  - Provider credentials for the connection mode you configure. Personal API keys are stored through the app's connection flow; do not put them in request JSON or chat.

The local backend loads `env.shared` first and `.env` second, so private
`.env` values override shared defaults. The HTTP CLI does not load either
file: it uses `DMW_PASSWORD` or `DATAMODEL_PASSWORD` from its process environment,
or prompts for a password, then uses the authenticated server API. Provider
connections are selected and checked by that server.


### 3) Run app
```bash
python -m datamodel_workflow.app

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
just sync         # install/sync backend + frontend dependencies
just update       # upgrade backend/frontend dependencies
just test         # backend contract tests + targeted frontend tests
just build        # production frontend build
just run-backend  # only backend
just run-frontend # only frontend
just run          # update + test + build, then start backend and frontend
```

### Authenticated CLI

The authenticated CLI follows the same [backend contracts](docs/Contracts.md)
for source-linked threads, frozen recipe preview/run and cohorts. It uses an
owned provider connection and the same review-needed outcomes as the app.
Keep credentials out of request JSON and chat; `dmw` prompts for a password
or reads it from the process environment.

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

### Integration knobs
| Knob | Effect | Owner file |
|---|---|---|
| `GITHUB_APP_ID`, `GITHUB_APP_INSTALLATION_ID`, `GITHUB_APP_PRIVATE_KEY`, `GITHUB_APP_PRIVATE_KEY_PATH`, `GITHUB_CACHE_PATH` | GitHub App integration for ontology reads/writes and tags | `src/datamodel_workflow/github_io.py` |
| `GITHUB_ISSUE_REPO_OWNER`, `GITHUB_ISSUE_REPO_NAME` | Target repo for profile issue reports | `src/datamodel_workflow/routes/issues.py` |
| Provider API keys resolved by GTA (`OPENAI`/`GOOGLE`) | Model availability/catalog and generation backends | `src/datamodel_workflow/model_catalog.py` + GTA |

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
- Cross-worker state: durable thread status and replayable events in `src/datamodel_workflow/routes/threads.py`.

**Where to change what**
- New read/export/filter behavior for regests: `src/datamodel_workflow/routes/regests.py`
- Thread drafts and accepted results: `src/datamodel_workflow/threads/`, `src/datamodel_workflow/threads/acceptance/`
- Historical annotation review/copy: `src/datamodel_workflow/routes/ner.py`
- Historical ontology review/edit/merge: `src/datamodel_workflow/routes/ontology.py`
- Individual and cohort runs: `src/datamodel_workflow/routes/threads.py`, `src/datamodel_workflow/threads/batches.py`, `src/datamodel_workflow/routes/thread_batches.py`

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

## Project Map (Where to Start Contributing)

### Backend map
- App wiring + startup: `src/datamodel_workflow/app.py`
- Auth routes/logic: `src/datamodel_workflow/auth.py`
- Thread generation, review and acceptance: `src/datamodel_workflow/threads/`, `src/datamodel_workflow/generation/`
- Historical annotation review/copy: `src/datamodel_workflow/routes/ner.py`
- Historical ontology review/edit/merge: `src/datamodel_workflow/routes/ontology.py`
- Durable cohorts: `src/datamodel_workflow/threads/batches.py`, `src/datamodel_workflow/routes/thread_batches.py`
- Regest list/get/export endpoints: `src/datamodel_workflow/routes/regests.py`
- Durable thread status and replayable events: `src/datamodel_workflow/routes/threads.py`
- Configured pipeline and review contracts: `src/datamodel_workflow/generation/pipelines.py`, `src/datamodel_workflow/threads/models.py`

### Frontend map
- Routing and URL-driven app state: `frontend/src/App.tsx`
- Main workspace shell: `frontend/src/components/Drawer.tsx`, `MainContent.tsx`
- Annotation UI flow: `frontend/src/components/ner/AnnotationField.tsx`, `frontend/src/components/threads/ThreadComposer.tsx`, `frontend/src/components/ner/AnnotationReviewDialog.tsx`
- Ontology UI flow: `frontend/src/components/ontology/OntologyField.tsx`, `frontend/src/components/threads/ThreadComposer.tsx`, `frontend/src/components/ontology/OntologyReviewDialog.tsx`
- Annotation batch + export UI: `frontend/src/components/threads/ThreadBatchPanel.tsx`, `RegestExportDialog.tsx`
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
- Backend: FastAPI, Pydantic, Uvicorn, durable thread worker
- Storage: MongoDB
- Auth/security: JWT + refresh rotation + Argon2
- Integrations: GTA, Ontology-Development, MongoDBAPI and the configured corpus providers
