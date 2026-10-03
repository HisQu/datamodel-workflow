# Workpackage31: Consolidate competency questions throughout research

## Purpose

Consolidate questions at any research point without losing exact origins, alternatives or reasons. A saved decision selects a new proposed revision; it neither changes an old run nor approves a catalogue or release.

## Dependencies

[WP5](Workpackage5.md), [WP10](Workpackage10.md), [WP12](Workpackage12.md), [WP29](Workpackage29.md), [WP30](Workpackage30.md)

[14. Decisions](refactor_plan.md#14-decisions).

Code owners and verification: [threads/cq](../src/datamodel_workflow/threads/cq), [frontend/src/components/threads/CQDraftReview.tsx](../frontend/src/components/threads/CQDraftReview.tsx), [datamodel/validation/catalogue.py](../src/datamodel_workflow/datamodel/validation/catalogue.py).

## Acceptance criteria

- **W31-AC1:** In the fictional HYP-001 case, a historian compares 3.08, 3.01, S04, S06 and the proposed no-possession question, saves a reasoned keep/merge/defer decision, and sees each exact input and resulting revision on reopening. A split and a retained unresolved question remain legible without losing origins.
- **W31-AC2:** A changed-meaning result is unassessed until its query and expected answer receive explicit review; empty/false expected results are still representable. A later decision does not change an old prepared attempt, accepted draft, catalogue commit or release. A new attempt freezes the selected CQ revision and follows the same stage/validation path.
- **W31-AC3:** Stale revisions, duplicate retries and foreign owner/project references are handled deterministically. A personal discussion stays private unless deliberately included in an authorized team review or optional issue mirror; no automatic issue posting or message sending occurs.
- **W31-AC4:** If external capture is enabled, selected source IDs and result links survive capture/replay, missing historical fields are shown as unknown, and remote edits cannot mutate a frozen DMW run. Cross-project reads/contributions are rejected before live integration. A captured example answer or rating never becomes a reviewed regression or team approval.

Allow keep/reword/merge/split/defer/retire before generation, during review, before promotion or after an extraction exception. Preserve exact wording, scope, query, origin, author/time/reason, alternatives, disagreement and many-to-many source/result lineage. Select saved intent, exact CQ/plan artifacts, earlier decisions or pinned catalogue sources; no parallel CQ store or scheduler. A changed-meaning question carries prior query/expectation only as evidence and remains unassessed; wording-only retention needs explicit same-meaning review. Current proposed ABox answers, catalogue/base examples and accepted regression fixture answers require their own applicable review.

A mid-run decision cannot splice meaning into frozen inputs; a later explicit attempt selects the new revision and reruns dependent steps. Thread discussion stays private until deliberately selected for authorized team review/sharing; comments, ratings and individual interpretation never imply team agreement. Optional issue mirroring is opt-in, never automatic posting. CQ-Manager capture follows the manual decision path, retains actual UUID/source/snapshot/hash/time/project evidence, records missing historical facts as unknown and rejects cross-project access; remote edits cannot mutate frozen DMW work. Reuse WP10’s codec/comparator and WP12’s publication gates. A CQ decision or ontology class never silently extends the authored annotation-label policy.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
