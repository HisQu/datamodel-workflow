# Workpackage13: Inbox capability contracts and coordinated frontend integration

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): bounded thread inbox integration implemented on the refactor branch,
2026-09-25: modelling conversation/review, durable annotation batches,
continuation controls and WP12 contract review/publication UI. Remaining legacy
consumer migration, real configuration and integrated staging acceptance are open;
the browser Batch entry now uses the shared thread panel;
see the [implementation record](workpackage13/Implementation.md). Patrick retains
ownership of the final interface direction.
Individual record Generate now opens the existing annotation thread composer;
the [bounded browser trial](archive/RefactorLocalAcceptance-2026-09-30.md#individual-record-annotation-generate-in-threads)
accepted one draft and rediscovered it from the record after reload. The direct
NER generation/progress UI and endpoint pair are retired; historical annotation
copy/review remains available. This does not close integrated staging acceptance.
The individual ontology record's Generate action now enters the source-prefilled
datamodel thread composer instead of its direct popup. A maintained-browser
plan/model draft was reviewed and rediscovered from the record with two scripted
replies. A final zero-provider bookmark/Back/Forward probe passed; [the evidence
and fixture limits](archive/RefactorLocalAcceptance-2026-09-30.md#individual-record-ontology-generate-in-threads)
are recorded separately. Full OPA parity remains open; historical ontology
review/edit/merge stays available as a transitional interaction.
The final [WP30 Pipelines tab](Workpackage30.md) will supersede the browser Batch
entry and panel, reusing this scheduling and per-attempt review infrastructure.
Its flow viewer/editor is deferred until the immediate workpackages are complete.
Owner: DMW API owner for backend capabilities/contracts; Patrick independently owns frontend delivery, coordinated with the document-search owner.
Original plan mapping: **WP9; remaining WP8 API integration**. Workpackage numbers intentionally differ from the draft's WP numbers.

Generation, review and batch capabilities use the thread engine end to end. The backend provides the contracts for an inbox-style agentic workflow; Patrick owns how the frontend exposes them. Existing components should be reused where useful, without a requirement for wholesale redesign. Intentional user-space and payload changes are allowed, with a coordinated transition that protects unfinished work.

**2026-09-24 alignment:** reuse and refine the authorized [WP9a baseline](Workpackage9a.md).
The inbox serves [source-led model design and extraction](refactor_plan.md#methodological-purpose-and-acceptance),
not a generic task dashboard. The existing source/model work area stays intact.

## Dependencies and plan references

Prerequisites: [Workpackage9](Workpackage9.md), [Workpackage11](Workpackage11.md), [Workpackage12](Workpackage12.md).
These are full integration gates. Readable history/discovery proceeds from WP9a
now; the minimum modelling conversation, correction and bundle review are delivered
alongside WP11, without waiting for WP12 publishing or WP14 session optimization.
Relevant findings: **R3, R8, R14** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

The [interface inventory](workpackage1/InterfaceInventory.md) records essential capabilities, temporary adapters, deliberate inbox changes and unused-interface evidence. Compatibility is a selected transition strategy, not a permanent requirement for every legacy interaction.

- [3.5 Boundaries with parallel work](refactor_plan.md#35-boundaries-with-parallel-work)
- [9.1 Threads, documents and conversations](refactor_plan.md#91-threads-documents-and-conversations)
- [9.4 API and frontend contract](refactor_plan.md#94-api-and-frontend-contract)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [ontology.py](../src/datamodel_workflow/routes/ontology.py) — Legacy modelling and merge adapters.
- [e2e.py](../src/datamodel_workflow/routes/e2e.py) — Synchronous ontology/annotation diagnostics for the CLI.
- [ner.py](../src/datamodel_workflow/routes/ner.py) — Annotation adapters.
- [e2e_batch_runner.py](../src/datamodel_workflow/e2e_batch_runner.py) — CLI consumer.
- [Drawer.tsx](../frontend/src/components/Drawer.tsx) — Existing left panel.
- [RegestList.tsx](../frontend/src/components/drawer/RegestList.tsx) — Document view owned with search work.
- [OntologyReviewDialog.tsx](../frontend/src/components/ontology/OntologyReviewDialog.tsx) — Modelling review UX.
- [AnnotationReviewDialog.tsx](../frontend/src/components/ner/AnnotationReviewDialog.tsx) — Historical annotation review UX; new annotation drafts and accepted results live in record threads.
- [RecordWorkspace.tsx](../frontend/src/components/RecordWorkspace.tsx) and [ThreadComposer.tsx](../frontend/src/components/threads/ThreadComposer.tsx) — Verified individual record-to-annotation-thread entry.
- [ThreadBatchPanel.tsx](../frontend/src/components/threads/ThreadBatchPanel.tsx) — Browser annotation batches in the shared inbox.
- [thread_batches.py](../src/datamodel_workflow/routes/thread_batches.py) — Durable batch start, status and retry routes.
- [CQ.tsx](../frontend/src/components/CQ.tsx) — Read-only saved record questions; modelling intent belongs to the thread composer.
- [useThreadEvents.ts](../frontend/src/threads/useThreadEvents.ts) — Current thread event/status transport; the old workflow SSE client is retired.

## Implementation steps

1. Complete the inventory dispositions and map retained generation, preview, review, edit, accept, reject, delete, copy and e2e capabilities to thread application services. Route handlers must not call other route handlers. Record each intentional replacement or retirement rather than assuming all legacy endpoints remain.
2. Carry thread_id and draft revision in new API contracts. Retain old payloads only where useful and unambiguous for the agreed transition; reject ambiguous legacy review. Supply accepted-result replacement diffs and explicit confirmation semantics. Patrick owns the corresponding frontend state and interactions.
3. Supply durable backend batch scheduling, start/status/results and server-capped concurrency policy. The browser Batch entry uses the shared inbox panel for annotation batches. The separate CLI still runs synchronous ontology/annotation diagnostics; migrate it only when an equivalent contract exists.
4. Supply contracts for document/thread views, required modelling intent, contract diffs/results and thread-specific review navigation. Patrick owns the UI implementation using suitable existing components; coordinate document listing/search capabilities with their owner.
   Accept the initial request as natural-language intent without requiring pre-authored
   questions, SPARQL or shapes. Return generated CQs, links to the intent, candidate design
   coverage, revision diffs and unassessed expectations through the same draft contract.
   Patrick determines presentation; backend must support this [intent-led flow](IntentCQWorkflow.md).
   Start from WP9a's source-left/work-center/thread-right layout and its explicit
   readability correction. Show real persisted conversation, concise content
   previews and scope-correct search; expand technical activity on demand. Reuse
   existing source, annotation and ontology editors for artifact work. Messages
   reference draft/check revisions instead of copying them into a second state.
5. Retain durable thread status and replayable events for new work. The old dual polling/SSE browser runner and its direct-generation caller are retired; historical record review and synchronous CLI diagnostics have separate contracts.
6. Record the direct-generation context-mode and test-model retirement as a changed interface, without claiming equivalent old dialog behavior. Current recipe preparation and test provider have their own pinned input and review semantics.
7. Deliver concrete capability descriptions with exact payloads, empty/error states, migration behavior for unfinished work and acceptance scenarios. Track frontend delivery separately in the implementation record. A backend handoff can complete before that delivery; filing an issue alone does not satisfy integrated rollout acceptance.

## Acceptance and verification

- **W13-AC1:** The delivered inbox experience completes generate → review/edit → accept/reject, copy annotation, merge prepare/publish, viewer, branch import and a small batch on two branches, using the agreed capability contracts.
- **W13-AC2:** Two same-document threads are reviewable independently through the delivered frontend interaction; old ambiguous requests do not read or accept the wrong draft.
- **W13-AC3:** Closing/reloading the browser does not stop a batch; reconnect renders stored results with no duplicate submission.
- **W13-AC4:** An empty modelling intent receives useful guidance; a meaningful plain-language
  request can start with an empty CQ catalogue. Proposed questions and unassessed answers
  are distinguishable from reviewed contracts. Annotation-only generation remains usable.
- **W13-AC5:** New statuses and contract failures have visible next actions; no new UI view requires direct knowledge of worker/storage implementation.
- **W13-AC6:** The [shared two-source design scenario](refactor_plan.md#methodological-purpose-and-acceptance)
  is usable in the delivered interface: original request, real replies, a correction,
  cited passages and candidate question/model/shape revisions remain findable after
  reload. Source navigation does not lose the conversation or unsaved input. Draft
  acceptance, reviewed catalogue promotion and extraction release are distinguishable.

**Backend completion:** capability contracts and HTTP tests cover the backend behavior behind W13-AC1–AC6, including scope, draft revision, terminal results, migration and intentional breaking changes. The handoff and inventory dispositions are complete. This gate does not transfer frontend ownership or require backend authors to implement UI changes.

**Integrated rollout:** W13-AC1–AC6 must work in the delivered frontend and be approved by both Johannes and the historians. Run frontend test/build/maintainability scripts and documented browser acceptance on staging with Patrick's delivery. Add browser automation using established project tooling if available; record manual evidence otherwise. Track backend-complete and integration-pending separately until this gate passes.

## Scope, cleanup and rollout

The browser now uses server scheduling through the shared inbox panel; its old batch orchestration and three asynchronous e2e routes have been retired. The synchronous e2e route and CLI remain for ontology/annotation diagnostics. Other backend adapters are removed when their agreed migration or intentional retirement conditions are met; a legacy consumer's mere existence does not imply perpetual compatibility. Reuse useful frontend components; no wholesale rewrite is required.

Land bounded backend steps in reviewable PRs and coordinate the user-facing switch with Patrick. Document how drafts, queued/running work and accepted results remain accessible or migrate when legacy user-space changes. Switch each consumer once, never run both generation engines for one user action, and record replacement, retirement and rollback boundaries. Frontend delivery may proceed independently, but production cutover waits for the integrated gate.

## Decisions and external dependencies

Patrick independently owns frontend implementation and coordinates the API handoff; his agreement is not proof of delivery. Phase A cutover requires the intended user experience to work and the result to be approved by Johannes and the historians. Backend completion can be recorded while that integration and acceptance remain pending.

## Architecture alignment (2026-09-24)

The existing work area and inbox must support configured corpus labels and tasks. WP29 owns pipeline/prompt/skill editing and WP26 the source correction UI. Reuse viewers/forms and one event/audit path instead of new corpus-specific screens.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
