# Workpackage21: Mode B batches, acceptance policy and measurable quality

## Purpose

Apply one reviewed recipe and release contract to frozen corpus membership through the shared worker and batch service. Make per-record outcomes, budgets, review, pilot quality and prospective dataset checks explicit.

## Dependencies

[WP9](Workpackage9.md), [WP13](Workpackage13.md), [WP20](Workpackage20.md)

[4. Two operating modes](refactor_plan.md#4-two-operating-modes); [4.1 Releasing a datamodel for extraction](refactor_plan.md#41-releasing-a-datamodel-for-extraction); [9.3 Lanes and worker (D9)](refactor_plan.md#93-lanes-and-worker-d9); [12. Cut candidates: do we need it?](refactor_plan.md#12-cut-candidates-do-we-need-it); [Methodological purpose and acceptance](refactor_plan.md#methodological-purpose-and-acceptance).

Code owners and verification: [pipeline/batch.py](../src/datamodel_workflow/pipeline/batch.py), [runtime/pipeline_acceptance.py](../src/datamodel_workflow/runtime/pipeline_acceptance.py), [datamodel/validation/datasets.py](../src/datamodel_workflow/datamodel/validation/datasets.py).

## Acceptance criteria

- **W21-AC1:** A 200-document mock/disposable-service batch produces a terminal accounting for all 200 inputs, respecting configured concurrency and budgets.
- **W21-AC2:** Real reviewed pilot output meets the agreed sample threshold; validation success alone is not counted as semantic accuracy.
- **W21-AC3:** Unchecked auto-accept leaves all drafts for review; checked auto-accept still rejects every result that fails its approved acceptance policy.
- **W21-AC4:** Retry and browser reconnect do not duplicate accepted records. Older-version artifacts remain accessible after a new release.
- **W21-AC5:** Corpus-level CQ results distinguish expected absence, changed answers and errors with traceable document membership.
- **W21-AC6:** A reviewed pilot against an unapproved candidate remains draft-only,
  records the exact inputs and human judgment, and its outputs cannot be automatically
  accepted or exported. Only separate WP20 release approval authorizes normal
  released execution; it consumes the pilot evidence without a second engine.
- **W21-AC7:** A reviewer sends an ambiguous source case back to Mode A, revises
  the interpretation under the [shared rubric](refactor_plan.md#methodological-purpose-and-acceptance),
  and can trace that proposal to the extraction evidence. Earlier release contracts
  and accepted graphs remain unchanged; adoption requires a new release decision.
- **W21-AC8:** Records that pass separately but violate a declared cross-record
  SHACL constraint fail integration together. Changed destination/reference data
  invalidates the check; failed or unavailable required checks cannot be accepted
  or exported. A pilot can exercise this against a local dataset with no external store.

Freeze batch membership and link every child attempt/accounting outcome to its ordinary recipe run. Optional auto-accept requires explicit reviewed policy and all required checks; exploratory pilots remain drafts. A real pilot measures semantic quality, not just syntax/conformance. SHACL covers prospective cross-record data, and unavailable required reference data blocks acceptance/export. Exceptions return to an ordinary modelling thread with exact release, source, result and reason; old release contracts stay fixed.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
