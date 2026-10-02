# Workpackage5: Thread storage, draft identity and safe acceptance

## Purpose

Store append-only private discussions and exact draft/input revisions. Acceptance is an authorized, recoverable operation over one recorded result, not another generation.

## Dependencies

[WP2](Workpackage2.md), [WP4](Workpackage4.md)

[9.1 Threads, documents and conversations](refactor_plan.md#91-threads-documents-and-conversations); [9.2 Data model in MongoDB (D8)](refactor_plan.md#92-data-model-in-mongodb-d8); [3.4 Datamodel contracts: competency questions and shapes](refactor_plan.md#34-datamodel-contracts-competency-questions-and-shapes); [4.2 Provenance as part of the datamodel](refactor_plan.md#42-provenance-as-part-of-the-datamodel).

Code owners and verification: [threads/models.py](../src/datamodel_workflow/threads/models.py), [runtime/pipeline_acceptance.py](../src/datamodel_workflow/runtime/pipeline_acceptance.py), [tests/threads](../tests/threads).

## Acceptance criteria

- **W5-AC1:** Two threads for one document coexist; one thread can reference two documents. Neither draft appears in accepted-example queries.
- **W5-AC2:** Repeated accept requests produce one accepted revision and one logical acceptance. Two competing accepts cannot both replace the same prior revision.
- **W5-AC3:** Inject failure between each persistence step; retry/recovery leaves no half-linked accepted result and no false accepted status.
- **W5-AC4:** Wrong-owner/project access fails, including recovery paths. Existing accepted data remains visible after a draft is rejected or a run fails.

Do not store private drafts in the accepted-example index. Preserve exact input references, intent and operation receipts; retries recover acceptance writes without replaying billable generation. Visibility, acceptance and publication remain distinct.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
