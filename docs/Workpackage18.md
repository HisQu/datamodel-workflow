# Workpackage18: Personal runner protocol and restricted execution

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): bounded Claude local transport and adapter exercised; read-only Codex account/model discovery and an offline fake-provider completion proved. Full modelling, other local execution adapters and WP18 release acceptance remain open. Updated 2026-09-29.
Owner: DMW gateway owner, runner owner and GTA CLI-provider owner.
Original plan mapping: **runner execution portion of WP11; GTA-8**. Workpackage numbers intentionally differ from the draft's WP numbers.

A thin local runner can execute an owner's queued work through GTA with explicit dispatch identity and limited capabilities. Installer polish is a separate package.

Apply [ProviderOwnership](workpackage3/ProviderOwnership.md): DMW stores the selected connection and complete transcript; GTA owns each provider adapter and capability/auth status; the runner owns local transport and process context. The current Claude prototype uses the official Agent SDK with the user's stock local Claude Code binary and provider-owned sign-in. This is a technical path, subject to verified tool restrictions and a product deployment terms decision under [Anthropic's guidance](https://code.claude.com/docs/en/legal-and-compliance). Anthropic API-key support remains a separate connection mode.

## Current bounded implementation

The gateway has owner-authenticated pairing creation, single-use exchange, owner-scoped status/revoke and outbound WebSocket authentication. Its durable completion dispatch binds owner, device, thread, attempt, claim and request identity. Pending-to-delivered compare-and-swap occurs once; duplicate results are deduplicated, and cancellation, revoke or a stale claim blocks completion. A disconnected delivered call has an uncertain outcome and is never automatically replayed. Device readiness is computed from an online session, signed-in status, a successful capability probe, exact advertised model IDs and deployment allowlist (empty by default). The neutral website-to-provider path has been exercised; full modelling remains unverified.

The independent `connect/` client has `dmw-connect pair/run/forget`, an OS-keyring device credential, exact-origin transport, heartbeat, bounded reconnect and one bounded GTA completion. It is paired to the local website and reports online/ready. The shared catalogue returns five exact SDK-advertised Claude model entries with `local` connection mode. Development and deployment WebSocket upgrade forwarding were corrected; the Nginx configuration check passed. Client tests include redirect credential isolation and restart recovery. See its [source-build instructions](../connect/README.md). There is no signed installer or autostart package.

GTA's local Anthropic adapter uses official `claude-agent-sdk==0.2.159`, the stock installed `claude.exe` and provider-owned login. It sends the ordered DMW transcript and configures native tools/MCP/settings/hooks/plugins/skills as disabled before submitting a prompt. The returned runtime init roster must be empty before a result is accepted; the no-prompt control response does not expose that roster. Model discovery reads the SDK's advertised identifiers. A neutral Haiku SDK request returned a response and usage with zero tools/MCP servers. A second neutral request passed through the running website on port 3012, paired client and remote adapter with reported usage; its temporary claim fixture was removed. This proves the connection transport, not a full modelling workflow, historical quality or an OS support matrix. GTA commit `ee3b3d3` is in [PR #25](https://github.com/HisQu/GTA/pull/25); all four CI jobs passed, with 155 tests and 19 subtests reported. Native tools and temperature remain unsupported; DMW tools use GTA's emulated loop.

The gateway, client and GTA contracts are code-complete for a bounded call. Real pairing, WebSocket status, shared catalogue discovery and a neutral website-to-Claude request have been observed. One saved-draft extraction attempt also passed through HTTP, the worker and paired client using a fictional source. Its valid JSON arrived inside a Markdown fence and the live decoder rejected it; an offline replay of that exact stored reply passed the corrected decoder and checker without another provider call. The original failed attempt remains failed, and its proposed CQ remains unassessed. These observations do not establish a successful live extraction pilot or a complete DMW modelling workflow. WP18 remains open until the acceptance checks below, supported OS and adversarial capability evidence, and the product deployment terms decision are recorded. The local adapter is technically usable without encoding a blanket terms prohibition in runtime code. See [local acceptance](archive/RefactorLocalAcceptance-2026-09-30.md#local-runner-and-personal-connection-check).

GTA's existing provider observer now uses Codex App Server's structured account
and model-list commands without starting a turn. The installed Codex 0.158.0
reported subscription sign-in and seven account-specific models. The probe has
one total deadline and bounded output, pagination and shutdown. Connect forwards
these facts through its existing reporter; execution stays explicitly unverified
and cannot enter the ready catalogue. This is discovery evidence, not a local
Codex completion adapter. Gemini's empty built-in-tool allowlist alone is also
insufficient: its pinned CLI startup can load separate extensions/MCP, and local
file-based admin controls are ignored. Neither route is advertised as executable
until its actual restricted execution boundary is demonstrated.

An independent offline Codex 0.158.0 experiment used an isolated home and
workspace, a dummy token and a localhost fake provider. With explicit disabling
switches and empty experimental environments, its captured request had
`tools: []`; the baseline exposed eight tools. GTA's ignored local
`.local/codex-boundary/probe.py` and `capture_no_environment.json` preserve the
request-shape evidence. The same isolated setup also completed a tool-free fake
SSE turn. These prove a bounded request and fake completion path only: real
provider login/authentication, a live completion, release restrictions and a
production adapter remain unverified. Codex remains read-only discovery in DMW.

Codex App Server documents provider-owned ChatGPT browser and device-code
login. A future guided setup can keep one persistent DMW-specific `CODEX_HOME`
and let Codex store and refresh its own credentials there, without copying the
user's other Codex profile or sending tokens through the runner
([App Server auth](https://learn.chatgpt.com/docs/app-server),
[Codex state locations](https://learn.chatgpt.com/docs/config-file/config-advanced)).
No such login or authenticated turn has been tested. GTA's Claude adapter
applies the request's `max_output_tokens` through Claude Code's output-token
setting; Codex 0.158.0 has no corresponding App Server per-turn setting, and
the fake request omitted that field. DMW currently freezes
`WorkflowConfig.max_output_tokens` (default 4096), forwards it in each GTA
request and uses it in estimated token reservations. The local catalogue's
`max_output_tokens: null` is unknown model metadata, not proof of a per-request
cap. Johannes's final direction on 2026-09-30 is to keep the local provider in
control of its own limits. DMW must distinguish a requested enforceable ceiling
from provider-managed output with an explicitly frozen positive usage estimate.
Existing capped runs and configured hard-cap policies keep their requirement;
no automatic fallback may weaken it. Call allowances and deadlines still apply,
and estimated reservations cannot be presented as guaranteed token or money limits.
The corresponding policy/adapter work must pass its restricted-execution proof
before Codex can become executable. Read-only discovery remains available meanwhile.

## Dependencies and plan references

Prerequisites: [Workpackage14](Workpackage14.md), [Workpackage17](Workpackage17.md).
Relevant findings: **R7, R8, R13** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [5.1 GTA](refactor_plan.md#51-gta)
- [10.2 Personal runner (DMW Connect)](refactor_plan.md#102-personal-runner-dmw-connect)
- [10.3 Policy and terms](refactor_plan.md#103-policy-and-terms)

## Code and test entry points

Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [completion contract](../../GTA-refactor/docs/completion.md) and [Claude local adapter](../../GTA-refactor/src/gta/completion/local/claude.py) — GTA's provider boundary.
- [local capability probe](../../GTA-refactor/src/gta/completion/local/probe.py) — Read-only auth and tool-free initialization.
- [auth.py](../src/datamodel_workflow/auth.py) — Pairing identity.
- [threads.py](../src/datamodel_workflow/routes/threads.py) and [thread repository](../src/datamodel_workflow/threads/repository.py) — Current durable thread status and replayable history; local-provider progress still needs its own explicit transport decision.
- [Profile.tsx](../frontend/src/components/auth/Profile.tsx) — Pairing/status entry point.
- [docker-compose.yml](../docker-compose.yml) — Gateway/worker deployment boundary.

## Implementation steps

The current DMW entry points are [gateway routes](../src/datamodel_workflow/routes/runners.py), [durable dispatch](../src/datamodel_workflow/runners/dispatch.py) and [outbound client](../connect/src/dmw_connect/client.py). The following are the remaining release checks, not a second transport design.

1. Define a small versioned outbound WebSocket protocol: pair, capabilities/login state, dispatch, tool request/result, heartbeat, cancel and completion. Bind every message to owner, connection, thread, attempt and dispatch ID.
2. Use short-lived single-use pairing tokens exchanged for revocable device credentials. Provider credentials remain in the provider's local credential store and never enter DMW messages.
3. Have GTA own provider launching, login detection and tool/session format through an official SDK or supported CLI adapter. Runner owns transport and dispatch, and keeps only its identity plus permitted provider session files.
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

Current provider terms, supported CLI controls and login flows must be verified for product release. The local Claude path is technically under test; a terms decision is not encoded as a blanket runtime prohibition. No promises about unattended subscription automation are made here.

## Architecture alignment (2026-09-24)

Runner tool calls obey the frozen pipeline skill/corpus grant and current user access. Local provider authentication grants no filesystem, shell, network or corpus authority beyond explicitly supported restricted tools.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
