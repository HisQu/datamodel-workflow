# Provider ownership and connection contract

This document defines the [WP3 implementation specification](../Workpackage3.md)'s
provider boundary. Current delivery and verification status belongs to the
[completion plan](../RefactorCompletionPlan.md); a working adapter alone is not
product-release certification.

## One completion boundary

GTA exposes one versioned, asynchronous completion contract for all providers. A request carries **separate explicit fields** for `provider`, the provider's exact `model`, and `connection_mode` (`api`, `mock`, or `local`). Whether an API key belongs to the installation or an individual is DMW connection policy, not a different GTA transport. The request also carries the full ordered conversation, tool specifications, generation settings and an optional opaque resume cursor. Deadline/retry policy belongs to the completion service; narrowly scoped API credentials are passed separately and excluded from the serialized request. A model alias is display/catalogue data; neither a prefix nor a parsed alias selects a provider, billing party, credential, or local execution path. Validate the tuple against capabilities before dispatch and fail with a typed unsupported/invalid request error.

The result/event contract represents text, native or emulated tool calls, finish reason, typed failure, usage, provider-reported model, provider request identifier, and an optional new opaque cursor. GTA alone translates provider SDK/CLI wire formats. Streaming, if added, uses the same terminal result and canonical event vocabulary; it must not create a second completion engine. DMW always supplies the complete transcript. GTA may resume or send a delta only after validating the cursor's provider, model, connection and conversation continuity; if that is impossible, it starts from the complete transcript. A cursor is an optimization, never the only copy of conversation state. CLI-native session files stay on the runner's machine.

| Concern | Authority |
|---|---|
| Provider HTTP/CLI adapters, exact model capabilities, auth-status probe, provider-native session and tool format, token estimate, bounded transport retry/concurrency, normalized errors and usage/limits | GTA |
| Project policy, user's selected connection and model, billing/fallback consent, thread/queue/review state, full transcript, persisted opaque cursor, provenance and FAIR metadata | DMW |
| Device pairing, outbound transport, dispatch/cancel/heartbeat/result delivery and explicit local profile selection | Local runner under WP18 |
| Provider-specific process environment and capability restrictions | GTA local adapter |
| Local provider credentials and native session files | Official provider client on the user's machine |

DMW resolves authorization and the selected connection before calling GTA. GTA accepts explicit credentials per API call and never changes process-wide environment for individual users or loads `.env` in library code. DMW stores personal API keys as encrypted secrets under WP17; provider SDKs never enter DMW stage code. The runner must not relay local login tokens, API keys, or provider session files to the server. Provider auth status is observed and normalized by GTA; DMW persists and displays only the state and permitted recovery action. GTA retries transient transport errors with a bound. DMW may reschedule an exhausted rate-limited job, but never nests a second immediate provider retry loop. A lost runner connection is uncertain execution, not proof that a billable call stopped.

Usage and provenance are nullable facts with source and time, not inferred zeros. Preserve provider-reported input/output/cached tokens, quota and monetary cost when exposed, plus whether each value is reported, estimated or unknown. `unknown` cost, quota, tool support or authentication is distinct from `0`, unlimited, `false` and signed out. DMW records the exact requested provider/model/connection, actual provider-reported model when available, adapter and provider SDK/CLI versions, request ID, timestamps, usage source, and prompt/transcript and source-document/tool versions needed to reproduce or assess an annotation. DMW owns FAIR/provenance records; GTA supplies provider facts without ontology knowledge. Do not invent provider metadata a response lacks.

## Output limits and accounting

The provider owns its account limits and native execution. GTA declares whether
its connection can enforce a requested output-token ceiling. A configured numeric
`max_output_tokens` remains a requirement; unsupported connections cannot silently
drop it. Explicit `max_output_tokens: null` leaves output limits with the provider.
This does not mean unlimited provider quota or free usage.

DMW owns the workflow allowance. A newly prepared provider-managed run freezes a
positive `estimated_output_tokens` for reservations; that accounting field is not
sent to GTA as a pretend provider limit. Existing numeric connection/project
policies continue to require a hard ceiling. Allowing provider-managed output
requires an explicit nullable ceiling in those policies, while their call and
estimated-token allowances remain active. Unknown outcomes retain their charge.

One metered call is one logical GTA adapter submission. A native harness may
perform multiple internal inferences; reported usage must cover the whole turn
when available. DMW's request count therefore cannot promise a cap on those
internal inferences. Neither an estimate nor a deadline guarantees a monetary
ceiling or reverses work already submitted to the provider.

## Delivery sequence and gates

1. WP3: land the contract, deterministic mock, and API adapters for KISSKI, Gemini, OpenAI and Anthropic behind one GTA boundary. Exercise contract tests and credential-gated live smoke cases per provider/model. Verify native versus emulated tools per model; do not infer support from a provider name. Anthropic API access is distinct from Claude Code subscription access. Pin a tested GTA release in DMW before switching a consumer.
2. WP14: add provider-specific cursor creation/validation and full-transcript fallback. Migrate stored state additively; expired, incompatible or missing cursors must still permit a correct fresh call. Native session continuity is a measured cost/latency optimization.
3. WP17: add user-owned API connections, encryption, owner-only usage and explicit fallback/billing policy. Keep secret material separate from connection metadata and run history.
4. WP18: integrate the paired outbound transport, server-fenced dispatch and GTA local adapter, then verify login, process control, capability restrictions and failures on supported OS versions. The Claude adapter uses the official Agent SDK with stock local Claude Code, provider-owned login and a tool-free init check. A neutral Haiku request succeeded in GTA, and an online paired device exposed five exact models through the shared catalogue; no full DMW modelling thread has called it yet. Local sign-in is not an API credential or a server-side provider path. No general command execution or unrestricted local tools. WP19 owns signed installers and guided setup. Product deployment terms require a separate review before release, rather than a hardcoded technical prohibition.

## Local CLI lifecycle for WP19

For an absent, approved CLI, WP19 may offer installation through a verified
official provider package channel for that OS and record the chosen channel.
The runner reports an observed provider CLI executable, version, supported
capabilities, authentication state, and detected installation channel. GTA owns
the provider-specific probes; DMW owns the enabled mode, displayed state and
user action. A configured binary path or successful version command alone does
not prove the installer that owns the executable. An automatic CLI **Update**
requires verified ownership and uses that original provider package channel.
If ownership or compatibility is unknown, show manual official-provider guidance
and **Recheck** after the user updates it. Do not substitute a different package
manager or silently install a second CLI beside the first.

**Install DMW Connect** and its signed **Update** concern the runner package;
they do not sign in or update any provider CLI. **Sign in** invokes the enabled
provider-owned local flow on that machine, and its state is probed again after
completion. A server API connection instead uses WP17's secret flow. **Recheck**
refreshes observed runner/CLI/auth status, with an explicit test request only
when separately chosen. Show download, verification, install, restart and
reconnect progress for runner updates, and name the failed step and recovery
action. Keep stored work and opaque local sessions through recoverable failures;
never report a lost connection as proof that a billable call stopped.

This status/action split follows T3 Code's [provider setup guide](https://github.com/pingdotgg/t3code/blob/main/docs/user/install.md), [update progress and recovery guide](https://github.com/pingdotgg/t3code/blob/main/docs/user/updating.md), and [installer ownership rule](https://github.com/pingdotgg/t3code/blob/main/docs/internals/providers.md#provider-updates-run-only-through-the-owning-installer). It is a design input, not an enabled DMW feature or a blanket unattended-install guarantee. WP18 capability, legal and OS-version gates still decide which provider buttons exist.

Do not prebuild a runner or a generic provider framework in WP3. The first useful abstraction is the single contract consumed by current generation flows. Keep any future local execution fields optional and inert until WP18. For each rollout, document the replaced call path, credential isolation, provider/model evidence, rollback boundary and unknown metadata behavior.

## Evidence and limitations (checked 2026-09-23)

- [OpenAI Codex authentication](https://learn.chatgpt.com/docs/auth) distinguishes local Codex CLI ChatGPT subscription sign-in from API-key usage and documents `codex login` and `codex login status`. [OpenAI API quickstart](https://developers.openai.com/api/docs/quickstart) requires an API key for ordinary application API calls. Do not present a ChatGPT login as an OpenAI API credential.
- [Gemini CLI authentication](https://geminicli.com/docs/get-started/authentication/) documents local Google sign-in, including Google AI Pro/Ultra accounts, and a separate Gemini API-key path. [Gemini API key documentation](https://ai.google.dev/gemini-api/docs/api-key) describes API authentication. Google account login in the CLI does not authenticate DMW's server-side Gemini API adapter.
- [Claude Code quickstart](https://code.claude.com/docs/en/quickstart) documents provider-owned sign-in to the installed binary. [Anthropic Claude API overview](https://platform.claude.com/docs/en/api/overview) documents API authentication separately. [Claude Code legal and compliance guidance](https://code.claude.com/docs/en/legal-and-compliance) permits an end user to sign into the unmodified binary, while restricting third-party Claude.ai login and routing through Free/Pro/Max credentials on users' behalf; it advises API-key authentication for product integrations. The official SDK and stock binary establish a technical route, not a conclusion about DMW product deployment rights. Review the exact product arrangement and usage terms before release. No OAuth token is extracted or relayed by the prototype.
- T3 Code source at pinned commit [`f5ef0ddb90a8c36584e181b1913e7b8a5df30ffc`](https://github.com/pingdotgg/t3code/tree/f5ef0ddb90a8c36584e181b1913e7b8a5df30ffc) separates the [provider adapter contract](https://github.com/pingdotgg/t3code/blob/f5ef0ddb90a8c36584e181b1913e7b8a5df30ffc/apps/server/src/provider/Services/ProviderAdapter.ts), [instance registry](https://github.com/pingdotgg/t3code/blob/f5ef0ddb90a8c36584e181b1913e7b8a5df30ffc/apps/server/src/provider/Services/ProviderAdapterRegistry.ts), [service facade](https://github.com/pingdotgg/t3code/blob/f5ef0ddb90a8c36584e181b1913e7b8a5df30ffc/apps/server/src/provider/Services/ProviderService.ts) and [persisted session directory](https://github.com/pingdotgg/t3code/blob/f5ef0ddb90a8c36584e181b1913e7b8a5df30ffc/apps/server/src/provider/Services/ProviderSessionDirectory.ts). Its session binding stores an explicit provider instance ID and opaque `resumeCursor`; the adapter declares capabilities and handles native start/send/stop operations. The [Codex](https://github.com/pingdotgg/t3code/blob/f5ef0ddb90a8c36584e181b1913e7b8a5df30ffc/apps/server/src/provider/Layers/CodexAdapter.ts) and [Claude](https://github.com/pingdotgg/t3code/blob/f5ef0ddb90a8c36584e181b1913e7b8a5df30ffc/apps/server/src/provider/Layers/ClaudeAdapter.ts) implementations translate distinct native resume formats. Reuse the separation and explicit routing principle, not T3's agent-centric session API or its permission surface as a DMW implementation.
