# Workpackage9: Durable worker and the first inbox annotation capability

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): backend implemented and tested on 2026-09-23. See the
[worker/API handoff](workpackage9/Implementation.md). Core activation and
frontend integration remain separate rollout gates. The authorized
[WP9a inbox prototype](Workpackage9a.md) provides a maintained-interface
baseline that Patrick can evolve; WP13 still owns coordinated consumer migration.
Owner: DMW backend for worker/services/contracts; Johannes authorized the WP9a
prototype in the existing frontend, and Patrick may refine and integrate it.
Original plan mapping: **worker slice of WP8; early WP9**. Workpackage numbers intentionally differ from the draft's WP numbers.

The backend supplies durable annotation threads that survive API restart and store accepted results only after the applicable review or validation gate. WP9a supplies the first maintained-interface inbox prototype; Patrick can evolve it and coordinate later consumer migration. The minimum human-review flow has one owner who reviews, edits and accepts their own work. D4's separate opt-in batch path may auto-accept only validated results and remains an existing decision. Backend package completion and the first integrated rollout are separate gates; Johannes and the historians review the delivered experience, which does not make them additional approvers of each thread.

Daniel's accepted six-module Core commit is the starting datamodel baseline. The new workflow moves forward from it; compatibility with or migration of pre-refactor ontology history is not required for the first annotation capability. New refactor-era snapshots and audit remain durable, and the original checkout/data are preserved. Assignment to another reviewer, multiple approval levels and simultaneous collaborative editing are proposed cut candidates for later discussion, not established requirements or already approved removals. Keep revision checks and idempotent acceptance for one owner using two tabs or retrying a request.

## Dependencies and plan references

Prerequisites: [Workpackage5](Workpackage5.md), [Workpackage8](Workpackage8.md).
Relevant findings: **R3, R7, R8** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

Use the [interface inventory](workpackage1/InterfaceInventory.md) to distinguish essential behavior, transition interfaces, intentional inbox changes and unused interfaces. It does not freeze the current frontend or legacy payloads.

- [9.2 Data model in MongoDB (D8)](refactor_plan.md#92-data-model-in-mongodb-d8)
- [9.3 Lanes and worker (D9)](refactor_plan.md#93-lanes-and-worker-d9)
- [9.4 API and frontend contract](refactor_plan.md#94-api-and-frontend-contract)
- [12. Cut candidates: do we need it?](refactor_plan.md#12-cut-candidates-do-we-need-it)

## Code and test entry points

Implemented entry points:

- [queue](../src/datamodel_workflow/threads/queue.py), [worker](../src/datamodel_workflow/threads/worker.py) and [service](../src/datamodel_workflow/threads/service.py) — scheduling, execution and owner actions over the WP5 repository.
- [thread routes](../src/datamodel_workflow/routes/threads.py), [runtime composition](../src/datamodel_workflow/runtime/generation.py) and [worker process](../src/datamodel_workflow/worker.py) — explicit capability boundary and separate deployment.
- [worker integration tests](../tests/threads/test_thread_worker.py), [HTTP integration tests](../tests/threads/test_thread_routes.py) and [service boundary tests](../tests/threads/test_thread_service_boundaries.py).

The following legacy consumers stay on their existing path until Patrick switches
them to the thread API. They never start both engines for one action.

- [background_workers.py](../src/datamodel_workflow/background_workers.py) — Process-pool generation to replace.
- [ner.py](../src/datamodel_workflow/routes/ner.py) — Generate/progress/review/copy/accept/reject adapters.
- [progress_sessions.py](../src/datamodel_workflow/progress_sessions.py) — Existing progress format.
- [threads.py](../src/datamodel_workflow/routes/threads.py) — Durable thread status and replayable events; the former workflow SSE/ACK transport is retired.
- [app.py](../src/datamodel_workflow/app.py) — Worker startup must leave API lifecycle.
- [cli.py](../src/datamodel_workflow/cli.py) — Add worker entry point.
- [docker-compose.yml](../docker-compose.yml) — Add one separately deployed worker service.
- [useThreadEvents.ts](../frontend/src/threads/useThreadEvents.ts) — Current thread event/status consumer; the former dual progress runner is retired.
- [NerDialog.tsx](../frontend/src/components/ner/NerDialog.tsx) — Existing UI acceptance path.
- [useThreadEvents.test.tsx](../frontend/src/threads/useThreadEvents.test.tsx) — Current thread event consumer coverage; former worker-timeout and workflow-event tests were retired with the old transport.

## Implementation steps

1. Add proposed threads/worker.py and scheduler.py with atomic queue claims, attempt tokens, not-before time and interactive/batch lanes. Use GTA's concurrency control; do not put provider calls inside HTTP handlers.
2. Deploy exactly one worker process/container initially, with overlapping worker startup prohibited. On restart mark interrupted generation attempts failed; explicit user retry creates a new attempt. Do not automatically rerun paid generation after a crash (C8). Separately, replay WP5's persisted acceptance operations to finish interrupted writes without a provider call.
3. Reject every late completion whose attempt token or expected state no longer matches. Cancellation suppresses persistence even when a provider cannot abort an in-flight request.
4. Keep scheduling/retry metadata minimal. GTA performs transport retries; an exhausted rate limit reschedules with a bounded deadline, preserving the same logical work without a busy loop.
5. Supply annotation start/status/review/copy/accept/reject/version capabilities through thread services with explicit thread/draft identity for the owner. Retain temporary legacy mappings only for explicitly identified current frontend consumers; ambiguity follows Workpackage5's conflict policy. Record deliberate payload and user-space changes instead of preserving incompatible document/version-only behavior.
6. Derive polling and terminal events from the same durable state. Coordinate transport changes with Patrick for current frontend consumers; keep only their agreed transition adapters, with explicit retirement conditions. Event acknowledgement changes delivery state, not the workflow outcome.
7. Deliver mock-provider contracts and acceptance scenarios on two branches, including pending, interrupted, failed and validation-needed states and next actions. WP9a is an authorized prototype in the maintained frontend; Patrick can refine its component choices. Review the delivered annotation experience with Johannes and the historians before rollout; this is evaluation of the capability, not a per-thread collaborative review workflow. Backend completion is still distinct from frontend delivery.

## Acceptance and verification

- **W9-AC1:** Twenty queued mock runs execute with at most four concurrent calls; interactive work gets the next available priority slot and batch work eventually progresses.
- **W9-AC2:** Restarting the API does not lose queued/running worker work. Restarting the sole worker marks interrupted generation attempts failed and does not rerun them automatically; persisted acceptance writes recover without a new model call.
- **W9-AC3:** Cancel followed by a late provider success produces no accepted data and cannot overwrite a retry's draft.
- **W9-AC4:** Backend contracts let one owner generate, edit, accept, reject and copy a draft with branch/draft isolation and defined terminal outcomes. Every retained current-frontend transition adapter passes its selected contracts; deliberate changes have a documented replacement or retirement disposition.
- **W9-AC5:** Polling and event delivery report the same terminal result after reconnect; neither transport creates a second run.

Add proposed tests/threads/test_thread_worker.py and HTTP adapter tests; run existing progress/event/worker-timeout tests. Use a disposable worker/Mongo integration test for restart and claim behavior.

**Backend completion:** W9-AC1–AC5, the capability handoff and selected adapter tests may be completed independently of frontend delivery. **Integrated rollout:** the delivered annotation experience must demonstrate generation, editing, acceptance, rejection, copying and recovery on two branches and be reviewed with Johannes and the historians. Their review judges the delivered capability; it does not add approvals to individual thread acceptance. WP9a is an intermediate prototype; Patrick's coordinated integration in WP13 and the rollout review remain separate gates.

## Scope, cleanup and rollout

Delete annotation-specific worker orchestration once its capability replacement and transition boundary are verified. Retain old ontology/e2e code only where a currently active consumer still imports it; pre-refactor ontology-history support and migration are not prerequisites for the new Core-based flow. This does not authorize deleting the original checkout or data, or dropping new refactor-era snapshot/audit history.

Keep the backend slice in the existing refactor PR with logical commits. Inbox integration may deliberately change legacy user-space and payloads; coordinate the switch with Patrick for identified current frontend consumers and document how unfinished current work remains readable or recoverable. Do not make migration of pre-refactor ontology history a prerequisite. Switch each consumer once and never run both generation engines for one user action. Record replacement, adapter retirement and rollback boundaries. Useful components should be reused; no wholesale frontend redesign is required.

## Decisions and external dependencies

C8's lease-free choice is conditional on enforced singleton deployment. A second server worker requires claims with expiry/renewal and distributed capacity control before rollout.

Johannes and the historians evaluate whether the delivered result is good enough for this first user-facing rollout. That product review is distinct from the minimum one-owner review and acceptance of an individual thread. A backend test pass or an agreed frontend issue alone does not satisfy the integrated rollout gate.

## Architecture alignment (2026-09-24)

Keep one durable queue, bounded executor and usage/cancellation policy for configured tasks. New corpus import or mapping capabilities must not duplicate the provider worker or pretend a deterministic step is an annotation run.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
