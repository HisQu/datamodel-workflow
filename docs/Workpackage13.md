# Workpackage13: Inbox capability contracts and coordinated frontend integration

## Purpose

Give Patrick the backend contracts needed to integrate generation, correction, review, branches and publication with the retained frontend. Johannes and Patrick own the real interface design and human acceptance.

## Dependencies

[WP9](Workpackage9.md), [WP9a](Workpackage9a.md), [WP11](Workpackage11.md), [WP12](Workpackage12.md)

[Methodological purpose and acceptance](refactor_plan.md#methodological-purpose-and-acceptance); [3.5 Boundaries with parallel work](refactor_plan.md#35-boundaries-with-parallel-work); [9.1 Threads, documents and conversations](refactor_plan.md#91-threads-documents-and-conversations); [9.4 API and frontend contract](refactor_plan.md#94-api-and-frontend-contract).

Code owners and verification: [routes](../src/datamodel_workflow/routes), [frontend/src/components/threads](../frontend/src/components/threads), [frontend/src/navigation/appViews.ts](../frontend/src/navigation/appViews.ts).

## Acceptance criteria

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

Retain source, ontology, split, branch, Turtle and merge interactions until their callers migrate. Readable conversation and correction can ship before publication/release. Software checks prove contracts and isolation; the complete two-branch historian journey, meaningful intent and interface acceptance require the named reviewers. No new frontend design is implied by backend completion.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
