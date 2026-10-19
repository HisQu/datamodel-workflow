# Building DMW's connector on T3 Code: a reuse study

**Status:** research for Johannes, 2026-10-19. Proposes [ADR-0019](../adr/0019-agent-runtime-port.md).
**Question** (Johannes, [verbatim](../sources/johannes-intent-2026-10-20.md#on-building-on-t3-code-same-day-verbatim)):
can DMW build on T3 Code "for all things connector and thread related" to reduce the
maintenance of keeping up with the LLM frontier?

**Studied:** `pingdotgg/t3code` at commit `1451e7cb23034d29774338608368a15d8845df36`
(2026-10-18 23:03 −07:00), the same commit the [literature](literature/agent-sessions-caching-and-compaction.md#lit-132--t3-code-acp-client-runtime-and-antigravity-preference)
cites. T3 paths below are relative to
`https://github.com/pingdotgg/t3code/blob/1451e7cb23034d29774338608368a15d8845df36/`.
DMW paths are relative to `v2/`. Read-only study of a temporary clone; no T3 code was
run. Line counts include comments.

## 1. Answer in short

- **Not as code, not now.** T3 Code's packages are private, unpublished and written in
  Effect 4; the adapter contract carries T3's own run and node model. Vendoring them
  would add maintenance, not remove it (§4, option a).
- **DMW already hands frontier tracking to someone else:** the ACP adapters
  (`claude-agent-acp`, `codex-acp`) and the official ACP SDK. They release faster than
  T3 bumps its own Claude SDK. Most of T3's code serves features DMW deliberately left
  out ([connector.md CN-1](../components/connector.md#cn-1--barebones-t3-code)) (§3).
- **Running T3 Code itself as the agent runtime** (option b) is technically possible
  today, but five gaps block it: DMW's Thread-scoped tools, at-most-once launch,
  DMW's permission profiles, per-turn usage and a stable API (§4.2).
- **The seam mostly exists.** The connector's `TurnRoute` already takes frozen input and
  returns events and one result. Naming it an `AgentRuntime` port, and making the
  capability report runtime-neutral, keeps option (b) open at low cost (§5).

## 2. What T3 Code is, for reuse purposes

| Fact | Evidence |
|---|---|
| A local Node server that wraps agent CLIs and serves web, desktop and mobile clients. The environment (one machine) owns providers, files and state. | `AGENTS.md:3`, `docs/internals/remote.md:3-8` |
| Single user per environment; durable state is an event store with projections and command receipts in SQLite. | `apps/server/src/persistence/OrchestrationEventStore.ts`, `OrchestrationCommandReceipts.ts` |
| MIT licence, copyright T3 Tools Inc. | `LICENSE:1-3` |
| Only the server bundle is published to npm (`t3`, MIT, `bin: t3`). Every library package is `"private": true`, has no version and no licence field. | `apps/server/package.json:2-4`; `packages/provider-core/package.json:3`, `packages/provider-acp/package.json:3`, `packages/effect-acp/package.json:3`, `packages/contracts/package.json:4` |
| Effect 4.0.5 throughout. | `pnpm-workspace.yaml:59` |
| Contributions: "We are not actively seeking outside contributions"; features need prior maintainer approval. | `CONTRIBUTING.md:10-13, 30-31` |
| Cadence: 6,466 commits since 2026-02-07; 2,266 in the last 30 days, 1,048 in the last 7. Stable tags every one to two weeks (v0.0.34 on 2026-08-25 to v0.1.0 on 2026-10-15); preview and nightly builds several times a day (149 npm versions in 30 days). | `git log`, `git tag`, `npm view t3 time` |
| Orchestration v2, which the adapter contract belongs to, landed on 2026-10-02; the contract file moved to `provider-core` on 2026-10-08 and changed 11 times in 30 days. `packages/contracts` changed in 188 commits, `apps/server/src/mcp` in 80. | `git log` on those paths |

## 3. Where the frontier maintenance actually sits

| Layer | T3 Code | DMW |
|---|---|---|
| Claude | Native adapter on the Claude Agent SDK, 9,692 lines (`apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.ts`); SDK resolved at 0.3.276 (`pnpm-lock.yaml:2000`), bumped three times since August | `@agentclientprotocol/claude-agent-acp` (Apache-2.0), which pins SDK 0.3.300; 228 releases, 138 in the last 30 days |
| Codex | Native adapter on Codex's app-server, 7,354 lines (`CodexAdapterV2.ts`), plus `packages/effect-codex-app-server` | `@agentclientprotocol/codex-acp` (Apache-2.0); 49 releases in 30 days |
| Other agents | Cursor (`@cursor/sdk`), OpenCode 1.x and 2.x, Pi, Muse natively; Grok, Antigravity and any ACP Registry agent through ACP (`apps/server/src/provider/builtInDrivers.ts:29-39`, `docs/user/providers-acp.md:8-9`) | Any ACP agent by configuration ([connector.md CN-3](../components/connector.md#cn-3--local-configuration)) |
| ACP itself | Own Effect client with generated v1 and v2-preview schemas, about 4,000 written and 19,000 generated lines (`packages/effect-acp/src/`); generic runtime 10,500 lines (`packages/provider-acp/src/server/adapter.ts`, `AcpSessionRuntime.ts`) | Official `@agentclientprotocol/sdk` 1.9 |
| DMW's own agent code | — | ACP route 890 lines; ACP route, API-key route, probes, MCP bridge and process handling together 1,934 lines (`connector/src/routes/`, `capabilities/`, `mcp/`, `process/`) |

The native adapters exist because T3 needs depth: subagents, checkpoints and rollback,
steering, native forks, `/goal`, approvals in a UI, provider switching with hand-off
summaries (`docs/orchestration-v2/README.md:21-29`). DMW left all of these out (CN-1).
For the depth DMW does use (prompt, stream, cancel, permissions, model choice, usage,
MCP), the ACP adapters are the maintained layer, and DMW already rides on it.

## 4. Options

### 4.1 Comparison

| Option | Effort | Maintenance gain | Main risks | What stays DMW's |
|---|---|---|---|---|
| **(a) T3 packages as libraries** (vendored subtree or submodule, pinned to a tag) | High: weeks. Vendor `provider-core`, `provider-acp`, `effect-acp`, `contracts`, `shared`; adopt Effect; map T3's runs, nodes and provider threads onto DMW turns. Claude and Codex adapters live in `apps/server`, tied to its services, so they come only as a fork. | Low or negative: each upstream refactor is a rebase of private, unversioned code under heavy churn. | Effect lock-in (against NFR-12 "without deep lock-in"); T3 types in the contract (`ProviderAdapter.ts:415-430`); no semver; T3 is free to rename anything. | Thread log, protocol, runner, tokens, tools, plus owning the fork. |
| **(b) T3 Code on the PC as the runtime**, driven by DMW's connector through T3's MCP or WebSocket API | Medium for a spike (a third runtime behind the port, about the size of the ACP route); medium to high to make it safe. Users install and update T3. | High for breadth (every T3 provider, its logins, installs, updates and model catalogue), but only once the gaps in §4.2 close. | The five gaps; T3's initial default is Full access (`docs/user/permission-modes.md:8`); an unversioned API; two products on each PC. | Thread log (truth), protocol, runner, frozen input, tokens, permission profiles, tool runtime, API-key route. |
| **(c) DMW as a T3 project or upstream contributions** | High and uncertain. | None for DMW's architecture; small upstream bug fixes stay possible. | T3 is single-user and local-first; DMW's log is a multi-user server truth with server-given numbers (ADR-0007). No plugin API; features need maintainer approval. | Everything. |
| **(d) Own connector, borrow patterns with attribution** (status quo) | Low. | Moderate, as today: frontier tracking stays with the ACP adapters and the SDK. | Adapter quirks are DMW's to find; an agent without an ACP adapter needs one. | Everything. |

### 4.2 The five gaps that block option (b)

T3 can be driven from outside today. This study ran inside T3 Code, and the agent
running it could call T3's orchestration MCP tools (launch, send, read, wait for and
interrupt threads, and `orchestrator_capabilities` for the live provider and model
catalogue). Agents T3 did not start sign in to `/mcp` with OAuth and get either
read-only access or a runtime-mode ceiling (`docs/user/outside-agents.md:3-7, 46-50`,
`docs/internals/environment-auth.md:30-50`). A DMW connector would be such an outside
agent. These are the gaps:

1. **No MCP servers per thread.** `t3_thread_launch` takes project or scratch folder,
   title, model, runtime and interaction mode, workspace, message and attachments, but
   no MCP servers (`apps/server/src/mcp/toolkits/project/tools.ts:104-133`). DMW's tools
   with a token for one session of one Thread
   ([ADR-0009](../adr/0009-connector-device-identity-and-scoped-mcp-tokens.md),
   [CN-7](../components/connector.md#cn-7--dmws-tools-for-the-agent-scoped-to-one-thread))
   cannot reach the agent. The workaround, a DMW bridge registered in the T3 provider
   profile that finds the token through the session folder, is fragile and widens where
   the token lives.
2. **Launch is not idempotent.** "Each call creates a new launch with no retry key"
   (`project/tools.ts:107`). DMW's rule that a turn ID runs at most once
   ([threads.md T-11](../components/threads.md#t-11--resume-never-repeats-paid-calls-fr-wf-6))
   would rest on the journal plus listing threads after a crash, with a window where
   `provider_contact` is only "possible". `t3_thread_send` does take a `clientRequestId`.
3. **DMW's permission profiles cannot be enforced.** The pending-request tool "cannot
   approve a permission request" (`apps/server/src/mcp/toolkits/thread/tools.ts:172`).
   T3 offers four runtime modes, none like `dmw_tools_only`
   ([CN-8](../components/connector.md#cn-8--permissions-and-isolation-on-the-pc)). In
   a shared Thread, other people's messages would steer an agent with whatever mode the
   host's T3 allows.
4. **Usage and the richer API are out of reach.** MCP-client sessions work only on
   `/mcp` (`environment-auth.md:50`), and no MCP tool returns token usage (nothing under
   `apps/server/src/mcp/toolkits/`), so per-turn usage (FR-CONN-7) needs the WebSocket
   RPC. That needs a paired session, and the default grant includes `terminal:operate`,
   "a shell as the server's user" (`environment-auth.md:9-13`).
5. **No stable external API.** No versioned API or published client was found; the
   MCP toolkit and the contracts change weekly (§2). The launch message is also capped
   at 120,000 characters (`project/tools.ts:126-127`), while DMW's turn input limit is
   configured separately (`server/src/dmw/kernel/config.py:347`).

Also: T3 would keep a durable copy of each DMW session as a T3 thread in its SQLite.
Under [ADR-0007](../adr/0007-thread-log-and-agent-sessions.md) that is acceptable as a
cache that DMW never reads as truth, but shared-Thread content would then sit in the
host's T3 history. A DMW-owned T3 home, separate from the user's own, avoids mixing them.

### 4.3 Mapping of DMW's connector concerns onto T3 Code

| DMW concern | T3 Code part | DMW today | Value for DMW |
|---|---|---|---|
| Provider adapters | §3 table; driver list `apps/server/src/provider/builtInDrivers.ts:29-39` | One ACP route ([acpTurnRoute.ts](../../connector/src/routes/acp/acpTurnRoute.ts)) | Breadth only matters for agents without an ACP adapter. |
| ACP handling | `packages/effect-acp`, `packages/provider-acp/src/server/AcpSessionRuntime.ts`, `clientPolicy.ts`; prefers ACP v2 preview, falls back to v1 (`docs/user/providers-acp.md:11-14`) | ACP v1 through the official SDK | Pattern: v2 negotiation when the SDK offers it. |
| Session reuse, resume, fork | `ensureThread`, `resumeThread`, `forkThread`, `rollbackThread`, `injectHistory` (`packages/provider-core/src/server/ProviderAdapter.ts:541-635`); "App ids are primary. Provider ids are refs." (`docs/orchestration-v2/README.md:33-38`) | Sessions are caches under server keys; `continue`, `fresh` or `isolated`; a fresh session gets a preamble from the log ([T-5](../components/threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth)) | Principle already taken; DMW's simpler model is provider-neutral. |
| Capabilities and model catalogue | `getCapabilities` per adapter (`ProviderAdapter.ts:642-645`); capability shape (`docs/orchestration-v2/provider-capability-system.md`); probes without sessions (`docs/internals/providers.md:52-58`); remote manifest from `main` (`docs/internals/model-manifest.md:3-5`) | `initialize`-only probe ([agentProbe.ts](../../connector/src/capabilities/agentProbe.ts)); discovered facts ([ADR-0017](../adr/0017-capabilities-as-discovered-facts.md)) | Patterns already taken. T3's shape describes orchestration features DMW does not use. |
| Credential and profile isolation | Per-instance environment with `CLAUDE_CONFIG_DIR` and `CODEX_HOME` expansion (`packages/provider-core/src/server/instanceEnvironment.ts:7-25`); route by instance (`providers.md:8-10`); Antigravity removes ambient Google credentials (`providers.md:39-45`) | Dedicated profiles via `profile_environment_variable`; keys in the OS keychain ([CN-3](../components/connector.md#cn-3--local-configuration), [CN-9](../components/connector.md#cn-9--keys-stay-on-the-pc-by-default-fr-conn-4)) | Pattern for Gemini or Antigravity, when added. |
| Process trees | Process-group kill (`packages/provider-core/src/server/processGroup.ts:5-12`); `taskkill /T /F` (`AcpSessionRuntime.ts:1051-1064`) | The same ([processTree.ts:40-63](../../connector/src/process/processTree.ts#L40-L63)) | Nothing new. |
| Usage and limits | Usage from provider transcripts (`packages/provider-core/src/server/usage.ts:14-24`); subscription limits (`usageLimits.ts`, `apps/server/src/provider/claudeUsageLimits.ts`) | ACP `usage_update` and API `usage` per turn ([T-12](../components/threads.md#t-12--usage-fr-conn-7)) | Later, for budgets (Q-50). |
| MCP bridging | Credential scoped to environment, thread, instance and session, expiring and revoked (`docs/orchestration-v2/orchestrator-mcp-server.md:39-52`); always a stdio bridge for ACP agents (`packages/provider-acp/src/server/adapter.ts:551-554`) | Thread-scoped token; HTTP when the agent reports it, stdio otherwise ([acpSessionOpener.ts:85-87](../../connector/src/routes/acp/acpSessionOpener.ts#L85-L87)) | **Check now** (§6, stage 0). |
| Remote access and relay | Clients reach the PC over LAN, Tailscale, SSH or the T3 Connect tunnel; the relay carries no app traffic (`docs/internals/t3-connect.md:3-8`) | The PC dials out to the DMW server over one WebSocket ([ADR-0011](../adr/0011-connector-protocol-over-one-websocket.md)) | Opposite direction; no reuse. |

## 5. The seam DMW needs

DMW's connector already separates the runtime from everything around it:

- `TurnRoute.run(execution)` takes the frozen `turn.start` and a stop signal, reports
  through `TurnEventSink` and concludes a `TurnResultBuilder`
  ([turnRoute.ts:12-34](../../connector/src/routes/turnRoute.ts#L12-L34)). The result
  builder is runtime-neutral: messages, local tool calls, usage, agent, session use,
  provider contact ([turnResultBuilder.ts:37-121](../../connector/src/turns/turnResultBuilder.ts#L37-L121)).
- Sessions are caches behind `SessionDirectory`
  ([sessionDirectory.ts:18-24](../../connector/src/routes/sessionDirectory.ts#L18-L24)).
- The journal, at-most-once rule, hub and tool runtime sit outside the routes.
- The server's turn names a route by agent ID and model, not by protocol.

Three small gaps:

1. The runner chooses only between two fixed routes, `{ agent, apiKey }`
   ([turnRunner.ts:39](../../connector/src/turns/turnRunner.ts#L39)). A second agent
   runtime needs the choice per configured agent (`runtime = "acp"` by default).
2. Probing is ACP-only ([agentProbe.ts:35](../../connector/src/capabilities/agentProbe.ts#L35)),
   and the agent report on the wire has ACP-named fields: `adapter`,
   `acp_protocol_version`, `prompt_capabilities`, `mcp_transports`
   ([capabilities.py:65-106](../../server/src/dmw/threads/connector_hub/protocol/capabilities.py#L65-L106)).
   Progress tool kinds are ACP's ([turns.py:137-149](../../server/src/dmw/threads/connector_hub/protocol/turns.py#L137-L149)).
   They are nullable, so another runtime could send nulls today. Cleaner: a `runtime`
   field (kind, name, version) and facts in ADR-0017's capability vocabulary, added as
   optional fields under ADR-0011.
3. Permission answers are rightly inside the ACP route
   ([permissionAnswers.ts](../../connector/src/routes/acp/permissionAnswers.ts)), but
   the rule is unstated: a runtime that cannot enforce a profile must reject the turn
   before any contact.

The port, as a design sketch:

```ts
/** One way to run agent turns on this PC (ADR-0019). */
export interface AgentRuntime {
  readonly kind: AgentRuntimeKind; // "acp" now; later possibly "t3"
  /** Facts only; never opens a session (CN-4). */
  probe(agentId: string): Promise<AgentRuntimeReport>;
  /** Rejects, before any provider contact, what this runtime cannot enforce. */
  admit(turn: TurnStart): RuntimeAdmission;
  /** Frozen input in; events and exactly one result out; never throws for a turn's failure. */
  run(execution: TurnExecution): Promise<void>;
  /** Caches, never truth (ADR-0007). */
  readonly sessions: SessionDirectory;
}
```

```mermaid
flowchart LR
  subgraph Server[DMW server: DMW's]
    LOG[(Thread log, the truth)]
    RUN[Runner and preparation:<br/>frozen turn input]
    HUB[Connector hub]
    MCP[MCP endpoint,<br/>Thread-scoped tokens]
  end
  subgraph CON[Connector on the PC: DMW's]
    HC[Hub client, journal,<br/>turn runner, permission profiles]
    PORT{{AgentRuntime port}}
    ACPR[ACP runtime<br/>default]
    APIR[API-key runtime]
    T3R[T3 runtime<br/>later, only if §4.2 closes]
    TOOLS[Tool runtime]
  end
  subgraph UP[Maintained upstream]
    AD[ACP adapters:<br/>claude-agent-acp, codex-acp,<br/>ACP Registry agents]
    T3[T3 Code environment<br/>in a DMW-owned home]
  end
  LOG --- RUN --> HUB
  HUB <-->|dmw-connector.v1| HC
  HC --> PORT
  HC --> TOOLS
  PORT --> ACPR & APIR
  PORT -.-> T3R
  ACPR -->|ACP over stdio| AD
  T3R -.->|T3 MCP or RPC| T3
  AD -->|DMW tools| MCP
  T3 -.->|DMW tools, needs gap 1 closed| MCP
```

## 6. Recommendation and staged plan

Option (d) now, with the seam named so option (b) stays open. No (a), no (c).

| Stage | When | What |
|---|---|---|
| 0 | MVP sign-off, 2026-10-21 | No code change. One check: in the real-session run, confirm that Claude Code and Codex actually call DMW's tools through the HTTP MCP entry. T3 found that `codex-acp` 1.2.0 and `pi-acp` drop injected HTTP servers (`adapter.ts:551-554`); DMW pins `codex-acp` ^2.2.2. If either agent fails, the fallback is the stdio bridge the connector already has. |
| 1 | After sign-off, about one to two days | Accept ADR-0019. Turn `TurnRoute` plus probe plus sessions into the `AgentRuntime` port; the runner picks a runtime per configured agent. Add the runtime-neutral fields to the capability report, keeping the ACP fields optional. Borrow, with attribution comments: tuning options degrade instead of failing the session (`adapter.ts:5908-5918`); ACP v2 negotiation with v1 fallback once the SDK supports it; replay fixtures recorded from real sessions (`apps/server/package.json` `record:*` scripts), which matches [architecture §10](../architecture.md#10-risks). |
| 2 | When an agent DMW needs has no working ACP adapter, or when T3 closes the gaps | Spike a `t3` runtime against a DMW-owned T3 home with an MCP grant capped at the mode DMW needs. Measure memory on a team PC. Go only if every condition below holds. |
| 3 | At each connector release | Re-check the conditions against T3's current `main`. |

**Conditions for option (b):** (1) MCP servers with headers can be passed per thread or
per launch; (2) launch takes an idempotency key; (3) permission requests can be answered
by option ID through the external API, or a mode allows only named MCP servers; (4)
per-turn usage is on the external API; (5) that API is versioned and documented, or the
packages are published with semantic versions.

## 7. What Johannes must decide

1. **Direction:** accept ADR-0019 (own connector, a named runtime port, T3 only as a later
   runtime behind it), or ask for a stage-2 spike now.
2. **Breadth:** must DMW support agents without an ACP adapter in the coming months? If
   yes, stage 2 moves forward.
3. **Installs:** may a later option (b) require T3 Code on team PCs (Patrick's included),
   with T3's own update pace?
4. **Whose T3:** if option (b) comes, does it use a DMW-owned T3 home (proposed: DMW
   Threads stay out of personal T3 history, and permissions stay DMW's) or the user's own
   environment?

## Sources

- T3 Code at `1451e7c`: files and lines as cited; `git log` and `git tag` on the clone;
  `npm view` for `t3`, `@agentclientprotocol/claude-agent-acp`,
  `@agentclientprotocol/codex-acp`, `@agentclientprotocol/sdk` and
  `@anthropic-ai/claude-agent-sdk` (licence "SEE LICENSE IN README.md"), checked
  2026-10-19.
- DMW: [ADR-0005](../adr/0005-connector-in-typescript-with-acp.md),
  [ADR-0007](../adr/0007-thread-log-and-agent-sessions.md),
  [ADR-0009](../adr/0009-connector-device-identity-and-scoped-mcp-tokens.md),
  [ADR-0011](../adr/0011-connector-protocol-over-one-websocket.md),
  [ADR-0015](../adr/0015-tools-run-on-the-hosts-connector.md),
  [ADR-0017](../adr/0017-capabilities-as-discovered-facts.md);
  [connector.md](../components/connector.md), [threads.md](../components/threads.md),
  [connector-protocol.md](../components/connector-protocol.md),
  [mcp-endpoint.md](../components/mcp-endpoint.md); the code cited above.
