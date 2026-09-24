# Workpackage18: Personal runner protocol and restricted execution

Status: implementation specification; not implemented. Reviewed 2026-09-22.
Owner: DMW gateway owner, runner owner and GTA CLI-provider owner.
Original plan mapping: **runner execution portion of WP11; GTA-8**. Workpackage numbers intentionally differ from the draft's WP numbers.

A thin local runner can execute an owner's queued work through GTA with explicit dispatch identity and limited capabilities. Installer polish is a separate package.

Apply [ProviderOwnership](workpackage3/ProviderOwnership.md): DMW stores the selected connection, complete transcript and opaque resume cursor; GTA owns each CLI adapter and capability/auth status; the runner owns only local transport, dispatch and process launch context. OpenAI's local Codex ChatGPT login and Gemini CLI's local Google login are documented provider paths, subject to version-specific capability and terms checks. Anthropic's [current legal guidance](https://code.claude.com/docs/en/legal-and-compliance) disallows third-party routing through Free/Pro/Max credentials; do not enable a Claude subscription runner without a documented permitted design. Anthropic API-key support in WP3 remains separate.

## Dependencies and plan references

Prerequisites: [Workpackage14](Workpackage14.md), [Workpackage17](Workpackage17.md).
Relevant findings: **R7, R8, R13** in the [implementation review](ImplementationReview.md#critical-findings).

- [5.1 GTA](refactor_plan.md#51-gta)
- [10.2 Personal runner (DMW Connect)](refactor_plan.md#102-personal-runner-dmw-connect)
- [10.3 Policy and terms](refactor_plan.md#103-policy-and-terms)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [chat_api.py](../../GTA/src/gta/ChatAPI/chat_api.py) — Completion interface consumed by runner.
- [provider_errors.py](../../GTA/src/gta/provider_errors.py) — Login/offline/error translation boundary.
- [auth.py](../src/datamodel_workflow/auth.py) — Pairing identity.
- [events.py](../src/datamodel_workflow/routes/events.py) — Existing realtime conventions.
- [workflow_events.py](../src/datamodel_workflow/workflow_events.py) — User-facing completion projection.
- [Profile.tsx](../frontend/src/components/auth/Profile.tsx) — Pairing/status entry point.
- [docker-compose.yml](../docker-compose.yml) — Gateway/worker deployment boundary.

## Implementation steps

1. Define a small versioned outbound WebSocket protocol: pair, capabilities/login state, dispatch, tool request/result, heartbeat, cancel and completion. Bind every message to owner, connection, thread, attempt and dispatch ID.
2. Use short-lived single-use pairing tokens exchanged for revocable device credentials. Provider credentials remain in the provider's local credential store and never enter DMW messages.
3. Have GTA own CLI launching, provider login detection and tool/session format. Runner owns transport and dispatch, and keeps only its identity plus permitted provider session files.
4. Prevent model access to local files, shell, network tools and arbitrary MCP servers using provider-supported capability restrictions or a demonstrated execution boundary. An empty working directory alone is insufficient. Expose only scoped DMW request tools.
5. Define dispatch expiry/heartbeat and deduplicated completion for the remote runner even though server workers are singleton. A disconnect is not proof the provider stopped; do not automatically dispatch a duplicate billable call.
6. On offline runner/auth required, show needs_input and the permitted next action. Allow fallback only through Workpackage17 policy. Revoke disconnects the device and blocks new work.
7. Record provider capability and dated terms verification as a release gate, using official sources at implementation time. A provider that cannot meet the required execution boundary remains unavailable.

## Acceptance and verification

- **W18-AC1:** A paired device receives only its owner's work; stolen/expired/replayed pairing tokens fail.
- **W18-AC2:** Duplicate result delivery persists one completion; old dispatch results cannot overwrite cancelled/retried attempts.
- **W18-AC3:** Network loss during a call surfaces uncertainty and does not cause automatic duplicate execution.
- **W18-AC4:** Adversarial prompts requesting shell/file/network access cannot exercise those capabilities in the supported CLI configuration.
- **W18-AC5:** Reconnect and session fallback preserve the required transcript; provider credentials never traverse the gateway.

Add protocol contract tests and a fake-runner disconnect/replay harness, then OS-specific GTA CLI smoke tests using disposable workspaces. Record actual CLI/version restrictions.

## Scope, cleanup and rollout

No hosted runners, local DMW database, duplicate provider adapters or general remote command execution. Defer runner MCP integration unless emulated tools prove inadequate.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Current provider terms, supported CLI controls and login flows must be verified before provider enablement. No promises about unattended subscription automation are made here.

## Architecture alignment (2026-09-24)

Runner tool calls obey the frozen pipeline skill/corpus grant and current user access. Local provider authentication grants no filesystem, shell, network or corpus authority beyond explicitly supported restricted tools.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](ImplementationReview.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](ImplementationReview.md#implementation-order) · [Overall plan](refactor_plan.md)
