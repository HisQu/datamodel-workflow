# Workpackage15: Safe cut-over and verified deletion

Status: implementation specification; not implemented. Reviewed 2026-09-22.
Owner: DMW maintainers.
Original plan mapping: **WP10; section 11 cleanup**. Workpackage numbers intentionally differ from the draft's WP numbers.

DMW runs its own engine without OPA/NER/haiu and removes only code whose behavior is replaced or deliberately retired.

## Dependencies and plan references

Prerequisites: [Workpackage6](Workpackage6.md), [Workpackage7](Workpackage7.md), [Workpackage8](Workpackage8.md), [Workpackage9](Workpackage9.md), [Workpackage10](Workpackage10.md), [Workpackage11](Workpackage11.md), [Workpackage12](Workpackage12.md), [Workpackage13](Workpackage13.md), [Workpackage14](Workpackage14.md).
Relevant findings: **R1, R3, R14** in the [implementation review](ImplementationReview.md#critical-findings).

- [11. What gets deleted](refactor_plan.md#11-what-gets-deleted)
- [12. Cut candidates: do we need it?](refactor_plan.md#12-cut-candidates-do-we-need-it)
- [13. Work packages](refactor_plan.md#13-work-packages)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [pyproject.toml](../pyproject.toml) — Dependency declarations.
- [uv.lock](../uv.lock) — Transitive dependency resolution.
- [app.py](../src/datamodel_workflow/app.py) — Startup imports and compatibility patches.
- [background_workers.py](../src/datamodel_workflow/background_workers.py) — Old worker implementation.
- [upstream_compat.py](../src/datamodel_workflow/upstream_compat.py) — Compatibility monkey patches.
- [thread_logging_resilience.py](../src/datamodel_workflow/thread_logging_resilience.py) — Old upstream logging repair.
- [ontology_contracts.py](../src/datamodel_workflow/ontology_contracts.py) — Mix of legacy OPA and live API contracts.
- [ontology_preview.py](../src/datamodel_workflow/services/ontology_preview.py) — Legacy preview path.
- [ontology_support.py](../src/datamodel_workflow/routes/ontology_support.py) — Shared legacy helpers.
- [run_e2e_batch.py](../scripts/run_e2e_batch.py) — CLI consumer to replace before deleting.
- [justfile](../justfile) — Old integration recipes.
- [.env.example](../.env.example) — Public configuration documentation.
- [Dockerfile.backend](../Dockerfile.backend) — Runtime dependencies/build.
- [UPSTREAM_ISSUES.md](UPSTREAM_ISSUES.md) — Historical instructions to supersede carefully.

## Implementation steps

1. Create a symbol/consumer deletion inventory, not a filename-only checklist. In particular keep HTTP response models used by frontend adapters even if they live in ontology_contracts.py; distinguish unrelated merge prefix handling from removed generation repair.
2. Remove OPA, NER, haiu, LightRAG and requests-cache from active DMW imports/dependencies when the inventory permits. Explain any remaining transitive packages; add explicit GTA/Embedding/Mongo/validation pins.
3. Delete replaced workers, progress storage, preview assembly, retry wrappers and patches. Retain progress/event HTTP adapters if external consumers still require them, deriving them from threads.
4. Finish settings migration for touched runtime paths and split the remaining ontology routes by concern. Do not turn this into unrelated auth/viewer redesign.
5. Replace or remove old CLI stage commands and e2e scripts only after their users have a working thread API/CLI path. Preserve annotation-only and mock-provider diagnostics.
6. Archive or supersede obsolete operational docs; update startup/config/deployment instructions and remove public stale config names. Do not edit private credential files as part of cleanup.
7. Use a clean-start namespace/snapshot gate so old generated results cannot become examples. Preserve source documents, user-written CQ text, accounts and branch metadata. No destructive data purge is implied by D3.

## Acceptance and verification

- **W15-AC1:** A clean install and API/worker startup succeed without OPA/NER/haiu/LightRAG; source/import/dependency searches confirm their removal.
- **W15-AC2:** All retained endpoint contracts, backend tests and frontend build/tests pass. Test empty-cache and fresh-worker startup as well as warm paths.
- **W15-AC3:** The existing frontend completes the staging acceptance matrix on the final backend.
- **W15-AC4:** Before/after source and dependency counts use the same measurement method; reductions do not replace correctness gates.
- **W15-AC5:** A deployment rollback rehearsal preserves new drafts/accepted results; older code is not allowed to write incompatible new-format storage.

Run the full deterministic and disposable-service integration suites, strict checks on new modules, frontend build/maintainability checks and the staging smoke matrix. Report unsupported external integrations explicitly.

## Scope, cleanup and rollout

The plan's net line estimate is a hypothesis, not an acceptance target. Keep only justified compatibility adapters and assign each a documented removal trigger.

Before switching production, back up relevant metadata, drain or stop new claims, mark interrupted attempts explicitly and select the supported schema version. Roll back application routing/version only where storage compatibility is proven; never erase new user work to restore old code.

## Decisions and external dependencies

Cut-over requires delivered frontend behavior, verified upstream releases and approved contract policy. No automatic publication or production switch is authorized by these planning documents.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](ImplementationReview.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](ImplementationReview.md#implementation-order) · [Overall plan](refactor_plan.md)
