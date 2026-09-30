# Workpackage18: Personal runner protocol and restricted execution

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Owner: DMW gateway owner, runner owner and GTA CLI-provider owner.
Original plan mapping: **runner execution portion of WP11; GTA-8**. Workpackage numbers intentionally differ from the draft's WP numbers.

A thin local runner can execute an owner's queued work through GTA with explicit dispatch identity and limited capabilities. Installer polish is a separate package.

Apply [ProviderOwnership](workpackage3/ProviderOwnership.md): DMW stores the selected connection and complete transcript; GTA owns each provider adapter and capability/auth status; the runner owns local transport and process context. The current Claude prototype uses the official Agent SDK with the user's stock local Claude Code binary and provider-owned sign-in. This is a technical path, subject to verified tool restrictions and a product deployment terms decision under [Anthropic's guidance](https://code.claude.com/docs/en/legal-and-compliance). Anthropic API-key support remains a separate connection mode.

## Bounded implementation and evidence

The gateway binds each dispatch to its owner, device, thread, attempt, claim and
request. Pairing is single-use; device credentials are revocable. Delivery and
completion use compare-and-swap and deduplication. A disconnected delivered call
has an uncertain outcome and is never automatically replayed. Readiness requires
an online device, provider-owned sign-in, verified capability, exact advertised
model and deployment allowlist; the allowlist is empty by default.

The [Connect client](../connect/README.md) owns outbound transport, pairing,
heartbeat, cancellation and bounded reconnect. It stores only the device
credential in the OS keyring. GTA owns provider-specific process control,
capability checks and response translation. `dmw-connect status` is a bounded
read-only recheck without pairing, login, installation or a model request.
Signed installation and guided sign-in belong to [WP19](Workpackage19.md).

Claude uses the official Agent SDK and stock installed binary. Restricted native
tools, MCP, settings, hooks, plugins and skills are checked before accepting a
result. Neutral requests have passed through both GTA and the paired website;
one fictional extraction reached the provider and exposed a JSON-fence decoder
bug, subsequently fixed and verified by offline replay. That failed live attempt
remains failed. These are transport/decoder receipts, not approval of a full
research workflow. See the [dated local acceptance evidence](archive/RefactorLocalAcceptance-2026-09-30.md#local-runner-and-personal-connection-check).

For Codex, native version 0.159.2 was tested offline against a localhost fake
Responses endpoint, without real credentials or paid calls. Restricted requests
advertised `tools: []`; attempted shell, file-edit, MCP and user-input calls did
not execute. Suppressing the remaining input tool requires the exact version's
schema-recognized `tools.experimental_request_user_input.enabled=false` setting.
Unknown versions need renewed verification. Unsupported tool output can cause
another internal inference, so this proof does not establish a single-inference
limit. The production adapter and Connect integration pass independent lifecycle
tests for delayed startup, cancellation, cleanup uncertainty, malformed events
and output bounds. The native boundary is verified on Windows x64 only; real
dedicated-profile sign-in and end-to-end provider acceptance remain separate checks.

A dedicated persistent `CODEX_HOME` keeps provider-owned sign-in separate from
other local work. GTA must not copy credentials or extract OAuth tokens. Use the
[official App Server authentication](https://learn.chatgpt.com/docs/app-server)
and [state-location contract](https://learn.chatgpt.com/docs/config-file/config-advanced).
Connect supplies the explicitly chosen profile to both discovery and execution.
GTA verifies profile configuration, exact native launch and process cleanup;
discovery alone does not enable execution. Authentication still needs verification
with the user's dedicated profile.

The [Gemini adapter](../../GTA-refactor/src/gta/completion/local/gemini/adapter.py)
uses CLI 0.62.0's ACP route on Windows x64. A dedicated profile keeps authentication
provider-owned; an OS lease protects temporary restricted settings until the
native process has stopped and the original settings are restored. Model selection
uses the current native catalogue and singleton chains to prevent fallback. Native
identifier translation does not establish the actual inference model. ACP's output
count omits thinking tokens, so total output usage remains unknown.

An observed exact-release loopback trial drove the production adapter through
successful requests, caps/temperature, tool refusal, quota failure, cancellation
and invalid cached authentication. No paid calls were made; every case restored
settings and removed the workspace. This manual native proof is separate from the
committed offline lifecycle tests and from real sign-in/application acceptance.
No research material is submitted before valid ACP initialization. Invalid sign-in
can make the hidden stock process wait for authorization; GTA terminates failed
startup and reports unavailable readiness without forwarding or parsing its human
prompts. Gemini API-key access remains separate. See the pinned
[ACP configuration](https://github.com/google-gemini/gemini-cli/blob/v0.62.0/packages/cli/src/config/config.ts)
and [OAuth implementation](https://github.com/google-gemini/gemini-cli/blob/v0.62.0/packages/core/src/code_assist/oauth2.ts).

## ChatGPT, Gemini CLI and Antigravity

Codex uses the official App Server with ChatGPT sign-in; it does not attach to an
open ChatGPT desktop window. The current Google adapter uses Gemini CLI, not
Antigravity. T3's Codex adapter uses the same App Server protocol, while its
Antigravity adapter uses a separate native ACP service. Matching that protocol
does not establish equivalent setup, session recovery or research isolation.

The Antigravity investigation uses official ACP 1.2.1, discovered through the
[ACP registry](https://github.com/agentclientprotocol/registry/blob/main/antigravity-acp/agent.json).
Native initialization and isolated pure-control probes confirm the built-in tool
allowlist and dedicated-profile MCP/hooks/skills discovery. They do not prove a
complete restricted inference. Two engineering gates remain before adding the
provider factory and Connect routing:

1. Prove that the native harness's automatic rules and file context remain within
   the explicitly supplied scope. No verified switch disabling all such context
   has been established.
2. Extend the shared process owner with race-free descendant cleanup. The tested
   native launcher leaves a child process alive when only its parent is stopped.
   Any solution must work in packaged Connect as well as a Python checkout.

The eventual connection identity is `antigravity` with `connection_mode: local`;
model IDs remain exactly as advertised by that service. This is a planned local
connection, not an implemented API-key provider or ready model-list entry. Native
ACP has not demonstrated configurable response caps or temperature; unsupported
values must be rejected, with provider-managed output an explicit choice. Sign-in
stays provider-owned and opaque. No user token copying, separate model catalogue
or second workflow engine is required. The reported T3 failure has not been
reproduced, so this investigation does not claim to fix that particular bug.

## Limit ownership

Johannes's final direction on 2026-09-30 leaves local provider limits with the
provider. The [shared ownership contract](workpackage3/ProviderOwnership.md#output-limits-and-accounting)
distinguishes an enforceable requested ceiling from provider-managed output.
`max_output_tokens: null` selects the latter; new preparation must freeze a
positive output estimate for DMW accounting. Configured hard-cap policies remain
hard requirements and cannot silently fall back. Call allowances and deadlines
still apply, but neither estimates nor logical adapter-call counts guarantee a
provider bill or the number of native internal inferences.

## Dependencies and plan references

Prerequisites: [Workpackage14](Workpackage14.md), [Workpackage17](Workpackage17.md).
Relevant findings: **R7, R8, R13** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [5.1 GTA](refactor_plan.md#51-gta)
- [10.2 Personal runner (DMW Connect)](refactor_plan.md#102-personal-runner-dmw-connect)
- [10.3 Policy and terms](refactor_plan.md#103-policy-and-terms)

## Code and test entry points

Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [completion contract](../../GTA-refactor/docs/completion.md), [Claude local adapter](../../GTA-refactor/src/gta/completion/local/claude.py), [Codex adapter](../../GTA-refactor/src/gta/completion/local/codex/adapter.py) and [Gemini adapter](../../GTA-refactor/src/gta/completion/local/gemini/adapter.py) — GTA's provider boundary.
- [local capability probe](../../GTA-refactor/src/gta/completion/local/probe.py) — Read-only auth and tool-free initialization.
- [auth.py](../src/datamodel_workflow/auth.py) — Pairing identity.
- [threads.py](../src/datamodel_workflow/routes/threads.py) and [thread repository](../src/datamodel_workflow/threads/repository.py) — Durable thread status and replayable history, including work dispatched through Connect.
- [Profile.tsx](../frontend/src/components/auth/Profile.tsx) — Pairing/status entry point.
- [docker-compose.yml](../docker-compose.yml) — Gateway/worker deployment boundary.

## Implemented contracts and remaining release checks

The [gateway routes](../src/datamodel_workflow/routes/runners.py), [durable dispatch](../src/datamodel_workflow/runners/dispatch.py) and [outbound client](../connect/src/dmw_connect/client.py) implement one versioned outbound protocol. It binds capabilities, heartbeat, cancellation and completion to the paired owner and exact dispatch. Short-lived pairing codes exchange for revocable device credentials; provider credentials remain in the provider's local store.

GTA owns launching, capability restrictions and response translation. DMW's existing execution loop owns scoped research tools; Connect does not introduce a second tool engine. Dispatch expiry, deduplication and uncertainty handling prevent automatic duplicate execution after a lost connection. Offline or unavailable providers require user action; revocation blocks new work without silently choosing another connection.

Remaining checks are real dedicated-profile sign-in and application acceptance for each new adapter, provider-specific execution proofs on the declared OS matrix, and dated deployment-terms review. Signed setup remains WP19. The current status is maintained in the [completion plan](RefactorCompletionPlan.md).

## Acceptance and verification

- **W18-AC1:** A paired device receives only its owner's work; stolen/expired/replayed pairing tokens fail.
- **W18-AC2:** Duplicate result delivery persists one completion; old dispatch results cannot overwrite cancelled/retried attempts.
- **W18-AC3:** Network loss during a call surfaces uncertainty and does not cause automatic duplicate execution.
- **W18-AC4:** Adversarial prompts requesting shell/file/network access cannot exercise those capabilities in the supported CLI configuration.
- **W18-AC5:** Reconnect and session fallback preserve the required transcript; provider credentials never traverse the gateway.

Retain the protocol and fake-runner disconnect/replay tests. Complete OS-specific GTA CLI smoke tests using disposable workspaces, recording the actual CLI version and restrictions; simulated transport evidence does not replace real sign-in/application acceptance.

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
