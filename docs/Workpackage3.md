# Workpackage3: GTA completion contract and deterministic provider

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): engineering implementation and coordinated local adoption delivered for review,
2026-09-23; native live-provider acceptance and protected upstream merges remain open. See the
[execution record](workpackage3/README.md) and [ownership contract](workpackage3/ProviderOwnership.md).
Owner: GTA maintainers; DMW consumes a pinned release.
Original plan mapping: **WP1; GTA-1–7, GTA-10, GTA-11, GTA-13**. Workpackage numbers intentionally differ from the draft's WP numbers.

A stable asynchronous completion contract works without sessions and removes provider-specific behavior from new DMW code.

## Dependencies and plan references

Prerequisites: [Workpackage1](Workpackage1.md), [Workpackage2](Workpackage2.md).
Relevant findings: **R7, R10** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [5.1 GTA](refactor_plan.md#51-gta)
- [6.1 One recipe](refactor_plan.md#61-one-recipe)
- [9.3 Lanes and worker (D9)](refactor_plan.md#93-lanes-and-worker-d9)

## Code and test entry points

The links below identify existing integration points. The [execution record](workpackage3/README.md#code-ownership-and-delivered-behavior) links the new upstream implementation. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [chat_api.py](../../GTA-refactor/src/gta/ChatAPI/chat_api.py) — Current ChatAPIClient, environment loading and provider selection.
- [provider_errors.py](../../GTA-refactor/src/gta/provider_errors.py) — Current typed timeout boundary.
- [capabilities.py](../../GTA-refactor/src/gta/capabilities.py) — Capability discovery.
- [model_catalog.py](../src/datamodel_workflow/model_catalog.py) — DMW model catalogue compatibility.
- [generation_retry.py](../src/datamodel_workflow/generation_retry.py) — Retry wrapper to retire.
- [upstream_compat.py](../src/datamodel_workflow/upstream_compat.py) — Patching to retire.
- [mock_annotation_generation.py](../src/datamodel_workflow/mock_annotation_generation.py) — Fixture content reusable through a mock provider.
- [pyproject.toml](../pyproject.toml) — Actual dependency pins.
- [test_model_catalog.py](../tests/providers/test_model_catalog.py) — Existing catalogue contract.

## Implementation steps

### Delivery slices and current boundary

Johannes approved implementation with separate GTA, DMW and local-runner ownership.
The [ownership contract](workpackage3/ProviderOwnership.md) is authoritative for the
split and the later subscription-login route. A provider ID, exact model ID and
API/local execution mode are separate facts. GTA receives API credentials explicitly;
whether the key belongs to the installation or the user is DMW policy.

1. **Contract and offline execution:** one versioned request/result, mock provider,
   typed errors, bounded retries/deadline/concurrency, and native/emulated tool
   normalization. Keep provider-native message fragments when correct replay needs
   them; an optional resume cursor cannot replace the full transcript.
2. **API adapters and review:** KISSKI, Google Gemini, OpenAI Responses and Anthropic,
   sharing only actual common policy. Review the scaffolding again for redundant
   schemas, validation and transport behavior before introducing more consumers.
3. **Coordinated adoption:** land Patrick's dynamic-model API, migrate DMW/OPA/NER
   call sites and configuration to explicit provider/raw IDs, finish explicit-key
   catalogue lookup, verify real providers, then change the DMW dependency pin.

All three engineering slices now have coordinated implementation evidence. DMW,
OPA and NER use the same immutable GTA commit in their local feature branches.
KISSKI text and emulated tools have live evidence; native live and remaining provider
credential/quota checks are pending. GitHub requires approval of the latest GTA PR24
push by somebody other than its pusher; normal merge remains blocked. Local adoption
was authorized on that corrected head without bypassing protection. CLI linking belongs
to WP18 and guided setup to WP19; API support does not establish subscription access.

### Full package specification

1. Agree versioned Message, ToolCall, Usage, Completion and typed error shapes upstream. Include finish reason, cancellation, timeout/deadline, optional session and an explicit credentials object; DMW must not set process environment variables per user.
2. Implement stateless complete, capability lookup, token estimation and cached-token usage upstream. DMW only persists and consumes these results.
3. Make GTA own bounded transport retries. Return RateLimited(retry_after) when its retry policy is exhausted; DMW may reschedule that run, but must not nest a second immediate retry loop.
4. Share one provider/model limiter across worker coroutines in the same event loop. Reject accidental reuse across loops. Multiple event loops or worker processes require a separate coordination decision; do not claim a global quota guarantee.
5. Round-trip native and emulated tool calls through the same contract. Malformed emulation gets the one correction defined in the plan; provider/auth failures remain typed.
6. Provide a deterministic mock at this same boundary. Land core contract and provider implementations in reviewable upstream PRs; maintain the planned KISSKI/OpenAI/Gemini/Anthropic smoke matrix, with credentials-gated live tests.
7. Pin the tested GTA release in DMW. Stage sessions and CLI runners in Workpackages14 and 18.

## Acceptance and verification

- **W3-AC1:** Identical fixtures produce the same parsed Completion in mock mode, with no provider SDK leakage into DMW stage code.
- **W3-AC2:** Wrong model, invalid key, timeout, cancellation and exhausted rate limit map to distinct errors; usage distinguishes unknown cost from zero cost.
- **W3-AC3:** Concurrent callers respect the configured limit; credential A cannot affect credential B.
- **W3-AC4:** At least one native and one emulated tool round-trip succeed. Record live-provider evidence separately; mocks do not establish provider support.

Run upstream GTA contract tests and DMW tests/providers/test_model_catalog.py and tests/generation/test_generation_unavailable_retry.py while the legacy wrapper remains. Add consumer contract tests against the pinned release.

## Scope, cleanup and rollout

No new DMW provider wrappers or monkey patches. Delete legacy retries and patches only when all users have moved in Workpackage15.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

GTA's release and ownership are external dependencies. Contract-level mocks unblock implementation, but production cut-over requires a real supported provider and the agreed provider matrix evidence.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
