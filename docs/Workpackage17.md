# Workpackage17: Personal API connections, policy and usage

Status: implementation specification; not implemented. Reviewed 2026-09-22.
Owner: DMW connection owner and GTA usage owner.
Original plan mapping: **server-side portion of WP11; GTA-12**. Workpackage numbers intentionally differ from the draft's WP numbers.

Users can securely use their own API keys, and project policy controls routing, fallbacks and budgets without changing the generation engine.

Use the explicit provider/model/connection-mode and metadata ownership contract in [ProviderOwnership](workpackage3/ProviderOwnership.md). This package persists the user's API connection choice and policy; GTA validates provider capabilities and performs the API call. A stored connection ID is not inferred from a model alias. API keys are separate from local CLI subscription login, and an unavailable quota or cost remains unknown rather than zero.

## Dependencies and plan references

Prerequisites: [Workpackage3](Workpackage3.md), [Workpackage9](Workpackage9.md), [Workpackage16](Workpackage16.md).
Relevant findings: **R6, R7, R13** in the [implementation review](ImplementationReview.md#critical-findings).

- [10.1 Connection types](refactor_plan.md#101-connection-types)
- [10.3 Policy and terms](refactor_plan.md#103-policy-and-terms)
- [10.4 Usage on the profile page](refactor_plan.md#104-usage-on-the-profile-page)
- [14.1 Decided](refactor_plan.md#141-decided)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [auth.py](../src/datamodel_workflow/auth.py) — Existing user identity/authorization.
- [request_logging.py](../src/datamodel_workflow/request_logging.py) — Sensitive request redaction.
- [runtime_bootstrap.py](../src/datamodel_workflow/runtime_bootstrap.py) — Global log redaction.
- [model_catalog.py](../src/datamodel_workflow/model_catalog.py) — Model availability projection.
- [Profile.tsx](../frontend/src/components/auth/Profile.tsx) — Existing profile UI.
- [AuthContext.tsx](../frontend/src/auth/AuthContext.tsx) — Current frontend auth.
- [test_auth_resilience.py](../tests/application/test_auth_resilience.py) — Auth regressions.
- [test_request_logging.py](../tests/application/test_request_logging.py) — Request logging tests.
- [test_log_redaction.py](../tests/application/test_log_redaction.py) — Secret redaction.
- [chat_api.py](../../GTA/src/gta/ChatAPI/chat_api.py) — Credentials must be explicit per call.

## Implementation steps

Johannes confirmed that Codex integration will be implemented within our own
provider-adapter work. Treat it as an explicit connection type only after its
execution contract is specified; do not adopt the experimental Codex dependency
pins reviewed in [the baseline audit](workpackage2/BaselineReview-2026-09-23.md#lottas-contributions).
Reuse the shared worker, ownership, timeout, cancellation and usage contracts.

1. Add proposed connections/models.py, service.py and policy.py. Keep connection identity/configuration separate from encrypted secret material and from run records.
2. Store personal keys encrypted with authenticated encryption and versioned key IDs; keep the encryption master key outside the database. Define rotation and restore behavior. APIs return connection metadata, never stored secrets.
3. Resolve instance/personal/runner connection policy at dispatch. Fallback must be explicitly allowed, especially when it changes the billed party or data destination; never silently spend on another key.
4. Bound thread/batch budgets with pending-call reservations and reconcile actual usage. Unknown provider cost is unknown, not zero; configure a hard token/time cap when money cannot be estimated reliably.
5. Implement on-demand GTA limits/usage calls and local per-call totals with owner-only access, and admin aggregates for instance keys. No background limit polling or quota-history collection.
6. Add create/test/revoke/usage UI to the existing profile. Revoke prevents new dispatch immediately; cancel in-flight work where supported and report that an already-sent provider call may still finish.

## Acceptance and verification

- **W17-AC1:** User B cannot read, use, revoke or request usage for user A's connection; logs and API errors contain no secret material.
- **W17-AC2:** Concurrent calls with distinct credentials remain isolated without process environment changes.
- **W17-AC3:** Revoked connections cannot receive newly claimed work. Unauthorized fallback fails with an actionable needs_input state.
- **W17-AC4:** Usage with unavailable quota reports unavailable; expired/unknown values never appear as zero remaining or unlimited.
- **W17-AC5:** Encryption rotation and backup/restore preserve access under the documented key policy.

Add proposed tests/providers/test_connections.py and test_connection_policy.py plus auth/redaction regressions. Use dummy secrets and mock GTA limits; a real API-key smoke test is credential-gated.

## Scope, cleanup and rollout

Reuse current authentication and profile components. No alternative login system, provider billing database or generic secrets platform.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Select the deployment's encryption-key management and billing fallback rules before production. This package does not claim subscription/provider terms approval.

## Architecture alignment (2026-09-24)

Corpus/source connection secrets may reuse encryption/access primitives, but AI-provider and external-data connections remain separate purposes. Never silently change data access or billed party via fallback.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](ImplementationReview.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](ImplementationReview.md#implementation-order) · [Overall plan](refactor_plan.md)
