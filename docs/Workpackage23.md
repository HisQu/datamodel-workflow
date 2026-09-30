# Workpackage23: Neutral storage and API names without workflow changes

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Owner: DMW, MongoDBAPI and Embedding maintainers with frontend owner.
Original plan mapping: **WP16; EMB-5**. Workpackage numbers intentionally differ from the draft's WP numbers.

Neutral document/segment/task names replace RG-shaped core storage and APIs while the existing frontend remains compatible.

## Dependencies and plan references

Prerequisites: [Workpackage16](Workpackage16.md). Coordinate evidence/graph identity
with [Workpackage20](Workpackage20.md), but an approved extraction release is not
required to design neutral storage. Extraction parity is verified once its
executor exists; naming changes cannot redefine source or interpretation semantics.
Relevant findings: **R2, R3, R6** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [3. Platform model](refactor_plan.md#3-platform-model)
- [5.2 Embedding](refactor_plan.md#52-embedding)
- [9.4 API and frontend contract](refactor_plan.md#94-api-and-frontend-contract)

## Code and test entry points

Neutral source revisions use [corpus models](../src/datamodel_workflow/corpus/models.py),
the [corpus repository](../src/datamodel_workflow/corpus/repository.py), and
[corpus routes](../src/datamodel_workflow/routes/corpus.py). Project configuration
selects the source adapter in [corpus_sources](../src/datamodel_workflow/projects/corpus_sources.py).
The [example-index adapter](../src/datamodel_workflow/generation/example_index.py)
supplies explicit scoped document and segment references to the pinned upstream
Embedding builder/query API. It does not decode numeric IDs. See the
[index build contract](workpackage6/Implementation.md) for the deliberate rebuild
of disposable derived indexes and the distinction between whole-document ranking
and source-segment provenance.

The entries below identify retained RG adapters and their frontend consumers,
not a second active workflow implementation. Sibling links follow the local layout.

- [RG_raw.py](../../MongoDBAPI/src/MongoDBAPI/RG_raw.py) — Legacy corpus model.
- [annotated.py](../../MongoDBAPI/src/MongoDBAPI/annotated.py) — Legacy annotation model.
- [ontologies.py](../../MongoDBAPI/src/MongoDBAPI/ontologies.py) — Legacy ontology model.
- [collection_scopes.py](../../MongoDBAPI/src/MongoDBAPI/collection_scopes.py) — Branch collection mapping/indexes.
- [lemma_embedding.py](../../Embedding/src/embedding/lemma_embedding.py) — Numeric regest/subentry vector IDs.
- [lemma_similarity_search.py](../../Embedding/src/embedding/lemma_similarity_search.py) — Legacy vector-ID interpretation.
- [branch_storage.py](../src/datamodel_workflow/branch_storage.py) — RG repository adapter.
- [regests.py](../src/datamodel_workflow/routes/regests.py) — Legacy routes.
- [regestTypes.ts](../frontend/src/types/regestTypes.ts) — Frontend model contract.
- [test_branch_storage.py](../tests/application/test_branch_storage.py) — Storage regression.
- [test_branch_route_contract.py](../tests/application/test_branch_route_contract.py) — Branch/tag contract.

## Implementation steps

1. Define neutral persisted document, segment, accepted artifact and evidence models using the scope IDs established in Workpackage2. Version the schema and agree access primitives upstream with MongoDBAPI.
2. Map existing RG corpus/source data through an explicit migration or read adapter. D3 excludes old generated outputs; it does not authorize deleting source text, personal edits, CQs or newly accepted refactor-era artifacts.
3. Migrate any new accepted/thread artifacts that require a schema change with a resumable, count/hash-verified procedure. Prefer a short controlled write pause to permanent dual writes.
4. Deliver EMB-5 mapping from opaque vector IDs to (document_id, segment_id/index) plus text/index revision. Keep legacy RG ID decoding inside the adapter only.
5. Expose neutral routes with old routes as thin aliases during transition. Preserve frontend requests through the adapter; do not combine naming changes with new workflow behavior.
6. Switch each reader/writer once, validate parity, then remove duplicate storage models after a documented compatibility window.

## Acceptance and verification

- **W23-AC1:** RG and the second-domain corpus run the same supported annotation/modelling tests with neutral IDs, including nonnumeric document IDs. Add extraction parity once that executor is available; until then record that part as pending rather than requiring release approval for naming work.
- **W23-AC2:** Migration interruption/retry preserves counts, source/CQ content, references and accepted-result hashes without duplicate records.
- **W23-AC3:** Old and neutral endpoints produce equivalent results for supported legacy calls; branch/project isolation and acceptance revision checks persist.
- **W23-AC4:** Embedding queries use the explicit segment mapping and do not infer document identity from string prefixes.

Run MongoDBAPI/Embedding contract suites plus DMW storage/API/frontend regressions. Rehearse migration on a sanitized disposable copy and record parity checks.

## Scope, cleanup and rollout

Retire old naming adapters only after usage inventory permits. Do not create a second active schema with indefinite dual writes.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Coordinate release pins and migration order across repositories. A migration for newly created platform data is distinct from the deliberately excluded legacy generated-data migration.

## Architecture alignment (2026-09-24)

Neutral names follow working generic corpus contracts, not the reverse. Preserve exact source revisions/structured field references and test both RG and non-RG before removing aliases.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
