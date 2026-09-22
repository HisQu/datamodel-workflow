# Workpackage9: Durable worker and the first frontend annotation slice

Status: implementation specification; not implemented. Reviewed 2026-09-22.
Owner: DMW backend, frontend owner for compatibility review.
Original plan mapping: **worker slice of WP8; early WP9**. Workpackage numbers intentionally differ from the draft's WP numbers.

The existing annotation dialog runs against durable threads, survives API restart and stores results only after acceptance. This is the first deployable vertical milestone.

## Dependencies and plan references

Prerequisites: [Workpackage5](Workpackage5.md), [Workpackage8](Workpackage8.md).
Relevant findings: **R3, R7, R8** in the [implementation review](ImplementationReview.md#critical-findings).

- [9.2 Data model in MongoDB (D8)](refactor_plan.md#92-data-model-in-mongodb-d8)
- [9.3 Lanes and worker (D9)](refactor_plan.md#93-lanes-and-worker-d9)
- [9.4 API and frontend contract](refactor_plan.md#94-api-and-frontend-contract)
- [12. Cut candidates: do we need it?](refactor_plan.md#12-cut-candidates-do-we-need-it)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [background_workers.py](../src/datamodel_workflow/background_workers.py) — Process-pool generation to replace.
- [ner.py](../src/datamodel_workflow/routes/ner.py) — Generate/progress/review/copy/accept/reject adapters.
- [progress_sessions.py](../src/datamodel_workflow/progress_sessions.py) — Existing progress format.
- [workflow_events.py](../src/datamodel_workflow/workflow_events.py) — Existing completion events.
- [events.py](../src/datamodel_workflow/routes/events.py) — Events and acknowledgements.
- [app.py](../src/datamodel_workflow/app.py) — Worker startup must leave API lifecycle.
- [cli.py](../src/datamodel_workflow/cli.py) — Add worker entry point.
- [docker-compose.yml](../docker-compose.yml) — Add one separately deployed worker service.
- [useWorkflowRunner.ts](../frontend/src/hooks/useWorkflowRunner.ts) — Both progress transports remain consumed.
- [NerDialog.tsx](../frontend/src/components/ner/NerDialog.tsx) — Existing UI acceptance path.
- [test_worker_timeout_contract.py](../tests/test_worker_timeout_contract.py) — Timeout behavior.
- [test_workflow_events_contract.py](../tests/test_workflow_events_contract.py) — Event payload compatibility.

## Implementation steps

1. Add proposed threads/worker.py and scheduler.py with atomic queue claims, attempt tokens, not-before time and interactive/batch lanes. Use GTA's concurrency control; do not put provider calls inside HTTP handlers.
2. Deploy exactly one worker process/container initially, with overlapping worker startup prohibited. On restart mark its interrupted attempts failed; explicit user retry creates a new attempt. Do not implement automatic crash resume (C8).
3. Reject every late completion whose attempt token or expected state no longer matches. Cancellation suppresses persistence even when a provider cannot abort an in-flight request.
4. Keep scheduling/retry metadata minimal. GTA performs transport retries; an exhausted rate limit reschedules with a bounded deadline, preserving the same logical work without a busy loop.
5. Adapt annotation start/progress/review/copy/accept/reject/version endpoints to thread services. Return legacy IDs through a documented mapping; ambiguity follows Workpackage5's conflict policy.
6. Derive polling and terminal events from the same durable state. Keep both transport adapters until frontend callers move; event acknowledgement changes delivery state, not the workflow outcome.
7. Run the existing annotation dialog against the mock provider on two branches. Add clear pending, interrupted, failed and validation-needed messages using existing UI components.

## Acceptance and verification

- **W9-AC1:** Twenty queued mock runs execute with at most four concurrent calls; interactive work gets the next available priority slot and batch work eventually progresses.
- **W9-AC2:** Restarting the API does not lose queued/running worker work. Restarting the sole worker marks interrupted attempts failed and does not resume them automatically.
- **W9-AC3:** Cancel followed by a late provider success produces no accepted data and cannot overwrite a retry's draft.
- **W9-AC4:** Generate, edit, accept, reject and copy-draft work in the current UI; branch isolation, progress scale and terminal response shapes remain correct.
- **W9-AC5:** Polling and event delivery report the same terminal result after reconnect; neither transport creates a second run.

Add proposed tests/test_thread_worker.py and HTTP adapter tests; run existing progress/event/worker-timeout tests. Use a disposable worker/Mongo integration test for restart and claim behavior.

## Scope, cleanup and rollout

Delete annotation-specific worker orchestration once adapters switch. Preserve old ontology/e2e execution until their corresponding migration; no shared helper is removed while they import it.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

C8's lease-free choice is conditional on enforced singleton deployment. A second server worker requires claims with expiry/renewal and distributed capacity control before rollout.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](ImplementationReview.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](ImplementationReview.md#implementation-order) · [Overall plan](refactor_plan.md)
