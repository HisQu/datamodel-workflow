# Workpackage15: Safe cut-over and verified deletion

## Purpose

Remove replaced NER/OPA/haiu execution stacks and obsolete paths after retained consumers have migrated. Preserve current artifacts and independently verify the end-to-end workflow and rollback boundary.

## Dependencies

[WP6](Workpackage6.md), [WP7](Workpackage7.md), [WP8](Workpackage8.md), [WP9](Workpackage9.md), [WP10](Workpackage10.md), [WP11](Workpackage11.md), [WP12](Workpackage12.md), [WP13](Workpackage13.md), [WP14](Workpackage14.md)

[11. What gets deleted](refactor_plan.md#11-what-gets-deleted); [12. Cut candidates: do we need it?](refactor_plan.md#12-cut-candidates-do-we-need-it); [13. Work packages](refactor_plan.md#13-work-packages); [Methodological purpose and acceptance](refactor_plan.md#methodological-purpose-and-acceptance).

Code owners and verification: [pyproject.toml](../pyproject.toml), [docker-compose.yml](../docker-compose.yml), [tests/tooling](../tests/tooling), [scripts/README.md](../scripts/README.md).

## Acceptance criteria

- **W15-AC1:** A clean install and API/worker startup succeed without OPA/NER/haiu/LightRAG; source/import/dependency searches confirm their removal.
- **W15-AC2:** All retained endpoint contracts and backend tests pass, including explicit tests for intended replacement behavior. Test empty-cache and fresh-worker startup as well as warm paths. Frontend build/tests pass as part of the separate integrated rollout gate.
- **W15-AC3:** The delivered inbox experience completes the staging acceptance matrix on the final backend, and both Johannes and the historians approve the result. Legacy interactions may change deliberately; useful existing components are reused without requiring a wholesale frontend redesign.
- **W15-AC4:** Before/after source and dependency counts use the same measurement method; reductions do not replace correctness gates.
- **W15-AC5:** A deployment rollback rehearsal preserves new drafts/accepted results; older code is not allowed to write incompatible new-format storage.
- **W15-AC6:** The Mode A portion of the [methodological acceptance scenario](refactor_plan.md#methodological-purpose-and-acceptance)
  passes through the actual interface, including source evidence and a correction
  that revises questions and design. Annotation-only tests or saved discussion notes
  cannot substitute for it. Extraction readiness remains a separately reported gate.

Delete superseded dependencies, mounts, wrappers and compatibility readers with their migrated callers/tests. Deprecated local formats are not restored. Preserve retained frontend endpoints and current artifacts; prevent old writers from corrupting new data. Final staging, quality/cost comparison and rollback checks remain distinct from a clean install or scripted trial.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
