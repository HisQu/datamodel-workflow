# Workpackage17: Personal API connections, policy and usage

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): personal API connections and transactional per-connection usage guards implemented; project-wide routing and budgets remain open. Updated 2026-09-28.
Owner: DMW connection owner and GTA usage owner.
Original plan mapping: **server-side portion of WP11; GTA-12**. Workpackage numbers intentionally differ from the draft's WP numbers.

Users can securely use their own API keys, and project policy controls routing, fallbacks and budgets without changing the generation engine.

Use the explicit provider/model/connection-mode and metadata ownership contract in [ProviderOwnership](workpackage3/ProviderOwnership.md). This package persists the user's API connection choice and policy; GTA validates provider capabilities and performs the API call. A stored connection ID is not inferred from a model alias. API keys are separate from local CLI subscription login, and an unavailable quota or cost remains unknown rather than zero.

## Dependencies and plan references

Prerequisites: [Workpackage3](Workpackage3.md), [Workpackage9](Workpackage9.md), [Workpackage16](Workpackage16.md).
Relevant findings: **R6, R7, R13** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [10.1 Connection types](refactor_plan.md#101-connection-types)
- [10.3 Policy and terms](refactor_plan.md#103-policy-and-terms)
- [10.4 Usage on the profile page](refactor_plan.md#104-usage-on-the-profile-page)
- [14.1 Decided](refactor_plan.md#141-decided)

## Code and test entry points

The connection slice reuses existing auth, catalogue, worker and profile boundaries.
Sibling-repository links must be checked against the eventual dependency pin.

- [auth.py](../src/datamodel_workflow/auth.py) — Existing user identity/authorization.
- [request_logging.py](../src/datamodel_workflow/request_logging.py) — Sensitive request redaction.
- [runtime_bootstrap.py](../src/datamodel_workflow/runtime_bootstrap.py) — Global log redaction.
- [model_catalog.py](../src/datamodel_workflow/model_catalog.py) — Model availability projection.
- [connections](../src/datamodel_workflow/connections) — Owner metadata/storage and separate authenticated-encryption boundary.
- [usage.py](../src/datamodel_workflow/connections/usage.py) — Transactional reservations and reported totals for connections, projects, threads and batches.
- [usage models](../src/datamodel_workflow/connections/usage_models.py) and [connection policy](../src/datamodel_workflow/generation/connection_policy.py) — Typed allowances and the shared explicit route rule.
- [connection routes](../src/datamodel_workflow/routes/connections.py) — Owner-scoped create/list/test/revoke, usage and policy API; never returns stored keys.
- [runtime/generation.py](../src/datamodel_workflow/runtime/generation.py) — Wraps personal API completion attempts with the metered adapter.
- [ConnectionUsagePanel.tsx](../frontend/src/components/auth/ConnectionUsagePanel.tsx) — Profile usage and policy controls.
- [credentials.py](../src/datamodel_workflow/generation/credentials.py) — Shared installation key aliases and configured provider endpoints.
- [connection tests](../tests/providers/test_connections.py) — Real disposable-Mongo isolation/pagination/revocation and pure encryption tests.
- [usage tests](../tests/providers/test_connection_usage.py) and [metering tests](../tests/providers/test_connection_metering.py) — Transactional owner isolation, retry and unknown-usage behavior.
- [Profile.tsx](../frontend/src/components/auth/Profile.tsx) — Existing profile UI.
- [AuthContext.tsx](../frontend/src/auth/AuthContext.tsx) — Current frontend auth.
- [test_auth_resilience.py](../tests/application/test_auth_resilience.py) — Auth regressions.
- [test_request_logging.py](../tests/application/test_request_logging.py) — Request logging tests.
- [test_log_redaction.py](../tests/application/test_log_redaction.py) — Secret redaction.
- [chat_api.py](../../GTA/src/gta/ChatAPI/chat_api.py) — Credentials must be explicit per call.

## Implementation map and remaining steps

Johannes confirmed that Codex integration will be implemented within our own
provider-adapter work. Treat it as an explicit connection type only after its
execution contract is specified; do not adopt the experimental Codex dependency
pins reviewed in [the baseline audit](workpackage2/BaselineReview-2026-09-23.md#lottas-contributions).
Reuse the shared worker, ownership, timeout, cancellation and usage contracts.

1. Connection metadata and storage are in [models.py](../src/datamodel_workflow/connections/models.py) and [service.py](../src/datamodel_workflow/connections/service.py); per-connection usage policy is in [usage.py](../src/datamodel_workflow/connections/usage.py). Keep connection identity/configuration separate from encrypted secret material and run records.
2. Personal keys use authenticated encryption and versioned key IDs; the master key stays outside the database. The local rotation/restore procedure is documented, while a production rehearsal remains pending. APIs return metadata, never stored secrets.
3. Resolve instance/personal/runner connection policy at dispatch. Fallback must be explicitly allowed, especially when it changes the billed party or data destination; never silently spend on another key.
4. Project/thread/batch allowances use the same transactional receipt as the per-connection guard. Unknown provider cost is unknown, not zero; a configured token allowance is not a monetary billing ceiling.
5. Add provider limits/usage where supported and project/admin aggregates for instance keys. The current owner-scoped summary uses local provider responses, not a provider quota or cost endpoint. No background limit polling or quota-history collection.
6. The profile has create/test/revoke and per-connection usage/policy UI. Revoke prevents new dispatch; an already-sent provider call may still finish. Broader cancellation and recovery behavior remain release work.

## Acceptance and verification

- **W17-AC1:** User B cannot read, use, revoke or request usage for user A's connection; logs and API errors contain no secret material.
- **W17-AC2:** Concurrent calls with distinct credentials remain isolated without process environment changes.
- **W17-AC3:** Revoked connections cannot receive newly claimed work. Unauthorized fallback fails with an actionable needs_input state.
- **W17-AC4:** Usage with unavailable quota reports unavailable; expired/unknown values never appear as zero remaining or unlimited.
- **W17-AC5:** Encryption rotation and backup/restore preserve access under the documented key policy.

The existing connection, usage and metering tests use dummy secrets, real disposable Mongo and mocked provider responses. A real API-key smoke test remains credential-gated.

## Scope, cleanup and rollout

Reuse current authentication and profile components. No alternative login system, provider billing database or generic secrets platform.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Select the deployment's encryption-key management and billing fallback rules before production. This package does not claim subscription/provider terms approval.

## Delivered slice and remaining work

The profile manages personal OpenAI, Gemini, KISSKI and Anthropic API connections.
The thread model picker carries the exact connection ID alongside provider and
model; the worker resolves that owner's active credentials at dispatch. Existing
legacy generation dialogs remain installation-only because they cannot yet consume
personal connections. Discovery, execution and public run records never use a
model alias as credential identity. No implicit fallback changes the billed party.
The picker pages active connection metadata and discovers models for the selected
connection only. It does not enumerate every saved key on each request. Personal
models require an explicit selection; an unavailable connection cannot activate
an installation default. Profile and picker share the connection-list API.

Keys use versioned AES-GCM encryption with a fresh nonce and authenticated
owner/connection/provider identity. The master remains outside Mongo and public
configuration. Revoke removes the stored encrypted key. Missing deployment keys
remain an operator failure with frozen retry; an unavailable owner connection
requires an explicit new selection. An already dispatched provider call may finish.

The [local guide](workpackage17/LocalAcceptance.md) covers setup, rotation/restore
and the manual checks. Local automated checks cover owner switches, discovery
revocation races, two keys for the same model and actual Mongo projection/cursors.
The bespoke in-memory collection fake was removed in favor of the existing
disposable-Mongo test boundary.

Each logical GTA adapter submission, including retries and correction calls,
reserves one call and estimated input plus its output reservation before dispatch.
A native client can make several internal inferences for one submission; the call
guard does not count or guarantee a ceiling on native network requests. Returned
usage may aggregate those inferences.
The connection aggregate and attempt receipt change in one Mongo transaction;
concurrent attempts, replayed receipts and policy version conflicts are guarded.
An owner can set `max_calls`, `max_estimated_tokens` and per-request
`max_output_tokens` on an active connection. A numeric cap continues to require
an enforceable requested output ceiling. An explicit null cap leaves output
limits to the provider while retaining call and estimated-token allowances.
With no policy, metering continues
without imposing a new limit. Finalization replaces the token guard with actual
input plus output tokens when both are reported; missing or failed usage remains
charged as unknown. The profile shows calls, pending/unknown attempts and
provider-reported input/output/cache totals; the summary remains readable after
revocation. See [usage.py](../src/datamodel_workflow/connections/usage.py),
[the route](../src/datamodel_workflow/routes/connections.py) and
[the profile panel](../frontend/src/components/auth/ConnectionUsagePanel.tsx).

Project routing permits explicit `personal`, `local` and `installation` selections;
the default permits personal and local routes. Installation credentials require an
operator opt-in. Selection is checked before preparation and again at dispatch;
unavailability never chooses another billed party. API and worker startup capture
initialized installation credentials separately from the nonsecret settings snapshot.

`project.usage_limits` accepts project, thread and batch `UsagePolicy` values.
Configured scopes reserve and finalize through the existing receipt transaction,
including local and installation calls. Durable claimant identities supply the
project/thread/batch; request bodies cannot choose a cheaper accounting scope.
Policy changes retain accumulated usage, and uncertain outcomes remain charged.
Existing historical batch children need the bounded [batch-link migration](../scripts/migrate_batch_links.py)
before enabling a batch allowance. The migration supports a read-only dry run.

Provider-managed workflow output is explicit `max_output_tokens: null` with a
positive `estimated_output_tokens`, selected per run or supplied by its configured
default. Fresh preparation pins the estimate in the immutable call inputs;
changing it changes the input identity.
Capped runs omit the unused estimate and retain their previous serialized identity.
Historical uncapped inputs without that evidence remain readable, but execution
or reuse requires fresh preparation. The engine and durable ledger share the
reservation calculation. Actual reported usage can exceed the estimate; it is
reconciled and can deny the next submission. Unavailable usage remains unknown
and keeps the reservation charged. This is neither a response ceiling nor a
billing guarantee. A configured numeric cap in any charged scope still rejects a
provider-managed submission.

Owner-authenticated thread and batch `/usage` endpoints expose current policy and
recorded totals. Project aggregates remain available to the operator service; no
new administrator role or public cross-user usage endpoint is invented.
[Resource usage tests](../tests/providers/test_resource_usage.py) cover concurrent
allowances and policy changes; [HTTP tests](../tests/providers/test_resource_usage_http.py)
cover ownership and the shared summary contract.

Provider quota/cost retrieval, an administrator interface, the compact
usage-history/limit-bar UX and production key-management/restore rehearsal remain
open. The current token
allowance is based partly on an estimate and reported usage; it cannot guarantee
a real provider billing limit or infer remaining credit. Subscription/CLI
connections are tracked in WP18/19.

## Architecture alignment (2026-09-24)

Corpus/source connection secrets may reuse encryption/access primitives, but AI-provider and external-data connections remain separate purposes. Never silently change data access or billed party via fallback.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
