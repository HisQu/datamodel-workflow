# Regest Management System (Web Interface)

This project provides a web interface for managing historical regests (charter abstracts) and their associated metadata. It enables viewing, filtering, and editing of regests, annotations, ontology changes, competency questions, and SPO triples through a browser-accessible interface. The system includes user authentication and version management for annotation guidelines through GitHub integration.

**Note:** This is the development version of the system. The production version is available at [datamodel.hisqu.de](https://datamodel.hisqu.de)

## Project Structure
```plaintext
datamodel-workflow/
|-- README.md
|-- SERVER_MAINTAINANCE.md
|-- pyproject.toml
|-- insert_dummy_data.py
|-- .env
|-- src/
|   `-- datamodel_workflow/
|       |-- __init__.py
|       |-- app.py
|       |-- auth.py
|       |-- api_models.py
|       |-- annotation_entities.py
|       |-- github_io.py
|       |-- ontology_contracts.py
|       |-- ontology_helpers.py
|       |-- e2e_batch_runner.py
|       |-- progress_sessions.py
|       |-- workflow_events.py
|       |-- routes/
|       |   |-- __init__.py
|       |   |-- events.py
|       |   |-- e2e.py
|       |   |-- ner.py
|       |   `-- ontology.py
|       `-- curls.txt
|-- scripts/
|   |-- run_e2e_batch.py
|   |-- run_e2e_sample_with_annotations.sh
|   |-- run_e2e_sample_without_annotations.sh
|   `-- testdata/
|       |-- e2e_ids_sample.txt
|       |-- e2e_ids_no_annotations_sample.txt
|       `-- e2e_user_input.txt
`-- frontend/
    |-- package.json
    |-- package-lock.json
    |-- tsconfig.json
    |-- tailwind.config.js
    |-- public/
    |   |-- index.html
    |   |-- manifest.json
    |   `-- favicon.ico
    `-- src/
        |-- App.tsx
        |-- App.css
        |-- index.tsx
        |-- index.css
        |-- auth/
        |   |-- AuthContext.tsx
        |   |-- ForgotPassword.tsx
        |   |-- ResetPassword.tsx
        |   `-- Verify.tsx
        |-- components/
        |   |-- AnnotationReviewDialog.tsx
        |   |-- NerDialog.tsx
        |   |-- OntologyGenerationDialog.tsx
        |   |-- OntologyReviewDialog.tsx
        |   `-- ...
        |-- types/
        |   |-- ontologyContracts.ts
        |   |-- regestTypes.ts
        |   `-- workflowTypes.ts
        `-- utils/
            |-- apiError.ts
            |-- progressPolling.ts
            |-- workflowEvents.ts
            |-- versionSort.ts
            `-- versionUtils.tsx
```

## Core Functionality

* **Web Interface:** Browser-based interface for data management with secure user authentication.
* **User Management:** Complete authentication system with email verification, password reset, and JWT-based sessions.
* **View Operations:** Browse and filter regests by type (raw, annotated, ontology) with pagination support.
* **Random Regest Selection:** Drawer button for deterministic random regest selection via backend endpoint.
* **Annotation Management:** View and edit entity annotations with version tracking.
* **Ontology Integration:** Manage ontological modeling with TBox/ABox definitions, review/accept/reject flow, and version control.
* **Ontology Context Modes:** Supports `rag` and `full_ontology` generation context with model-aware token budget estimates.
* **Strict-Term Toggle:** Optional "existing terms only" signal (`use_only_existing_ontology_terms`) passed to OPA for prompt behavior.
* **Annotation Inclusion Toggle:** Ontology generation supports `include_annotations` (default `true`) so runs can be performed with or without annotation context.
* **TBox Diff Review:** RDF-based TBox diff against processed ontology with class/property status highlighting.
* **Progress Sessions:** Durable MongoDB-backed progress state for long-running NER/Ontology runs across workers.
* **Workflow Event Stream:** Worker-safe SSE terminal events (`started` / `complete` / `error`) with replay + acknowledge support, used by frontend as primary completion signal (polling remains fallback).
* **Process-Isolated Background Jobs:** NER and ontology generation run in dedicated background worker processes, so long-running model calls do not block API request handling.
* **Backend-Only E2E Workflow:** Single endpoint chains NER generation/accept and ontology generation/accept without frontend state handling, with optional annotation-stage skipping.
* **Version Control:** Annotation guidelines are versioned through GitHub integration with automated release management.
* **Security:** Email verification, secure password handling with Argon2, CSRF protection, and refresh token rotation.

## Backend Architecture

The backend is split by concern:

* `app.py`: FastAPI app setup, middleware, auth router registration, shared runtime shims/retries, and top-level DB endpoints.
* `routes/ner.py`: NER generation/review/accept/reject endpoints.
* `routes/ontology.py`: Ontology generation/review/accept/reject, context capabilities, upload/publish, and TBox diff endpoints.
* `ontology_contracts.py`: Shared request/response contracts and payload normalization.
* `api_models.py`: Pydantic API request/response models.
* `ontology_helpers.py`: Context-mode policy, token estimation, ontology/TBox parsing, and diff helpers.
* `github_io.py`: GitHub repository IO helpers (tags, files, cache invalidation, uploads).
* `annotation_entities.py`: Annotation index normalization helpers (0-based/1-based conversion consistency).
* `progress_sessions.py`: Mongo-backed progress session lifecycle + TTL management.
* `workflow_events.py`: Mongo-backed outbox/replay/ack helpers for workflow completion events.
* `model_catalog.py`: GTA-backed model and capability catalog resolution used by backend and frontend model selection.
* `upstream_compat.py`: Centralized runtime resilience adapters for upstream OPA integration points.
* `runtime_bootstrap.py`: Startup safeguards for stdlib module loading and global log redaction.

## Data Format

The system manages regests with the following structure:

* `full_text`: (String) Complete original text of the regest.
* `header`: (Object) Contains the main section `text` (String) and:
  * `entities`: (List of Objects) Extracted entities with `{"type": "...", "value": "..."}`.
* `subentries`: (List of Objects) Subsections of the regest with:
  * `text`: (String) Text of the subentry.
  * `entities`: (List of Objects) Entities of the subentry with `{"type": "...", "value": "..."}`.
* `ontology`: (Object) Ontological modeling with the following fields:
  * `explanation`: (String) Description of the modeling process.
  * `tbox`: (String) TBox definition (classes, properties, hierarchies).
  * `abox`: (String) ABox instantiation (concrete individuals and relations).
* `competency_questions`: (List of Strings) Questions for evaluating the ontology based on the regest.
* `annotation_guideline_delta`: (Object) Documents changes to annotation guidelines:
  * `version`: (String) Version of the guideline.
  * `changes_summary`: (String) Summary of changes.

## Requirements

* Python 3.12+
* Docker (recommended for VM/deployment)
* Node.js (including npm) 20+ (tested with 23.11.0)
* MongoDB (for data storage)

## Setup

The frontend can be loaded independently, but it's recommended to start it together with the backend for database access. Two separate terminals should be opened. First, install the necessary dependencies:

1. **Clone repository:**
    ```bash
    git clone <repository_url>
    cd datamodel-workflow
    ```

2. **Create virtual environment (recommended):**
    ```bash
    python -m venv .venv
    # Windows:
    .venv\Scripts\activate
    # Linux/macOS:
    source .venv/bin/activate
    ```

3. **Install backend dependencies as editable install:**
    ```bash
    pip install -e .
    ```

4. **Install frontend dependencies:**
    ```bash
    cd frontend
    npm install
    ```

5. **Environment Variables (.env)**
   Create a file named .env in your project's root directory (next to README.md) and populate it with the following content:

   ```bash
   # GitHub Integration (for annotation guidelines)
   GITHUB_TOKEN=your_github_personal_access_token
   GITHUB_CACHE_PATH="/tmp/github_cache.sqlite"

   # Security Settings
   JWT_SECRET=your_very_strong_and_secret_jwt_key_here
   ACCESS_TTL_SECONDS=900
   REFRESH_TTL_SECONDS=1209600
   COOKIE_SAMESITE=lax

   # Email Configuration
   RESEND_API_KEY=your_resend_api_key
   MAIL_FROM="Your App <noreply@yourdomain.com>"

   # NER Settings
   OPENAI_API_KEY=your_openai_api_key
   ASSISTANT_ID=use_default
   GOOGLE_API_KEY=your_google_api_key
   FAISS_INDEX_PATH=path_to_your_vectorstore
   DEFAULT_MODEL_NAME=gemini-2.5-pro

   # Database Configuration
   MONGO_DB="UserData"
   RG_RAW_COLLECTION="RG_raw"
   ANNOTATION_COLLECTION="annotations"
   ONTOLOGIES_COLLECTION="ontologies"

   # Ontology Generation
   OPENAI_API_KEY_KISSKI=your_openai_kisski_key
   OPENAI_BASE_URL_KISSKI=your_base_kisski_url
   OPA_RAG_ONTO_STORAGE=path_to_your_ontologyfiles

   # Workflow Event Stream (SSE outbox)
   WORKFLOW_EVENTS_COLLECTION="workflow_events"
   WORKFLOW_EVENTS_TTL_SECONDS=604800
   BATCH_WARNING_REGEST_THRESHOLD=15
   BATCH_ESTIMATED_MINUTES_PER_REGEST=5

   # Development Settings
   FRONTEND_ORIGIN=http://localhost:3000
   COOKIE_DOMAIN=localhost
   COOKIE_SECURE=false
   ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1,http://localhost:5173
   SEND_EMAILS=false
   DANGEROUSLY_DISABLE_HOST_CHECK=true
   UVICORN_WORKERS=1
   BACKGROUND_WORKER_PROCESSES=4
   ONTOLOGY_WORKER_TIMEOUT_SECONDS=1200
   ```

   **Development Testing Hints:**
   - Set `SEND_EMAILS=false` to see verification/reset links in console output
   - Use test email addresses for development registration
   - MongoDB connection string format: `mongodb://localhost:27017` (for local development)

## Database Collections

This backend manages the following MongoDB collections:

- `users`: Stores user authentication data including username, email, hashed password (Argon2), email verification status, and timestamps.

- `refresh_tokens`: Manages JWT refresh tokens with automatic expiration, token rotation, and revocation chains for security.

- `verification_tokens`: Handles email verification tokens with 30-minute expiration.

- `password_reset_tokens`: Manages password reset tokens with 30-minute expiration.

- `RG_raw`: Contains raw Regest entries from the Repertorium Germanicum. Each entry includes `id`, `header`, and `subentries`.

- `annotations`: Stores annotated regests. Entries include `version`, `regest_id` (linking to `RG_raw`), `header_entities`, `subentry_entities`, link to `ontology` snippet, and `annotator_id` (linking to `users`).

- `ontologies`: Manages ontology snippets. Each entry contains `regest_id` (linking to `RG_raw`), `explanation`, `ABox`, `TBox`, `creator_id` (linking to `users`), and optional `version`.

- `workflow_progress`: Stores user-scoped background generation progress (NER + ontology) with TTL cleanup. This enables safe progress polling across multiple backend workers.

- `workflow_events`: Stores user-scoped workflow events used by SSE (`/api/workflow/events/stream`) with replay and acknowledge support. Events are short-lived via TTL.

## Starting the Application

Open two terminals, one for the backend and one for the frontend:

**1. Start Backend**
```bash
python -m src.datamodel_workflow.app
```
`UVICORN_WORKERS` controls API worker count for this command (default: `1`).
`BACKGROUND_WORKER_PROCESSES` controls process-isolated long-running job workers (default: adaptive 2..8).

For production, prefer running uvicorn directly with multiple workers:
```bash
uvicorn src.datamodel_workflow.app:app --host 0.0.0.0 --port 8000 --workers 2
```

**2. Start Frontend**
```bash
cd frontend
npm run start
```

The frontend is typically accessible at `http://localhost:3000`, the backend at `http://localhost:8000`.

### Local Workflow with `just` + `uv` (Windows / Git Bash)

If you have `just`, `uv`, Node.js and npm installed, you can use:

```bash
just sync
```

This creates `.venv` (if needed), installs backend deps via `uv`, and installs frontend npm deps.
The repository `justfile` is configured to run recipes with `sh -lc` (Git Bash).

Useful commands:

```bash
just update      # upgrade installed backend/frontend dependencies
just test        # backend + targeted frontend tests
just build       # production frontend build
just run         # full pipeline: sync + update + test + build, then starts backend + frontend
```

## API Highlights

Important endpoints added/used by current frontend flows:

* `GET /api/regest/random` and `GET /api/regests/random`
* `POST /api/ner/generate`, `GET /api/ner/progress/{session_id}`, `POST /api/ner/review`
* `POST /api/ontology/generate`, `GET /api/ontology/progress/{session_id}`, `POST /api/ontology/review`
* `GET /api/workflow/events/stream`, `POST /api/workflow/events/ack`
* `POST /api/workflow/e2e/run` (backend-only full pipeline orchestration)
* `GET /api/workflow/e2e/config` (batch warning/estimate defaults for frontend)
* `GET /api/ontology/context-mode-capabilities`
* `GET /api/models/catalog`
* `POST /api/ontology/tbox-diff`

### Process Actions (Drawer)

The drawer section **Prozessaktionen** provides two actions:

1. `Batch`
- Open `Prozessaktionen -> Batch`.
- Enter regest IDs line-by-line (`10300077`) or as ranges (`10300077-10300078`).
- Configure options (e.g. `include_annotations`, `full_ontology`, reuse/recreate existing data, parallel workers/start delay).
- Start the run. Backend endpoint: `POST /api/workflow/e2e/run`.

2. `Export`
- Open `Prozessaktionen -> Export`.
- Enter regest IDs line-by-line or as ranges.
- Click `Export starten`.
- Browser downloads one JSON file containing, per regest, merged DB data from `RG_raw`, `annotations`, and `ontologies` (without duplicate documents). Missing IDs are listed in the response.
- Backend endpoint: `POST /api/regests/export` (max `2000` IDs per request).

### Model Catalog Endpoint

* `GET /api/models/catalog?use_case=ontology|ner|general`
* Returns provider-resolved model entries with `context_window_tokens`, `max_output_tokens`, `supports_tools`, capability source, and availability hints.
* `default_model` is resolved server-side from `DEFAULT_MODEL_NAME` (fallback: `gemini-2.5-pro`).
* Frontend dialogs consume this endpoint for dynamic model selection.

### Annotation Toggle Behavior

* `include_annotations` controls whether ontology prompts include annotation sections.
* Default behavior: if omitted, `include_annotations=true`.
* When `include_annotations=true`, `annotation_version` is required for `/api/ontology/generate`.
* When `include_annotations=false`, ontology generation runs without annotation lookup/linking.
* The frontend exposes this as the **Include annotations** checkbox (default on).

### Batch E2E Runner Script

Use `scripts/run_e2e_batch.py` to process many regests from a file containing single IDs and ranges:

The script is a thin CLI wrapper; the reusable batch logic lives in
`src/datamodel_workflow/e2e_batch_runner.py`.

```text
10300567-10301843
10500837
10900001-10903924
```

Example:

```bash
python scripts/run_e2e_batch.py \
  --base-url http://localhost:8000 \
  --login your_user \
  --password your_password \
  --ids-file ids.txt \
  --output-file e2e_results.json \
  --workers 6 \
  --annotation-model gemini-2.5-pro \
  --annotation-guideline-version 1.5.8 \
  --ontology-version 1.5.8 \
  --ontology-context-version 1.5.8 \
  --ontology-model-name gemini-2.5-pro \
  --ontology-context-mode full_ontology \
  --ontology-user-input-file planner_prompt.md \
  --use-only-existing-ontology-terms \
  --include-annotations \
  --persist-debug-output
```

For ontology-only runs without annotation context:

```bash
python scripts/run_e2e_batch.py \
  --base-url http://localhost:8000 \
  --login your_user \
  --password your_password \
  --ids-file ids.txt \
  --output-file e2e_results_without_annotations.json \
  --ontology-version 1.5.8 \
  --ontology-context-version 1.5.8 \
  --ontology-model-name gemini-2.5-pro \
  --ontology-context-mode full_ontology \
  --ontology-user-input-file planner_prompt.md \
  --use-only-existing-ontology-terms \
  --no-include-annotations \
  --persist-debug-output
```

Convenience scripts and test data are included:

* `scripts/run_e2e_sample_with_annotations.sh`
* `scripts/run_e2e_sample_without_annotations.sh`
* `scripts/testdata/e2e_ids_sample.txt`
* `scripts/testdata/e2e_ids_no_annotations_sample.txt`
* `scripts/testdata/e2e_user_input.txt`

Batch output JSON contains per-regest request/response payloads and timing fields (`started_at`, `finished_at`, `duration_seconds`) to support reproducible run tracking.

### Long-running Generation in Production

- Set reverse-proxy timeout values (`read`/`send`) to at least `900s` (15 minutes) for `/api/*`.
- Keep at least `2` backend workers so progress polling stays responsive while long ontology runs are in flight.
- Progress sessions are persisted in MongoDB (`workflow_progress`), so polling remains consistent across workers.
- Frontend completion now prefers SSE (`/api/workflow/events/stream`) and falls back to progress polling if streaming is unavailable.
- Ensure reverse proxies do not buffer the SSE stream path.
- Optional tuning:
  - `WORKFLOW_PROGRESS_COLLECTION` (default: `workflow_progress`)
  - `WORKFLOW_PROGRESS_TTL_SECONDS` (default: `21600`, i.e. 6 hours)
  - `WORKFLOW_EVENTS_COLLECTION` (default: `workflow_events`)
  - `WORKFLOW_EVENTS_TTL_SECONDS` (default: `604800`, i.e. 7 days)
  - `ONTOLOGY_WORKER_TIMEOUT_SECONDS` (default: `1200`, i.e. 20 minutes)

## Using the Web Interface

1. **Authentication:** Register a new account or log in with existing credentials. Email verification is required for full access.
2. **Navigation Drawer:** Shows the list of available regests filtered by type (raw, annotated, ontology) with pagination support.
3. **Filtering:** Use the filter options to view regests by type and sort by different criteria (ID, creation date, version).
4. **Detail View:** Click on a regest ID to view detailed information including annotations, ontology data, and competency questions.
5. **Annotation Guidelines:** View and manage versioned annotation guidelines through the integrated GitHub interface.
6. **Version Management:** Create new versions of annotation guidelines with automated changelog generation.
7. **External Integration:** (Planned) Integration with other HisQu projects for comprehensive regest modification workflows.

## Possible Extensions

* Enhanced form interfaces for comfortable input (e.g., special widgets for annotations, auto-completion).
* Direct integration with annotation tools (e.g., upload/parsing of INCEpTION exports).
* Improved UI/UX with enhanced interactive elements.
* More robust ontology processing (e.g., with `rdflib` for parsing and validation).
* Full CRUD operations for regest creation and modification.
* Advanced search and filtering capabilities.
* Integration with additional external tools and databases.

## Common Issues & Hints

* npm errors or unexpected behavior when starting the frontend?
  * Ensure `Node.js` is correctly installed (`node -v`, `npm -v`)
  * Delete the `node_modules/` folder if necessary and run `npm install` again
  * Optional: Update outdated packages with `npm update` but check for potential breaking changes
* Authentication issues?
  * Verify that JWT_SECRET is properly set in the .env file
  * Check that email configuration is correct for verification emails
  * Ensure MongoDB is running

