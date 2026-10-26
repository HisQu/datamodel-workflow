# v1 inventory

Snapshot of 2026-10-12. Paths are relative to the workspace root (`Documents/DMW`).

## Repositories

All moved from `Documents/MEPHISTO` to `legacy/`, with history, stashes, local-only commits
and uncommitted work intact. Venvs, `node_modules`, caches and build output were removed.

### `legacy/dmw/`: the application (HisQu/datamodel-workflow)

| Checkout | Branch | Role | Unsaved work |
|---|---|---|---|
| `datamodel-workflow` | `dev` | Deployed v1 (datamodel.hisqu.de); main clone | untracked `docs/refactor_plan.md` (original plan v5, **only copy**) and `docs/references/`; 10 stashes; 6 local-only commits; nested clones in `.local/upstreams/` (haiu, apprc: 5 local-only commits) |
| `datamodel-workflow-refactor` | `refactor/datamodel-workflow` | The v1 refactor, draft **PR #183** to `dev` (+189,743 / −32,328, 1,142 files) | uncommitted `docs/design/Pipeline-User-Stories.md` and `docs/design/README.md` entry (last output of the DMW thread) |
| `dmw-provenance-review` | `refactor/deterministic-provenance` | Review worktree for deterministic provenance | none |
| `v2` (at `DMW/v2`) | `v2` (orphan) | This design | — |

### `legacy/deps/`: runtime dependencies (pinned by commit in v1's `pyproject.toml`)

| Repo | Checkouts | What it is | v1 contract |
|---|---|---|---|
| GTA | `GTA` (`DynamicModelSelection`), `GTA-refactor` (`refactor/completion-contract`, pinned `c7667e1`) | Python clients for model providers (OpenAI, Gemini, Anthropic, KISSKI) | Owns transport, retries, rate limits, model facts; DMW calls `create_api_completion_service(provider, wrap=…)` |
| MongoDBAPI | `MongoDBAPI` (`feature/kisski-gta-models-user-collection`) | Async data-access layer for users, annotations, ontologies (RG-shaped) | Document models and collection access |
| Embedding | `Embedding` (`main`), `Embedding-query-index` (`refactor/query-index`, pinned) | FAISS index build and similar-document search | Few-shot example retrieval |
| Ontology-Development | `Ontology-Development` (`core2duo`), `-coreApplied` (`coreApplied`), `-guidelines` (`refactor/guideline-selection`) | Ontology modules (FCO, `fco_extraction`, `rgo_*`), label lists, `rg_ontology_processor` package | Source of truth for the data model; published to via GitHub App |
| ontology-merging | not cloned (GitHub only, pinned `130ca9b`) | Merge review of generated ontology changes | |

### `legacy/pipelines/`: v1 generation pipelines (removed from the refactor, to rebuild as recipes)

| Repo | Checkouts | What it is |
|---|---|---|
| NER | `NER` (`main`, 9 local-only commits), `NER-refactor` | Annotation of documents with labels from the guidelines |
| OPA | `OPA` (`main`, 4 local-only commits, 9 stashes, 1 dirty file), `OPA-refactor` | Ontology Parser Assistant: plan → TBox/ABox generation from annotated regests |
| haiu | `haiu` (`feature/variable_input_format`) | LightRAG wrapper, used only by OPA's `rag` mode; dropped in the refactor |

### `legacy/corpus/`: source data

| Repo | What it is |
|---|---|
| RG_data | Raw Repertorium Germanicum data from project partners plus conversion scripts |
| RG-parser | Parser producing structured regests (branch `regex-annotations-rg3-rg4`) |
| regest-schema | JSON Schema for regest items, shared by RG_data, OPA and NER |

### `legacy/odk/`

| Repo | What it is |
|---|---|
| ontology-development-kit | INCATools ODK (upstream clone) |
| odk-workspace | Local ODK/ROBOT workspace and demo setup (not a git repo) |

### `legacy/notes/harness/`: steering material from `Desktop/Harness`

Codex steering prompts, the Part C maintainability audit, backend review, WP recheck,
UX foundation and workflow system design drafts, frontend mockups v1–v8 (HTML + PNG),
app screenshots, audit scripts, and two WIP backups from 2026-10-01.

## v1 refactor code size (`datamodel-workflow-refactor`, tracked files)

| Area | Lines | Notes |
|---|---|---|
| `src/datamodel_workflow/` | ~70,800 Python | largest: `runtime/` 22.8k (95 files), `routes/` 11.2k (57 files), `datamodel/` 10.2k, `pipeline/` 4.1k, `corpus/` 2.9k, `generation/` 2.0k, `steps/` 1.9k |
| `tests/` | ~69,200 Python (302 files) | roughly 1:1 with source |
| `frontend/src/` | ~46,700 TS/TSX/CSS (263 files) | React 19 on CRA, Tailwind 3, TanStack Query, `@xyflow/react`, i18next |
| `connect/` | ~3,900 Python | DMW Connect: paired local runner |

For comparison, the plan (2026-09-18) measured the pre-refactor backend at ~13.4k lines,
plus ~5.2k OPA and ~2.0k NER.

## v1 layering (enforced by import-linter in CI)

`core → capabilities (rdf, datamodel/*, knowledge, corpus, provenance, export) → steps →
pipeline → orchestration (threads) → composition (runtime) → transport (routes, worker,
CLI)`. Imports point down only. Only `runtime` knows Mongo, GitHub, GTA and settings.

## Key v1 documents

| Topic | Path (under `legacy/dmw/`) |
|---|---|
| Original plan, goals G1–G11, decisions D1–D24, WP0–WP17 | `datamodel-workflow/docs/refactor_plan.md` |
| Binding contracts (central rule, layers, step registry, API map) | `datamodel-workflow-refactor/docs/Contracts.md` |
| Implementation status and limits | `datamodel-workflow-refactor/docs/Status.md` |
| Work order, proposals, store boundary | `datamodel-workflow-refactor/docs/WorkOrder.md` |
| Work packages 1–31 (+9a) | `datamodel-workflow-refactor/docs/Workpackage*.md` |
| Architecture today vs target | `datamodel-workflow-refactor/docs/status-review-2026-10-01/Architecture.md` |
| UX brief: users, journeys, forced decisions F1–F26, layout, thread bar | `datamodel-workflow-refactor/docs/design/UX-Foundation.md` |
| Workflow versioning, review as nodes, change impact | `datamodel-workflow-refactor/docs/design/Workflow-System-Design.md` |
| Backend gaps G1–G12, inconsistencies C1–C6 | `datamodel-workflow-refactor/docs/design/Backend-Review.md` |
| Pipeline/workspace user stories W1–W4, P1–P12 (draft) | `datamodel-workflow-refactor/docs/design/Pipeline-User-Stories.md` |
| Clickable mockup and screenshots | `datamodel-workflow-refactor/docs/design/mockup/` |
| RG competency-question catalogue (170 questions) | `datamodel-workflow-refactor/docs/references/kompetenzfragen_RG_gesamtkatalog_1.md` |
| Ontology branches, versioning, merging, viewer | `datamodel-workflow-refactor/docs/{branch_versioning,ontology-branches,ontology_merging,ontology_viewer}.md` |
| Annotation spans and label-list versioning | `datamodel-workflow-refactor/docs/{annotation-spans,annotation-labellist-versioning}.md` |
| Server operations | `datamodel-workflow-refactor/docs/{SERVER_MAINTAINANCE,DeploymentChecklist}.md` |

## External systems v1 touches

MongoDB (server instance holds real user data; never use it for development), GitHub
(App for ontology repo reads/writes and issue reports; Actions CI), model providers
(KISSKI/Academic Cloud, OpenAI, Google, Anthropic) via GTA, Resend (email), Fuseki
(local SHACL-capable test store), NRESE/OWL-RS (store-check protocol at
`/api/v1/draft-check`), ResearchSpace (planned export target), CQ-Manager
(HisQu/CQ-Manager-Backend/-Frontend, planned for CQ consolidation).
