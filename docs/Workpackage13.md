# Workpackage13: Complete frontend compatibility and inbox integration

Status: implementation specification; not implemented. Reviewed 2026-09-22.
Owner: DMW API owner with Patrick and document-search owner.
Original plan mapping: **WP9; remaining WP8 API integration**. Workpackage numbers intentionally differ from the draft's WP numbers.

The existing generation, review and batch workflows use the thread engine end to end. Small coordinated UI additions expose capabilities that unchanged payloads cannot represent.

## Dependencies and plan references

Prerequisites: [Workpackage9](Workpackage9.md), [Workpackage11](Workpackage11.md), [Workpackage12](Workpackage12.md).
Relevant findings: **R3, R8, R14** in the [implementation review](ImplementationReview.md#critical-findings).

- [3.5 Boundaries with parallel work](refactor_plan.md#35-boundaries-with-parallel-work)
- [9.1 Threads, documents and conversations](refactor_plan.md#91-threads-documents-and-conversations)
- [9.4 API and frontend contract](refactor_plan.md#94-api-and-frontend-contract)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [ontology.py](../src/datamodel_workflow/routes/ontology.py) — Legacy modelling and merge adapters.
- [e2e.py](../src/datamodel_workflow/routes/e2e.py) — Existing e2e orchestration.
- [ner.py](../src/datamodel_workflow/routes/ner.py) — Annotation adapters.
- [e2e_batch_runner.py](../src/datamodel_workflow/e2e_batch_runner.py) — CLI consumer.
- [Drawer.tsx](../frontend/src/components/Drawer.tsx) — Existing left panel.
- [RegestList.tsx](../frontend/src/components/drawer/RegestList.tsx) — Document view owned with search work.
- [OntologyReviewDialog.tsx](../frontend/src/components/ontology/OntologyReviewDialog.tsx) — Modelling review UX.
- [AnnotationReviewDialog.tsx](../frontend/src/components/ner/AnnotationReviewDialog.tsx) — Annotation review UX.
- [BatchE2EDialog.tsx](../frontend/src/components/BatchE2EDialog.tsx) — Batch UI.
- [batchRun.ts](../frontend/src/components/batch/batchRun.ts) — Browser batch scheduling.
- [CQ.tsx](../frontend/src/components/CQ.tsx) — Intent input.
- [workflowEvents.ts](../frontend/src/utils/workflowEvents.ts) — Event transport.

## Implementation steps

1. Finish the endpoint inventory mapping to one thread application service. Generation, preview, review, edits, accept, reject, delete, copy and e2e are adapters; route handlers must not call other route handlers.
2. Carry thread_id and draft revision in new API calls and additive frontend state. Retain compatible old payloads only where unambiguous; handle ambiguous legacy review with a conflict. Keep the accepted-result replacement diff and confirmation.
3. Move batch scheduling into the backend using the existing batch form/results table. Retain start/status payloads while turning browser concurrency into a requested policy capped by server capacity.
4. Add document/thread views, required intent, contract diffs/results and thread-specific review navigation through existing components. Coordinate document listing/search changes with its owner.
5. Choose the retained status stream and migrate useWorkflowRunner. Keep polling endpoints as read adapters until all deployed consumers have moved; then remove duplicate client polling behavior.
6. Accept deprecated context_mode fields during migration and explain the effective context behavior without claiming that haiu was used. Keep generate_test backed by the mock provider until its consumer changes.
7. Prepare issue-ready change descriptions with exact payloads, empty/error states and acceptance steps. Track frontend delivery in this repository's implementation record; merely filing an issue is not a completed UI dependency.

## Acceptance and verification

- **W13-AC1:** Current UI completes generate → review/edit → accept/reject, copy annotation, merge prepare/publish, viewer, branch import and a small batch on two branches.
- **W13-AC2:** Two same-document threads are reviewable independently through the new selector; old ambiguous requests do not read or accept the wrong draft.
- **W13-AC3:** Closing/reloading the browser does not stop a batch; reconnect renders stored results with no duplicate submission.
- **W13-AC4:** An empty modelling intent receives useful guidance; annotation-only generation remains usable.
- **W13-AC5:** New statuses and contract failures have visible next actions; no new UI view requires direct knowledge of worker/storage implementation.

Run backend HTTP contract tests, frontend test/build/maintainability scripts and documented browser acceptance on staging. Add browser automation using the established project tooling if available; record manual evidence otherwise.

## Scope, cleanup and rollout

Remove duplicated browser batch orchestration after server scheduling is live. Old routes remain thin adapters until their inventory shows zero consumers; no wholesale frontend rewrite.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Patrick's acceptance of UI/API changes is coordination, not proof of delivery. Phase A cut-over depends on the required UI behavior actually working.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](ImplementationReview.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](ImplementationReview.md#implementation-order) · [Overall plan](refactor_plan.md)
