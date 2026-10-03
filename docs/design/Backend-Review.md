# Backend review: spec gaps and structure (2026-10-03, head `d65dd37`)

**Scope:**
1. Does the backend provide everything the agreed interface ([UX-Foundation.md](UX-Foundation.md)) and the contracts need?
2. Where is the code tangled, redundant or badly sorted?

All numbers were measured at `d65dd37` with the review agent's AST, import-graph and OpenAPI surveys (scripts kept outside the repo).

## Summary

- **Dependencies are clean at the top level.** There are no import cycles: the cycle baseline is empty, and import-linter enforces the seven layers in CI. So no "dependency hell" between packages.
- **The problems are size, duplication and naming inside the allowed structure:**
  - `runtime` holds 37% of the backend, and logic lives there that the contracts assign elsewhere.
  - Route factories of 400–600 lines.
  - Six places for "datamodel/ontology" and five for "pipeline".
  - Two HTTP surfaces for the same commands.
  - 496 RG-specific names.
- **Spec gaps for the interface:** 12 capabilities the agreed screens need are missing or only partly there. Five of them block an MVP.

---

## 1. Spec gaps: what the interface needs that the backend doesn't provide

| # | Needed for | Status | What's missing | MVP? |
|---|---|---|---|---|
| G1 | **Document view on neutral routes** (F26, WP23) | partial | documents are read through `/api/regest*` (RG names, RG version paths `/{ontology_version}/{annotation_version}`) **and** `/api/corpus/*`. There's no neutral "document with its accepted results per result type" read | **yes** |
| G2 | **Accepted results per document and type** (annotations, models; layers in the document view) | partial | only through the RG-specific regest routes and `/api/ner/*`. Needed: `GET documents/{id}/results?type=` | **yes** |
| G3 | **Run status per pipeline node** (run mode, step strip) | partial | derivable from `RecipeThread.items` + `pending_step_id`; no projection of "node → status, output ref, who acts" | **yes** |
| G4 | **Pipeline graph with input nodes** (corpus, release, examples, request) | partial | `RecipeGraph` has `external_inputs` as a plain map; example and ontology selections sit inside steps | **yes** |
| G5 | **Thread list as in T3** (search, manual order, unread) | partial | `GET /api/threads` filters branch, **task**, document, recipe, status, but has **no free-text search** (the old frontend's query isn't in the API), no per-user manual order, no unread state. It also still filters by `task`, a task family (Contracts §1) | **yes** |
| G6 | **Example search** (top-n eligible examples for a document, with version, similarity, acceptance facts) | missing | the ranker exists internally (`knowledge/examples`, `runtime/pipeline_examples`); no route | after MVP |
| G7 | **Semver for the example range** (`core 1.x` instead of the same snapshot) | contract conflict | W6-AC2 and the current eligibility rule require the *same snapshot* and an exact guideline hash. The contract needs amending: range + version recorded per example | after MVP |
| G8 | **Term "used by"** (ontology class → accepted results and documents that use it) | missing | no query by term | after MVP |
| G9 | **Readable model statements** (ABox + evidence → numbered statements, diff against the base release) | partial | the existing ontology-review diff (new/changed/existing) works on TBox; no statement-level projection of a draft with evidence numbers | after MVP |
| G10 | **Pipeline working copy → publish semver**, and **step types** | missing | personal recipes save a commit; no semver tag, no suggested bump, no reusable step fragments | after MVP |
| G11 | **Conversation with the agent** outside a run (thread bar chat) | missing | `POST /threads/{id}/messages` stores notes; nothing answers. Needs a conversational step kind or a minimal "converse" recipe; one runner, no side channel | after MVP |
| G12 | **Change impact** (release diff → hit results by severity → migration pipeline) | missing | no release diff or impact query | later |

**Also needed by the agreed UI, but small:**
- A per-user **preference store** for pane layout, thread order and side pinning. Recipe layout exists, but only per recipe.
- **Accept with a diff against the current accepted result** (plan §9.1): `/api/results/diff` exists, but the accept routes don't offer it as a step. Verify when building D10.

## 2. Contract inconsistencies

| # | Finding | Rule | Where |
|---|---|---|---|
| C1 | **Two HTTP surfaces for the same commands.** Task-family endpoints (`/threads/{id}/run`, `/model`, `/extract`, `/annotation-preview`, `/model-preview`, `/review`, `/extraction-review`, `/extraction/accept`) next to `/api/runs`, `/runs/preview`, `/runs/{id}/human-input`. Also `/api/batches` next to `/api/thread-batches` | Contracts §1 (no task branches), §8 (aliases only while a current caller needs them) | `routes/threads.py`, `routes/thread_batches.py`, `routes/pipeline.py` |
| C2 | **Legacy NER/regest surface** still mounted: `/api/ner/*` (7), `/api/regest*` (7), `/api/github_annotation/*` | plan §9.4 (transition adapters only for agreed consumers) | `routes/ner.py`, `routes/regests.py`, `routes/github_annotation.py` |
| C3 | **Residual task branching** in code: `knowledge/examples.py:200` `if task == "annotation"`; `runtime/model_catalog.py:164` `use_case == "ner"`; `routes/pipeline_views.py:144` `wire_kind == "datamodel"`; `runtime/pipeline.py:696` checks the output name `"extraction"` outside the registry | Contracts §1 and §5 (no `if kind == …` outside the registry) | as listed |
| C4 | **RG names in code:** 496 occurrences (routes 269, runtime 173, http_transport 18, ontology_merge_review 17) | plan G6, §3; WP16, WP23 | mostly `routes/regests.py`, `runtime/records.py`, `runtime/ontology_branches.py`, corpus Mongo source |
| C5 | **`runtime` holds logic, not only composition.** Release policy, acceptance, publication candidates, context building and tool execution live in `runtime/pipeline_*.py` (5,508 lines in 9 files). Only 11% of `runtime` is pure functions, but large rule blocks sit in I/O modules | Contracts §2 ("runtime is the only place that knows Mongo, GitHub, GTA"; logic belongs in capabilities, pipeline and orchestration) | `runtime/pipeline.py` 1,249 lines, `pipeline_release.py` 1,155, `pipeline_results.py` 602, `pipeline_publication.py` 539, `pipeline_context.py` |
| C6 | **Thin transports aren't thin.** Router factories are single functions of 619 lines (`create_thread_router`), 421 (`create_import_router`), 368 (prompts), 276 (regests), 272 (corpus), 254 (ner) | Contracts §8 ("thin transports") | `routes/*.py` |

## 3. Structure smells

### 3.1 Size and mass

| Package | Lines | Depends on | Used by | Note |
|---|---|---|---|---|
| `runtime` | 20,320 (37%) | 28 packages | 6 | composition plus a lot of domain logic (C5) |
| `routes` | 10,613 (19%) | 27 | 3 | fat factories (C6); 37 endpoints with no frontend caller (some are future UI) |
| `validation` | 2,952 | 3 | 11 | healthy hub |
| `corpus` + `runtime/corpus` | 2,810 + 4,858 | — | — | the corpus logic is split across a capability and a large runtime subtree (`repository` 1,135, `imports/service` 857, `imports/review` 511) |

### 3.2 One concept, many places (redundant, unsorted)

- **Datamodel/ontology lives in 6 packages + 2 root modules + 5 route modules:**
  - packages: `ontology/`, `ontology_design/`, `ontology_merge/`, `datamodel_snapshots/`, `runtime/ontology_*`, `publishing/`
  - root modules: `ontology_merge_review.py` (574 lines), `ontology_file_manifest.py`
  - route modules: `github_ontology`, `ontology_publication`, `ontology_branches`, `ontology_merge`, `core_preview` + `datamodel_snapshots`
  - **Proposal:** one `datamodel/` capability with subpackages `snapshots`, `design` (candidate, checks), `merge`, `publish`, and one route module per resource.
- **"Pipeline" lives in 5 places:** `pipeline/` (2,633), `runtime/pipeline*.py` (5,508 lines in 9 files), `threads/pipeline.py` (763), `routes/pipeline*.py`, `generation/` (run_stage, prompts, request tools).
  - **Proposal:** the rules go back to `pipeline/` (resolver, run loop, results, release policy as pure functions); `runtime` keeps only the Mongo/GitHub/GTA ports; `generation` stays the provider-call boundary.
- **Annotation in 3 places:** `annotation/` (parsing, guidelines), `steps/kinds/annotate`, legacy `routes/ner.py` + `routes/github_annotation.py`. The legacy routes go with C2.
- **16 root-level modules without a package:** `ontology_merge_review` (574), `profile_portrait`, `record_views`, `generation_placeholders`, `i18n`, `http_response`, `github_errors`, `mongo_topology`, `diagnostics`, … They belong in `core`, `http_transport` or the owning capability. Sorting them is cheap and makes the layers readable.

### 3.3 Coupling inside the capability layer

The layer contract allows any capability to use any other, as long as there are no cycles. The real dependency order is implicit:

`rdf → datamodel_snapshots → validation → ontology_design → extraction → export` (strongest edges: `ontology_design → validation` 13, `extraction → validation` 9, `export → extraction` 4).

**Proposal:** write that order down as sub-layers in the import contract, so new code can't add a sideways edge unnoticed. It holds today; it just isn't protected.

### 3.4 Long functions (≥ 120 lines, outside the route factories)

- `runtime/corpus/imports/service.stage` 168
- `runtime/pipeline_tools.__call__` 162
- `validation/checker._run_check` 154
- `corpus/imports/absence.decide` 141
- `datamodel_snapshots/builder.build_snapshot` 139
- `pipeline_release._check_execution` 138
- `ontology_merge_review.build_merge_review` 138
- `pipeline_context.build_context` 136
- `pipeline_publication.build_candidate` 134
- `runtime/pipeline._prepare_for` 132
- `ontology_design/model_checks.check_candidate` 132
- `ontology_merge_review.evaluate_and_apply_merge` 130

Most of them mix one rule with its I/O. Splitting them goes together with C5.

## 4. Suggested order (for Codex, before and alongside the MVP frontend)

1. **MVP blockers G1–G5:**
   - a neutral document read with accepted results per type
   - run status per node
   - graph input nodes
   - thread list search, plus per-user order, unread and preferences
2. **C1 + C2:** retire the task-family and legacy endpoints once the new frontend uses `/api/runs` and the neutral routes. That removes most of C4's RG names in `routes`.
3. **C3:** move the four task and kind checks into the registry.
4. **Restructuring (C5, C6, 3.2, 3.3):**
   - one `datamodel/` capability
   - pipeline rules back into `pipeline/`
   - root modules sorted into packages
   - router factories split per resource
   - sub-layers written into the import contract
   
   Behaviour stays the same; the existing gates prove it.
5. **After the MVP:** G6–G12 in the order the screens need them. G7 starts with the W6 contract amendment.
