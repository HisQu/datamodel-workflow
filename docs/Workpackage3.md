# Workpackage3: GTA completion contract and deterministic provider

## Purpose

Use GTA as the single asynchronous provider-completion boundary, with explicit credentials, capabilities, messages, tool calls, usage and errors. A deterministic provider supports offline verification.

## Dependencies

[WP1](Workpackage1.md), [WP2](Workpackage2.md)

[5.1 GTA](refactor_plan.md#51-gta); [6.1 One recipe](refactor_plan.md#61-one-recipe); [9.3 Lanes and worker (D9)](refactor_plan.md#93-lanes-and-worker-d9).

Code owners and verification: [generation/execution.py](../src/datamodel_workflow/generation/execution.py), [tests/providers](../tests/providers).

## Acceptance criteria

- **W3-AC1:** Identical fixtures produce the same parsed Completion in mock mode, with no provider SDK leakage into DMW stage code.
- **W3-AC2:** Wrong model, invalid key, timeout, cancellation and exhausted rate limit map to distinct errors; usage distinguishes unknown cost from zero cost.
- **W3-AC3:** Concurrent callers respect the configured limit; credential A cannot affect credential B.
- **W3-AC4:** At least one native and one emulated tool round-trip succeed. Record live-provider evidence separately; mocks do not establish provider support.

GTA owns provider capabilities, normalization and bounded retry. DMW supplies explicit credentials and step policy; credentials and concurrency limits must not cross connections or event loops. Native and emulated tools use the same contract, and real-provider evidence remains distinct from mock checks.

Pass exact provider, model and connection mode as separate fields, never infer credentials or billing from an alias. GTA normalizes provider facts; DMW owns FAIR/provenance metadata: requested and reported model, connection, adapter/SDK/CLI versions, request ID, timestamps, usage source, exact prompt/transcript and source/tool revisions. Preserve exposed input/output/cached tokens, quota and cost as reported, estimated or unknown; missing facts are not zero, unlimited, false or signed out. API credentials stay outside serialized requests, and local login/session files never traverse the gateway.

A numeric output ceiling is a hard requirement only on a capability that can enforce it. Explicit null leaves output limits with the provider; preparation still freezes a positive output estimate for DMW reservations. Unknown outcomes retain their charge. One logical adapter submission may contain multiple native inferences: call allowances, estimates and deadlines do not guarantee a provider bill or reverse submitted work. DMW must not nest an immediate retry loop around GTA's bounded transport retry.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
