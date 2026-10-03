# Workpackage12: Contract-aware merge and atomic module publishing

## Purpose

Publish a checked owned-module candidate atomically, with its shapes, CQs and build evidence. One publisher owns Git mutation, expected-head conflicts, recovery and release references.

## Dependencies

[WP4](Workpackage4.md), [WP10](Workpackage10.md), [WP11](Workpackage11.md)

[Methodological purpose and acceptance](refactor_plan.md#methodological-purpose-and-acceptance); [3.3 Datamodel versions and imports](refactor_plan.md#33-datamodel-versions-and-imports); [3.4 Datamodel contracts: competency questions and shapes](refactor_plan.md#34-datamodel-contracts-competency-questions-and-shapes); [9.4 API and frontend contract](refactor_plan.md#94-api-and-frontend-contract); [14.1 Decided](refactor_plan.md#141-decided).

Code owners and verification: [datamodel/publish](../src/datamodel_workflow/datamodel/publish), [routes/ontology_publication.py](../src/datamodel_workflow/routes/ontology_publication.py), [datamodel/merge](../src/datamodel_workflow/datamodel/merge).

## Acceptance criteria

- **W12-AC1:** Failure after any GitHub/Mongo step is recoverable without a second logical release or tag pointing to a different commit.
- **W12-AC2:** Concurrent branch movement rejects the stale candidate; all released module contracts are from the exact same intended commit.
- **W12-AC3:** A dangling shape/CQ reference or failing reviewed regression blocks upload and merge-publish alike with named failures.
- **W12-AC4:** An imported-module edit fails, while an own-module release preserves imported hashes and is readable by viewer and generation.
- **W12-AC5:** An edit after validation invalidates the review acknowledgement; approval of an older draft cannot publish the new one.
- **W12-AC6:** Source/output tampering or a stale build receipt blocks publication. A valid
  optional-tool build leaves source/import bytes intact and has no branch/tag authority;
  the existing single publisher advances the exact checked candidate. CI success alone
  does not satisfy human review or authorize release.

Publish source modules, shapes and CQs in one Git tree/commit against an expected head; do not force-update branches or tags. Check final edited bytes and invalidate stale acknowledgements. Keep generated/reasoned outputs apart from editable sources. A build receipt binds input/policy/tool versions and actual output hashes; it cannot approve a domain change or publish itself. Imported hashes remain fixed.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
