# Workpackage15: Safe cut-over and verified deletion

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Status: browser batch caller migration implemented 2026-09-25; its obsolete scheduler, three endpoints and tests are removed. Individual annotation Generate now uses the existing thread composer with bounded browser proof; the direct NER generation/progress UI and endpoint pair are retired. Historical copy/review, the synchronous ontology/annotation E2E CLI and OPA generation remain. Full engine deletion/cutover is pending their migration. See [implementation and caller inventory](workpackage15/Implementation.md).
Individual ontology record Generate also enters the source-prefilled datamodel
composer; its direct popup, poller, generation routes and old workflow SSE/ACK
transport are removed. [Bounded browser and bookmark proof](RefactorLocalAcceptance.md#individual-record-ontology-generate-in-threads)
covered a reviewed plan/model draft, record reload and Back/Forward behavior.
Historical ontology review/edit/merge and CLI diagnostics stay; full engine
retirement and integrated release acceptance remain open.
Owner: DMW maintainers for backend cleanup/deployment; Patrick independently owns frontend migration; Johannes and the historians approve the delivered result.
Original plan mapping: **WP10; section 11 cleanup**. Workpackage numbers intentionally differ from the draft's WP numbers.

DMW runs its own engine without OPA/NER/haiu and removes only code whose behavior is replaced or deliberately retired.

Inbox changes may deliberately break legacy user-space and APIs. The backend supplies functionality and explicit contracts; coordinated migration protects unfinished user work, and the delivered experience must pass the integrated cutover gate. Backend cleanup readiness is recorded separately from that rollout approval.

## Dependencies and plan references

Prerequisites: [Workpackage6](Workpackage6.md), [Workpackage7](Workpackage7.md), [Workpackage8](Workpackage8.md), [Workpackage9](Workpackage9.md), [Workpackage10](Workpackage10.md), [Workpackage11](Workpackage11.md), [Workpackage12](Workpackage12.md), [Workpackage13](Workpackage13.md), [Workpackage14](Workpackage14.md).
Relevant findings: **R1, R3, R14** in the [implementation review](ImplementationReview.md#critical-findings).

Use the [interface inventory](workpackage1/InterfaceInventory.md) for capability dispositions and the transition or retirement condition of each affected consumer; it is not a blanket compatibility promise.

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
- The former `routes/ontology_support.py` helper is retired with direct generation; [ontology.py](../src/datamodel_workflow/routes/ontology.py) retains historical review and merge adapters.
- [run_e2e_batch.py](../scripts/run_e2e_batch.py) — CLI consumer to replace before deleting.
- [justfile](../justfile) — Old integration recipes.
- [.env.example](../.env.example) — Public configuration documentation.
- [Dockerfile.backend](../Dockerfile.backend) — Runtime dependencies/build.
- [UPSTREAM_ISSUES.md](UPSTREAM_ISSUES.md) — Historical instructions to supersede carefully.

## Implementation steps

1. Maintain a symbol/consumer deletion inventory, not a filename-only checklist. Keep HTTP response models needed by retained adapters even if they live in ontology_contracts.py; record intentional interface retirement and replacement contracts. Remove obsolete tests/helpers/config with each retired interface; migrate assertions only for behavior the new baseline retains. Distinguish unrelated merge prefix handling from removed generation repair.
2. Remove OPA, NER, haiu, LightRAG and requests-cache from active DMW imports/dependencies when the inventory permits. Explain any remaining transitive packages; add explicit GTA/Embedding/Mongo/validation pins.
3. Delete replaced workers, progress storage, preview assembly, retry wrappers and patches. Retain progress/event HTTP adapters only for the agreed transition, deriving them from threads; a documented intentional breaking change may retire an interface once affected users have a coordinated work-preservation path.
4. Finish settings migration for touched runtime paths and split the remaining ontology routes by concern. Do not turn this into unrelated auth/viewer redesign.
5. Replace or remove old CLI stage commands and e2e scripts after delivering the agreed thread API/CLI path or explicitly retiring their capability with affected users. Preserve annotation-only and mock-provider diagnostic capabilities. Coordinate frontend consumer migration with Patrick, who owns its implementation.
6. Archive or supersede obsolete operational docs; update startup/config/deployment instructions and remove public stale config names. Do not edit private credential files as part of cleanup.
7. Use a clean-start namespace/snapshot gate so old generated results cannot become examples. Preserve source documents, user-written CQ text, accounts and branch metadata. No destructive data purge is implied by D3.

## Acceptance and verification

- **W15-AC1:** A clean install and API/worker startup succeed without OPA/NER/haiu/LightRAG; source/import/dependency searches confirm their removal.
- **W15-AC2:** All retained endpoint contracts and backend tests pass, including explicit tests for intended replacement behavior. Test empty-cache and fresh-worker startup as well as warm paths. Frontend build/tests pass as part of the separate integrated rollout gate.
- **W15-AC3:** The delivered inbox experience completes the staging acceptance matrix on the final backend, and both Johannes and the historians approve the result. Legacy interactions may change deliberately; useful existing components are reused without requiring a wholesale frontend redesign.
- **W15-AC4:** Before/after source and dependency counts use the same measurement method; reductions do not replace correctness gates.
- **W15-AC5:** A deployment rollback rehearsal preserves new drafts/accepted results; older code is not allowed to write incompatible new-format storage.
- **W15-AC6:** The Mode A portion of the [methodological acceptance scenario](refactor_plan.md#methodological-purpose-and-acceptance)
  passes through the actual interface, including source evidence and a correction
  that revises questions and design. Annotation-only tests or saved discussion notes
  cannot substitute for it. Extraction readiness remains a separately reported gate.

**Backend cleanup readiness:** run the full deterministic and disposable-service integration suites and strict checks on new modules; verify dependency removal, replacement contracts, inventory dispositions and work-preserving rollback. Backend readiness may be recorded while frontend integration remains pending.

**Integrated cutover:** Patrick's delivered frontend passes build/maintainability checks and the staging acceptance matrix, unfinished work is protected by the verified transition, and Johannes and the historians both approve the delivered result. Report unsupported external integrations explicitly. Backend readiness alone does not authorize cutover.

## Scope, cleanup and rollout

The plan's net line estimate is a hypothesis, not an acceptance target. Keep only justified transition adapters and assign each a documented removal trigger. Coordinate intentional breaking changes with Patrick and affected CLI users; backend maintainers do not assume ownership of frontend implementation.

Before switching production, back up relevant metadata, drain or stop new claims, mark interrupted attempts explicitly and select the supported schema version. Verify how unfinished drafts and queued/running work remain accessible or migrate, including a paused rollout. Roll back application routing/version only where storage compatibility is proven; never erase new user work to restore old code.

## Decisions and external dependencies

Cutover requires delivered frontend behavior, approval from both Johannes and the historians, verified upstream releases and approved contract policy. Patrick owns frontend delivery; backend contract handoff and cleanup completion can precede integrated acceptance. No automatic publication or production switch is authorized by these planning documents.

## Architecture alignment (2026-09-24)

Do not erase useful source adapters while removing old engines. Replace RG loading with the WP16/26 corpus boundary and fixed recipe plumbing with WP29 only after tested callers switch; source histories and unfinished work survive.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](ImplementationReview.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](ImplementationReview.md#implementation-order) · [Overall plan](refactor_plan.md)
