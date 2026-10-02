# Workpackage8: Versioned prompts and the functional annotation engine

## Purpose

Prepare exact versioned prompts and annotation inputs before provider work. Prompt authoring, output parsing and bounded feedback reuse the shared generation boundary.

## Dependencies

[WP3](Workpackage3.md), [WP4](Workpackage4.md), [WP6](Workpackage6.md), [WP7](Workpackage7.md)

[6.1 One recipe](refactor_plan.md#61-one-recipe); [6.2 Stages](refactor_plan.md#62-stages); [6.3 Prompts](refactor_plan.md#63-prompts); [13. Work packages](refactor_plan.md#13-work-packages).

Code owners and verification: [generation/prompts.py](../src/datamodel_workflow/generation/prompts.py), [annotation/parsing.py](../src/datamodel_workflow/annotation/parsing.py), [steps/kinds/annotate.py](../src/datamodel_workflow/steps/kinds/annotate.py), [tests/generation](../tests/generation).

## Acceptance criteria

- **W8-AC1:** Preview and execution preparation produce identical ordered messages for identical pinned inputs; preview invokes the provider zero times.
- **W8-AC2:** Editing a prompt later does not change reconstruction of a stored run. Personal saves cannot overwrite defaults.
- **W8-AC3:** Repeated mentions, overlapping spans, missing labels and supplementary Unicode characters have explicit, stable outcomes.
- **W8-AC4:** A malformed response enters feedback once according to policy; budget exhaustion produces a useful report, not an infinite loop or accepted result.

Named blocks and prompt revisions are immutable and hash-verified. Reject unknown markers and invalid schemas without executing user code. Record exact prepared messages and examples; preserve repeated/overlapping labels and exact spans, and expose malformed output after bounded feedback instead of silently dropping entities.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
