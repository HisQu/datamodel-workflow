# Workpackage16: Complete project configuration and prove a second domain

## Purpose

Configure complete projects over shared corpus, datamodel, recipe and service contracts. Prove a second domain without an RG-specific engine or a customer-specific framework.

## Dependencies

[WP2](Workpackage2.md), [WP15](Workpackage15.md)

[Methodological purpose and acceptance](refactor_plan.md#methodological-purpose-and-acceptance); [3.1 Concepts](refactor_plan.md#31-concepts); [3.2 Project configuration](refactor_plan.md#32-project-configuration); [3.5 Boundaries with parallel work](refactor_plan.md#35-boundaries-with-parallel-work).

Code owners and verification: [projects](../src/datamodel_workflow/projects), [project settings persistence](../src/datamodel_workflow/runtime/project_settings.py), [project administration API](../src/datamodel_workflow/routes/project_settings.py), [corpus](../src/datamodel_workflow/corpus), [project contract tests](../tests/projects), [managed run tests](../tests/pipeline/test_project_configuration.py).

## Acceptance criteria

- **W16-AC1:** The second fixture project runs end to end without RG-specific conditionals in generation, knowledge, contracts or threads.
- **W16-AC2:** Invalid corpus adapters, project grants, namespaces and source paths fail on project configuration save; WP29 validates cycles, stage bindings and tool grants when a pipeline is saved or run.
- **W16-AC3:** Changing config cannot alter replay of an existing run. Same document IDs across projects remain isolated.
- **W16-AC4:** Both RG legacy UI and the second project's API flow retain their respective reference/segment semantics.
- **W16-AC5:** Project admins can list registered users and assign project roles or explicit task permissions through the backend contract. Saves retain actor, reason and immutable revisions; concurrent changes cannot remove the last admin. Task permissions are enforced, site activation/global privileges remain separate, and private threads remain owner-bound. The frontend supplies the settings/user-management panel.

Use an annual-report/non-RG fixture with different IDs, segmentation, metadata and no annotation requirement, including corrected OCR. Configuration selects data, modules, recipes, rights and grants; do not add per-corpus execution. Source corrections/imports belong to WP26/27. A minimal second-project slice can proceed alongside WP12–15; final cutover still follows WP15.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
