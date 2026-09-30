# Workpackage14: Follow-ups, procedural compaction and provider sessions

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): procedural context snapshots and continuation implemented; provider-session
reuse and measured savings remain pending. Reviewed 2026-09-24. See the
[delivered boundary and session evidence](#verified-gta-session-capability-2026-09-24).
Owner: DMW threads owner, GTA session owner and frontend owner.
Original plan mapping: **conversation slice of WP8; GTA-14**. Workpackage numbers intentionally differ from the draft's WP numbers.

Users continue work without losing decisions; provider sessions lower cost while the stored transcript remains sufficient for correctness.

Basic readable message history and correction → new draft are now explicitly part
of WP9a/11/13's first Mode A delivery. This package extends that same implementation
with compaction, cross-thread carry-forward and session optimization; it must not
delay basic [methodological iteration](refactor_plan.md#methodological-purpose-and-acceptance).

## Dependencies and plan references

Prerequisites: [Workpackage3](Workpackage3.md), [Workpackage5](Workpackage5.md), [Workpackage11](Workpackage11.md), [Workpackage13](Workpackage13.md).
Relevant findings: **R7, R8, R9** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [5.1 GTA](refactor_plan.md#51-gta)
- [6.1 One recipe](refactor_plan.md#61-one-recipe)
- [9.1 Threads, documents and conversations](refactor_plan.md#91-threads-documents-and-conversations)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [chat_api.py](../../GTA/src/gta/ChatAPI/chat_api.py) — Session contract evolves upstream.
- [assistant_api.py](../../GTA/src/gta/AssistantAPI/assistant_api.py) — Existing provider-side assistant behavior.
- [run_result.py](../../GTA/src/gta/AssistantAPI/run_result.py) — Existing provider result model.
- [threads.py](../src/datamodel_workflow/routes/threads.py) — Current durable thread status and replayable event boundary; the former workflow event outbox is retired.
- [OntologyReviewDialog.tsx](../frontend/src/components/ontology/OntologyReviewDialog.tsx) — Follow-up/compaction controls.
- [AnnotationReviewDialog.tsx](../frontend/src/components/ner/AnnotationReviewDialog.tsx) — Annotation follow-up controls.
- [workflowTypes.ts](../frontend/src/types/workflowTypes.ts) — Workflow state projection.

## Implementation steps

1. Reuse WP11's follow-up operation: a new attempt and draft revision, with accepted artifacts immutable. Extend it for carry-forward and provider-session use; do not implement a second continuation path or reinterpret retries as new instructions.
2. Implement one pure carry-forward function for compaction and continue-in-new-thread: current draft, active user instructions, decisions, unresolved issues, intent and frozen references.
   Include effective intent, active CQ-to-design links/revisions, approved rules and
   unresolved expectations from [IntentCQWorkflow](IntentCQWorkflow.md). Preserve original
   source-item references and show intentionally dropped/superseded questions; compaction
   cannot turn pending comparisons into approved expectations.
3. Store an explicit compaction item and retain the audit transcript. Compaction changes the active conversation window, not the historical record; invalidate the previous provider session.
4. Add GTA-14 opaque session persistence keyed to connection/provider/model and the specific stage/conversation. Always supply the full active conversation to GTA.
5. Let GTA decide incremental send versus full replay on expired/invalid sessions. Never replay a failed call automatically after an ambiguous provider outcome without the defined retry policy.
6. Expose continuation and compaction hints through existing review components, including what will be carried forward and why compaction was suggested.

## Acceptance and verification

- **W14-AC1:** Follow-up changes the latest draft but cannot mutate a previously accepted revision.
- **W14-AC2:** Compaction and new-thread continuation carry the same required decisions, draft and unresolved issues; stale tool responses and previous reasoning do not re-enter context.
  Active intent/questions remain traceable and unassessed expectations remain unassessed.
- **W14-AC3:** Session expiry falls back to a full replay with equivalent mock outputs. Switching provider/connection/stage cannot reuse another session.
- **W14-AC4:** A provider with verified session support demonstrates reduced sent or billable uncached input, using its actual usage fields. Providers without sessions remain fully functional.

Add proposed tests/threads/test_thread_continuations.py and upstream GTA session tests; test UI continuation against mock and one credential-gated live provider.

## Scope, cleanup and rollout

Keep one carry-forward implementation. Defer model-written summaries unless procedural compaction demonstrably loses needed conversational information.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Session metrics vary by provider; report supported fields and unknown values instead of assuming all providers reduce total input tokens.

### Verified GTA session capability (2026-09-24)

Rechecked on 2026-09-30 against the exact tested GTA dependency
`bd8479c9613a925d1a890e9a9b362c06833c1bc6` (`.venv_test` distribution
`direct_url.json`). `CompletionRequest.session` and `CompletionResponse.session`
exist, but the installed OpenAI Responses and Gemini adapters neither read the
request session nor return a response session. They persist native response
fragments on assistant messages for full-transcript replay. Therefore opaque
cross-turn session reuse and the W14-AC3/4 savings/expiry claims remain gated on
an upstream GTA adapter implementation and tests. The workflow continues to
supply explicit context and makes no token-saving claim until supported usage
fields demonstrate one.

The shared executor's tool/correction loop is the first potential consumer.
A native cursor must remain bound to the complete message prefix, selected
connection and stage. A completed-stage checkpoint does not authorize reusing
that cursor for a newly rendered stage or follow-up. Add no session registry
before an actual GTA adapter supports this contract. Provider-side retention
must be explicit; uncertain failures cannot trigger a second model call.

The procedural path is verified by `tests/threads/test_thread_continuations.py` and
`tests/threads/test_thread_modelling_routes.py`: selected corrections remain active across
compaction and new-thread continuation, unselected notes remain pending, CQ links
remain unassessed, the owner/project/branch and frozen source references survive,
and a continuation reserved before an interruption resumes from its atomic
snapshot even when the source thread revision later changes. Existing accepted
drafts and review receipts remain in the append-only source audit.

## Architecture alignment (2026-09-24)

Carry-forward preserves explicit active research intent, decisions and exact source references. It does not grant broader corpus tools, silently select latest source revisions, or make provider session state the authority for pipeline configuration.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
