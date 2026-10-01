# Workpackage24: Real project setup and ResearchSpace integration

## Purpose

Prove operator setup and ResearchSpace integration for a real second project using the same installation and contracts. Project isolation, permissions and deployment limitations stay visible.

## Dependencies

[WP16](Workpackage16.md), [WP22](Workpackage22.md), [WP23](Workpackage23.md)

[Methodological purpose and acceptance](refactor_plan.md#methodological-purpose-and-acceptance); [0. Goals and non-goals](refactor_plan.md#0-goals-and-non-goals); [3.2 Project configuration](refactor_plan.md#32-project-configuration); [4.3 Export to triple stores and ResearchSpace](refactor_plan.md#43-export-to-triple-stores-and-researchspace).

Code owners and verification: [projects/context.py](../src/datamodel_workflow/projects/context.py), [routes/core_preview.py](../src/datamodel_workflow/routes/core_preview.py), [export](../src/datamodel_workflow/export).

## Acceptance criteria

- **W24-AC1:** A representative user configures the second project, opens source documents, completes a thread and follows an exported entity link to ResearchSpace.
- **W24-AC2:** Switching projects never exposes another project's draft/configuration accidentally; broken links and unavailable stores show recoverable errors.
- **W24-AC3:** Connection checks explain missing permissions/configuration without revealing secrets.
- **W24-AC4:** If shared login is implemented, login/logout/session expiry work across the actual identity-provider deployment; otherwise the limitation is explicitly documented.

Configure project/corpus, datastore and ResearchSpace links without a second application or customer-specific framework. Test representative users, cross-project access and unavailable stores. Personal keys depend on WP17 only when selected; shared-login integration is conditional on the actual deployment, otherwise document its limitation. Johannes supplies real project material and permissions.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
