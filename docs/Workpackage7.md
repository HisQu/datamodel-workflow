# Workpackage7: Knowledge index and measured context ranking

## Purpose

Build a bounded knowledge index and measure ranked context against the full-context baseline. Ranking improves context selection without claiming domain quality from synthetic tests.

## Dependencies

[WP1](Workpackage1.md), [WP4](Workpackage4.md), [WP6](Workpackage6.md)

[7.2 Knowledge configuration per datamodel](refactor_plan.md#72-knowledge-configuration-per-datamodel); [7.3 Relevance ranking](refactor_plan.md#73-relevance-ranking); [7.4 Short descriptions](refactor_plan.md#74-short-descriptions); [7.6 Evaluation](refactor_plan.md#76-evaluation); [14.2 Open](refactor_plan.md#142-open).

Code owners and verification: [knowledge](../src/datamodel_workflow/knowledge), [scripts/evaluate_generation.py](../scripts/evaluate_generation.py), [tests/knowledge](../tests/knowledge).

## Acceptance criteria

- **W7-AC1:** Gold recall/nDCG and rendered size are reproducible from fixture hashes; unknown properties or label changes are handled by config.
- **W7-AC2:** Cycles and dense neighbourhoods terminate; adding a high-degree imported vocabulary does not accidentally consume the whole context budget.
- **W7-AC3:** Changing a related term label or ranking configuration invalidates affected output. Empty accepted data does not break ranking.
- **W7-AC4:** Cutoffs are approved only after the benchmark and reviewer inspection. Do not claim final quality equivalence before Workpackage11's held-out model comparison.

Use configuration rather than RG role assumptions; bound traversal, cycles, dense imports and rendered token size. Cache identities include source, selected examples and ranking configuration. Do not enable a ranked default until reviewed held-out quality supports it; retain the full-context comparison.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
