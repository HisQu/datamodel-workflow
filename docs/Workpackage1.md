# Workpackage1: Baseline, compatibility inventory and evaluation fixtures

## Purpose

Establish the retained API/consumer baseline and reproducible evaluation fixtures before changing execution. Record what is retained, replaced or deleted; engineering checks and historian assessment remain separate.

## Dependencies

No preceding workpackage.

[1. Current state](refactor_plan.md#1-current-state); [7.6 Evaluation](refactor_plan.md#76-evaluation); [9.4 API and frontend contract](refactor_plan.md#94-api-and-frontend-contract); [13. Work packages](refactor_plan.md#13-work-packages); [Methodological purpose and acceptance](refactor_plan.md#methodological-purpose-and-acceptance).

Code owners and verification: [tests/tooling](../tests/tooling), [tests/generation](../tests/generation), [scripts/evaluate_generation.py](../scripts/evaluate_generation.py).

## Acceptance criteria

- **W1-AC1:** A clean environment runs the selected deterministic tests without provider keys or Mongo/GitHub access. Deliberately changing an endpoint alias, terminal result shape or branch identity fails a contract test.
- **W1-AC2:** Every registered route has consumer/disposition and explicit test evidence or a named coverage gap. Changed boundaries have behavioral regressions. Historical/unreferenced routes have evidence; uncovered retained capabilities are handoff gates before their replacement, not silently treated as tested.
- **W1-AC3:** Gold fixtures have a fixed snapshot and reviewed expectations; missing catalogue materials are recorded rather than fabricated. Human-dependent quality sign-off remains pending until reviewers supply it.

Use a fixed, reviewed 20-record gold set with separate 10-record development and held-out portions. Preserve exact source/snapshot pins, a historian rubric, tokens/cost where observed, and explicit unknown or estimated usage. CI fixtures do not replace the historian review.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
