# Workpackage5: Thread storage, draft identity and safe acceptance

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): thread repository and recoverable acceptance implemented on the refactor
branch, 2026-09-23; tested against disposable local Mongo. Workflow/UI adoption
remains WP8/9. See [storage and recovery](workpackage5/StorageAndRecovery.md).
Owner: DMW backend; MongoDBAPI for repository primitives.
Original plan mapping: **storage/acceptance slice of WP8; early acceptance contract for WP3**. Workpackage numbers intentionally differ from the draft's WP numbers.

Drafts are isolated from accepted domain results. For work needing human review, one owner can review, edit and accept their own thread; revision checks also protect that owner using two tabs or retrying a request. They do not imply collaborative editing or multiple approval levels. D4's separate opt-in, validated batch auto-accept decision remains in force. No provider calls or worker orchestration belong in this package. Daniel's accepted six-module Core commit is the starting datamodel baseline for new work; supporting or migrating pre-refactor ontology history is not a prerequisite. New refactor-era snapshots and audit remain durable.

## Dependencies and plan references

Prerequisites: [Workpackage2](Workpackage2.md), [Workpackage4](Workpackage4.md).
Relevant findings: **R3, R6, R8** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [9.1 Threads, documents and conversations](refactor_plan.md#91-threads-documents-and-conversations)
- [9.2 Data model in MongoDB (D8)](refactor_plan.md#92-data-model-in-mongodb-d8)
- [3.4 Datamodel contracts: competency questions and shapes](refactor_plan.md#34-datamodel-contracts-competency-questions-and-shapes)
- [4.2 Provenance as part of the datamodel](refactor_plan.md#42-provenance-as-part-of-the-datamodel)

## Code and test entry points

Links identify implemented contracts and retained legacy consumers. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [thread models](../src/datamodel_workflow/threads/models.py), [repository](../src/datamodel_workflow/threads/repository.py), [acceptance service](../src/datamodel_workflow/threads/acceptance/service.py) — The scoped storage and recovery boundary.
- [thread tests](../tests/threads/test_thread_repository.py), [acceptance tests](../tests/threads/test_acceptance.py) — Lifecycle, concurrency, fault injection and exact accepted-example selection.

- [branch_storage.py](../src/datamodel_workflow/branch_storage.py) — Existing domain repositories and branch import.
- [collection_scopes.py](../../MongoDBAPI/src/MongoDBAPI/collection_scopes.py#L232) — Unique document/version indexes.
- [annotated.py](../../MongoDBAPI/src/MongoDBAPI/annotated.py) — Annotation storage shape.
- [ontologies.py](../../MongoDBAPI/src/MongoDBAPI/ontologies.py) — Ontology storage shape.
- [ner.py](../src/datamodel_workflow/routes/ner.py#L913) — Existing annotation acceptance.
- [ontology.py](../src/datamodel_workflow/routes/ontology.py#L2460) — Existing ontology acceptance.
- [generation_placeholders.py](../src/datamodel_workflow/generation_placeholders.py) — Draft/lock representation to replace.
- [progress_sessions.py](../src/datamodel_workflow/progress_sessions.py) — Owner-filter fallback must not be copied.
- [test_branch_storage.py](../tests/application/test_branch_storage.py) — Branch storage tests.
- [test_ner_copy_draft.py](../tests/generation/test_ner_copy_draft.py) — Copy semantics to preserve.

## Implementation steps

1. Create proposed threads/models.py, repository.py and acceptance.py. Define thread_id, attempt_id, item_id, sequence, draft revision, run context and accepted-result revision. Freeze document text/snapshot/prompt references per attempt.
   Also freeze references to the effective intent and applicable CQ/shape artifact revisions.
   Preserve the original user message and follow-ups as thread items; revisions reference
   these items rather than duplicating intent text in a separate store. See [IntentCQWorkflow](IntentCQWorkflow.md).
2. Implement the plan's status transitions in one pure transition function. Cancellation should be an explicit terminal outcome/reason; do not let a late completion resurrect it. Separate stage review from final task acceptance.
3. Use atomic compare-and-set for state/revision updates and a unique (thread_id, sequence) index. Persist append-only audit items with an ordering/recovery protocol; never rely on two unrelated writes being atomic.
4. Implement an idempotent acceptance command keyed by draft revision and operation ID. Require the expected prior accepted revision before replacement; return a conflict and diff when stale.
5. Use a small persisted acceptance operation with deterministic recovery, tested on standalone Mongo. The new accepted projection and audit recover together. WP9 must connect the retained annotation/ontology consumers to this projection before enabling new thread acceptance in the UI; do not add a second uncoordinated domain write. No new distributed workflow framework.
6. Provide accepted-only queries scoped by project, branch, task, snapshot and text revision. Historical generated results are excluded under D3; user-authored CQ text remains available.
7. For an explicitly retained current-frontend adapter, legacy document/version review may resolve a single eligible draft; multiple matches return an actionable conflict. New calls use explicit thread and draft identity. Never choose the newest draft silently.

## Acceptance and verification

- **W5-AC1:** Two threads for one document coexist; one thread can reference two documents. Neither draft appears in accepted-example queries.
- **W5-AC2:** Repeated accept requests produce one accepted revision and one logical acceptance. Two competing accepts cannot both replace the same prior revision.
- **W5-AC3:** Inject failure between each persistence step; retry/recovery leaves no half-linked accepted result and no false accepted status.
- **W5-AC4:** Wrong-owner/project access fails, including recovery paths. Existing accepted data remains visible after a draft is rejected or a run fails.

Use proposed tests/threads/test_thread_repository.py and tests/threads/test_acceptance.py with disposable Mongo integration for atomicity; fakes alone are insufficient for concurrency claims.

## Scope, cleanup and rollout

Keep old domain uniqueness constraints while an active legacy consumer still writes there. Delete placeholder writes when their consumer switches; do not migrate old generated results or require support for pre-refactor ontology history before new-thread use. Preserve the original checkout and its data; this package authorizes no purge. Retain new refactor-era snapshots, drafts and acceptance audit.

Keep this slice with WP4 in the existing refactor PR, using logical commits and one shared acceptance guide. Retain temporary API compatibility only for explicitly identified current frontend consumers until each switches; never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

The local verification uses standalone Mongo at port 27027 and an isolated generated database for each integration run. It drops only that generated test database. Recovery uses Mongo compare-and-set and a persisted operation, without requiring replica-set transactions. This finishes an interrupted acceptance write; it never automatically reruns paid generation. New contracts remain backend-only; production mutations are enabled through the workflow slices.

## Architecture alignment (2026-09-24)

Thread documents remain exact project/corpus/revision references. Source correction adds a revision rather than rewriting audit or rebinding an accepted draft; corpus editing uses WP26, not a duplicate thread store.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
