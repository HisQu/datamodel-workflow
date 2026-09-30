# Workpackage1 deletion inventory: current disposition

Updated 2026-09-30 on `refactor/datamodel-workflow`. The original 2026-09-22
route-by-route candidate inventory remains in Git history; it is not a list of
current callers. The [interface inventory](InterfaceInventory.md) labels its
dated payload audit, and the [completion ledger](../RefactorCompletionPlan.md)
tracks unfinished user capabilities. No original source data or production
repository is removed by this inventory.

## Retired execution, retained capabilities

The NER/OPA/haiu generators, direct record generation dialogs and pollers,
workflow SSE/ACK transport and synchronous E2E executor were replaced by the
shared DMW thread/cohort worker and authenticated CLI. The clean-environment
[cutover checks](../archive/RefactorLocalAcceptance-2026-09-30.md#ner-and-opa-execution-cutover-checks)
passed at `f185d5a`. Old version **read/copy/review/edit/merge** remains for
historical records where it has real callers; these adapters do not keep the
old generators alive. New accepted outputs use thread/published-slot identity,
not legacy version identity. The direct historical inventory can still explain
old payloads but must not prescribe retired endpoints as runnable commands.

## Bounded cleanup: software verified

Committed source cleanup `cadb03d` removes code with no current caller or
independent behavior. The [local acceptance record](../archive/RefactorLocalAcceptance-2026-09-30.md#ner-and-opa-execution-cutover-checks)
has the full offline, fresh-install and frontend results. A full integration
rerun was not performed for this bounded cleanup; the PR-wide redundancy
audit remains separate.

| Removed or simplified | Retained owner and behavior |
| --- | --- |
| `generation_dependencies.py` and its sole three tests | Frozen preparation, exact source/grant checks and deterministic [draft provenance](../../src/datamodel_workflow/threads/provenance.py) own current identities; no metadata-only fallback is kept. |
| Shadowed singular `/api/regest/random` alias | The used plural `/api/regests/random` route and its navigation contract remain. |
| Uncalled annotation `transform_pipeline_result_to_entities` and `mongo_resilience.py` | Active annotation entity coercion, Mongo operations and resilience at their actual callers remain. |
| Uncalled ontology merge persistence wrapper plus TBox/ABox argument-only wrappers | Historical review/edit/merge routes call the shared `_persist_ontology_updates` in `routes/ontology_review.py`; TBox/ABox and changed-version persistence behavior stays tested there. |
| Orphan annotation entity editor/dialog sections and unused `EntityTable` edit/action branch | The read-only `AnnotationField` table remains; `AnnotationTextEditor` owns active annotation editing. |
| Duplicate root npm setup, broken E2E sample shell commands with their sole fixtures, inert TOC workflow, unused Socket.IO dependency and its lockfile transitives | Frontend-owned npm build/tests, current DMW CLI/cohort helper, active documentation and thread status/events remain. |
| Two E2E-absence assertions on a fake app that never mounted the E2E router | Meaningful mounted-route, owner, source, provenance, retry, active-batch and persistence tests remain; ontology persistence tests now target the shared owner for both TBox and ABox. |

The current deletion does **not** retire active historical review, merge, copy or
read capabilities; thread/cohort batches; source and provenance audit; failed
run retry; owner isolation; extraction drafts; or the reviewed publisher. A
missing repository caller alone does not prove an external interface unused.
Retire another path only after identifying its actual consumer, replacement
purpose, permission boundary, regression proof and rollback/data consequence.

## Retained ontology API ownership

The Q11 cleanup separates the former 1,577-line ontology router by its existing
responsibilities. `routes/ontology.py` now only composes these owners. No endpoint,
generator, publication authority or historical data was added or removed.

| Route owner | Retained functionality and concrete callers |
| --- | --- |
| `routes/ontology_reads.py` | Tags, refs, files and historical viewer. `HistoricalOntologyViewerPage` uses the viewer; explicit-ref reads retain their authenticated source/configuration checks. |
| `routes/ontology_branches.py` | Branch listing, creation and historical example import. `OntologyBranchContext`, `CreateOntologyBranchDialog` and `ImportOntologyBranchDialog` call these endpoints. |
| `routes/ontology_review.py` | Historical review, acceptance, rejection, deletion, generated payload decoding and the shared verified persistence helper. `OntologyReviewDialog` rejects records; `Drawer` deletes them. |
| `routes/ontology_merge.py` | Historical merge review, TBox/ABox edits, decision debug export and merge preparation. `OntologyReviewDialog` owns the active merge/edit/prepare calls. |
| `routes/ontology_publication.py` | Historical upload and merge publication, verified branch-head checks and the shared guard that prevents bypassing configured thread publication. The historical viewer uploads; `OntologyReviewDialog` publishes a prepared merge. |

Endpoints without a current frontend caller remain external API contracts; their
absence from frontend searches does not authorize deletion. Internal test patches
now target the actual owner. The split retains the full OpenAPI schema exactly,
including all 18 paths, authentication dependencies, request and response schemas.
This source-only cleanup does not close the unfinished D2 historical adoption or
inline RDF merge capabilities.

Remaining product work belongs in the single [D2–D7 ledger](../RefactorCompletionPlan.md):
typed reuse of compatible saved intermediate artifacts, historical input
adoption and inline RDF merge, complete source/general-project support, checked
release/export and provider/workspace acceptance. Code deletion does not close
those capabilities or authorize real historical interpretation or publication.
