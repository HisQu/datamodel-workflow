# Workpackage14: Follow-ups, procedural compaction and provider sessions

## Purpose

Continue discussions using the recorded transcript and immutable accepted work. Optional compaction and retained provider sessions reduce repeated context without changing research meaning or authority.

## Dependencies

[WP3](Workpackage3.md), [WP5](Workpackage5.md), [WP11](Workpackage11.md), [WP13](Workpackage13.md)

[Methodological purpose and acceptance](refactor_plan.md#methodological-purpose-and-acceptance); [5.1 GTA](refactor_plan.md#51-gta); [6.1 One recipe](refactor_plan.md#61-one-recipe); [9.1 Threads, documents and conversations](refactor_plan.md#91-threads-documents-and-conversations).

Code owners and verification: [routes/thread_continuation.py](../src/datamodel_workflow/routes/thread_continuation.py), [threads/prepared.py](../src/datamodel_workflow/threads/prepared.py), [tests/providers](../tests/providers).

## Acceptance criteria

- **W14-AC1:** Follow-up changes the latest draft but cannot mutate a previously accepted revision.
- **W14-AC2:** Compaction and new-thread continuation carry the same required decisions, draft and unresolved issues; stale tool responses and previous reasoning do not re-enter context.
  Active intent/questions remain traceable and unassessed expectations remain unassessed.
- **W14-AC3:** Session expiry falls back to a full replay with equivalent mock outputs. Switching provider/connection/stage cannot reuse another session.
- **W14-AC4:** A provider with verified session support demonstrates reduced sent or billable uncached input, using its actual usage fields. Providers without sessions remain fully functional.

Keep the full review transcript and exact stored artifacts even when provider context is compacted. Effective intent, active questions, approved rules and unresolved expectations survive compaction without promotion. Sessions are opaque and scoped to owner, connection and step; expiry falls back to recorded context. Measure actual usage where available, never invent savings or unlimited quota.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
