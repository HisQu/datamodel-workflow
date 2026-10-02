# Workpackage6: One accepted-example retrieval service

## Purpose

Retrieve eligible accepted examples through one ranking service and format them for the selected step. Embedding owns vector/index operations; DMW owns eligibility and exact source/output references.

## Dependencies

[WP3](Workpackage3.md), [WP5](Workpackage5.md)

[5.2 Embedding](refactor_plan.md#52-embedding); [6.1 One recipe](refactor_plan.md#61-one-recipe); [6.3 Prompts](refactor_plan.md#63-prompts); [7.3 Relevance ranking](refactor_plan.md#73-relevance-ranking).

Code owners and verification: [knowledge/examples.py](../src/datamodel_workflow/knowledge/examples.py), [runtime/example_index.py](../src/datamodel_workflow/runtime/example_index.py), [tests/generation/test_example_index.py](../tests/generation/test_example_index.py).

## Acceptance criteria

- **W6-AC1:** Index loading occurs once per process/revision. Searching never calls Mongo inside Embedding.
- **W6-AC2:** Rejected, unreviewed, other-branch, other-project and wrong-snapshot candidates never enter examples, even if they are the nearest vectors.
- **W6-AC3:** Zero accepted examples and missing query vectors still allow generation with a recorded reason.
- **W6-AC4:** Annotation and modelling given the same eligible candidates use the same ranker, with deterministic tie ordering.

Rank whole documents once, preserving exact eligible segment/output provenance and deterministic ties. Freeze model, preprocessing, dimension, source-text and index-manifest identities. Exclude the current input, superseded results and wrong project/branch/step outputs; zero examples is a normal outcome. The offline index producer accepts explicit source data and an existing local model, without paid calls. Neutral vector identity follows WP23/EMB-5.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
