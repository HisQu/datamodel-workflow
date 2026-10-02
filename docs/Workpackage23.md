# Workpackage23: Neutral storage and API names without workflow changes

## Purpose

Use neutral storage, API and vector identities without changing workflow meaning. Keep RG naming and conversions at the RG adapter and migrate active consumers together.

## Dependencies

[WP16](Workpackage16.md), [WP20](Workpackage20.md)

[3. Platform model](refactor_plan.md#3-platform-model); [5.2 Embedding](refactor_plan.md#52-embedding); [9.4 API and frontend contract](refactor_plan.md#94-api-and-frontend-contract).

Code owners and verification: [corpus](../src/datamodel_workflow/corpus), [routes/regests.py](../src/datamodel_workflow/routes/regests.py), [knowledge/examples.py](../src/datamodel_workflow/knowledge/examples.py), [runtime/example_index.py](../src/datamodel_workflow/runtime/example_index.py).

## Acceptance criteria

- **W23-AC1:** RG and the second-domain corpus run the same supported annotation/modelling tests with neutral IDs, including nonnumeric document IDs. Add extraction parity once that executor is available; until then record that part as pending rather than requiring release approval for naming work.
- **W23-AC2:** Migration interruption/retry preserves counts, source/CQ content, references and accepted-result hashes without duplicate records.
- **W23-AC3:** Old and neutral endpoints produce equivalent results for supported legacy calls; branch/project isolation and acceptance revision checks persist.
- **W23-AC4:** Embedding queries use the explicit segment mapping and do not infer document identity from string prefixes.

Represent document and segment identities explicitly; vector IDs are opaque and cannot encode numeric RG assumptions. Move conversions to the RG adapter and preserve exact references/content during migration. Remove compatibility after active callers migrate rather than keeping permanent aliases. Coordinating identity work with WP20 does not wait for final ontology approval.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
