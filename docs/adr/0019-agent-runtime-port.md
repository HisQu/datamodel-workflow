# ADR-0019: The connector runs agents behind one agent-runtime port; ACP stays the runtime, T3 Code is a later candidate behind it

- Status: accepted
- Date: 2026-10-19
- Deciders: Johannes
- Requirements: FR-CONN-1, FR-CONN-5, FR-CONN-7, C-3, NFR-11, NFR-12, NFR-14, NFR-15.
  Builds on [ADR-0005](0005-connector-in-typescript-with-acp.md),
  [ADR-0007](0007-thread-log-and-agent-sessions.md),
  [ADR-0009](0009-connector-device-identity-and-scoped-mcp-tokens.md) and
  [ADR-0011](0011-connector-protocol-over-one-websocket.md). Detail:
  [research/t3code-reuse.md](../research/t3code-reuse.md).
  Source: [Johannes, 2026-10-20](../sources/johannes-intent-2026-10-20.md#on-building-on-t3-code-same-day-verbatim).

## Context

Johannes asked whether DMW could build on T3 Code (`pingdotgg/t3code`, MIT) "for all
things connector and thread related", so that T3's maintainers carry the work of keeping
up with new agents and models. Once a runtime is built into the connector, and its facts
are in the capability report that the server stores, swapping it is expensive. The study
of T3 Code at commit `1451e7c` found:

- Its library packages are private and unpublished, written in Effect 4, and the
  provider adapter contract carries T3's own runs, execution nodes and provider threads.
  The contract is two weeks old and changes weekly.
- Its large native adapters (Claude, Codex) serve depth DMW left out: subagents,
  checkpoints, rollback, steering, provider hand-offs.
- DMW's frontier tracking already sits with the ACP adapters and the official ACP SDK,
  which release more often than T3 updates its own Claude SDK.
- T3 can be driven from outside through its MCP endpoint, but it cannot give a thread
  DMW's Thread-scoped tools, its launch is not idempotent, permission requests cannot be
  answered through it, it exposes no per-turn usage, and it has no versioned API.
- The connector already separates the runtime: `TurnRoute` takes frozen input and returns
  events and one result. Only the runner's fixed route pair and the ACP-named fields of the
  capability report tie it to ACP.

## Options

1. **T3 packages as libraries** in the connector, vendored and pinned. Broad provider code,
   but private, unversioned and Effect-based: more maintenance, deep lock-in (NFR-12).
2. **T3 Code on the PC as the agent runtime,** driven by the connector. T3 maintains every
   provider; DMW keeps its log and protocol. Blocked today by the five gaps above, and adds
   a second product with its own update pace to every PC.
3. **DMW as a T3 project, or features contributed upstream.** T3 is single-user and
   local-first; DMW's Thread log is a multi-user server truth. T3 does not seek outside
   features.
4. **DMW's own connector, borrowing patterns with attribution** (as now), with the runtime
   behind a named port so option 2 can be added later without touching the server.

## Decision

Option 4.

- The connector has one **agent-runtime port**: probe an agent without opening a session;
  admit or reject a turn before any provider contact; run a turn from its frozen input,
  streaming progress and concluding exactly one result; keep sessions as caches. The
  journal, at-most-once rule, hub, permission profiles and tool runtime stay outside it.
- The runner picks the runtime per configured agent; `acp` is the default and, for now,
  the only agent runtime. The API-key route stays beside it.
- A runtime that cannot enforce the turn's permission profile or deliver DMW's
  Thread-scoped MCP entry rejects the turn before any contact.
- The capability report gains a runtime-neutral `runtime` field and reports facts in
  ADR-0017's vocabulary; the ACP-named fields stay optional for connectors already
  installed (ADR-0011).
- **T3 Code is a candidate runtime behind the port,** to be spiked only when T3 offers:
  MCP servers per thread or launch; an idempotency key on launch; permission answers by
  option ID through its external API, or a mode that allows only named MCP servers;
  per-turn usage; and a versioned API or published packages. It would run in a DMW-owned
  T3 home, not in the user's own environment. Before each connector release, these
  conditions are checked again against T3's current `main`.
- No T3 code is vendored. Borrowed patterns name their source in a comment.

## Consequences

- No change for the MVP. The work comes after sign-off: extract the port from `TurnRoute`,
  the probe and the session directory, and add the runtime field to the report (about one
  to two days).
- DMW keeps owning a small agent layer (about 1,900 lines today) and the ACP adapters'
  quirks; new ACP agents remain configuration only.
- A provider without a working ACP adapter needs either its own runtime behind the port or
  the T3 runtime once the conditions hold; the server and the protocol do not change.
- T3 Code stays evidence for designs (capability probing without sessions, scoped MCP
  credentials, stdio MCP bridges, profile isolation, replay fixtures), as in CN-1.

## Acceptance and provider scope (2026-10-20)

Accepted by Johannes
([verbatim](../sources/johannes-intent-2026-10-20.md#on-adr-0019-and-the-provider-scope-same-day-verbatim)).
The T3 Code runtime is deferred without a date: no decision on whether, when or how. The
port only has to keep the runtime replaceable.

Providers and agents, behind the same port and the same capability discovery:

| Scope | Provider or agent | Route |
|---|---|---|
| Now | OpenAI | API key (OpenAI-compatible) and Codex through ACP |
| Now | Google Gemini | API key; Gemini CLI through ACP where available |
| Now | Anthropic Claude | API key and Claude Code through ACP |
| Now | KISSKI (academiccloud) | API key, OpenAI-compatible endpoint |
| After the MVP | OpenCode | through ACP |
| Later, as needed | Grok, Muse and others | added as one adapter each behind the port |

"An agent without an ACP adapter" means a provider that is reached only as a plain
model API, not as an agent program on the PC. Those run on the API-key route, which is
already part of the connector. Adding a provider or agent must mean adding one adapter
and its capability discovery, never changing the server or the Thread model.
