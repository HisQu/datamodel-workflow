# ADR-0020: LLM API calls go through GTA, run by the connector as a pinned sidecar

- Status: accepted 2026-10-20 (see [Acceptance](#acceptance-2026-10-20))
- Date: 2026-10-20
- Deciders: Claude, on Johannes's delegation (2026-10-20); Johannes accepts ADRs
- Requirements: FR-CONN-2, FR-CONN-3, FR-CONN-4, FR-CONN-6, FR-CONN-7, C-3, NFR-11, NFR-12,
  NFR-14, NFR-15, NFR-17. Builds on [ADR-0005](0005-connector-in-typescript-with-acp.md),
  [ADR-0015](0015-tools-run-on-the-hosts-connector.md),
  [ADR-0017](0017-capabilities-as-discovered-facts.md) and
  [ADR-0019](0019-agent-runtime-port.md).
  Source: [Johannes, 2026-10-20](../sources/johannes-intent-2026-10-20.md#on-reusing-working-components-probing-and-adr-0017-same-day-verbatim).

## Context

DMW calls model APIs with the user's keys on the API-key route (FR-CONN-2). HisQu
already owns a working Python component for this: GTA (`HisQu/GTA`, MIT). Its open
PR #25 gives it a provider-neutral `CompletionRequest`/`CompletionResponse`
contract with native OpenAI Responses, Anthropic, Gemini and KISSKI adapters,
caller-executed tool calls, retries, a shared limiter and capability facts. DMW's
connector began its own TypeScript clients for the same providers, now paused.

Johannes on the choice: "I would have thought we can have no split brain typology
and isntead have one source of truth, clear ownership and work it out." And:
"Molecularity is a design chose we settled on at the very start, with properly
differentiated concerns and ownership levels." NFR-17 makes GTA a pinned,
reused component.

Two layers that both translate provider APIs would split the brain. Each provider
change (caching rules, reasoning state, error shapes, new models) would be learned
and fixed twice, and the two would drift.

## Options

1. **TypeScript clients in the connector.** No Python on the PC. But it duplicates
   GTA's function (against NFR-17), and HisQu's other projects still need GTA, so two
   layers would drift.
2. **GTA moved into the DMW monorepo.** One copy. But GTA stops being its own
   component for OPA, the NER pipeline and other HisQu tools (NFR-12, NFR-17).
3. **Connector rewritten in Python, with GTA in-process.** One language. But it
   discards the TypeScript connector, its ACP agent sessions and its protocol
   (ADR-0005).
4. **GTA as a pinned, separate component, run by the connector as a sidecar
   (chosen).** One provider layer, owned in GTA's repository, used in-process by
   Python callers and over a versioned stdio contract by the connector.

## Decision

Option 4.

- **GTA owns calling LLM provider APIs.** This covers request translation, prompt
  caching, streaming, usage, retries, output budgets, capability discovery and its
  cache, the tool-use probe, and credit and quota status. DMW improves GTA through
  pull requests there.
- **The connector runs a pinned GTA as a local sidecar.** It uses `gta serve --stdio`:
  JSON-RPC 2.0 over newline-delimited JSON, the same framing as ACP. The connector
  reads keys from the OS keychain and passes them per call or per route. GTA keeps
  them in memory only. DMW generates its TypeScript types from the JSON Schema that
  `gta schema export` writes, as it does for its own protocol.
- **The connector keeps** pairing, the turn journal, ACP agent sessions (Claude Code,
  Codex), DMW's MCP tools and the Python tool runtime.
- **In DMW, every model call goes through the connector's GTA sidecar.** Each call
  is recorded in the Thread journal and its provenance.
- **Tool steps stay deterministic and never call providers.** They run in the
  connector's sandbox, which blocks network sockets and holds no credentials
  (ADR-0015). That stays so.
- **Mass extraction is a Workflow.** It issues model steps, many of them and possibly
  batched, through the connector and GTA. It is not a tool that calls an API itself.
- **GTA as a Python library remains for HisQu's other projects** (OPA, the NER
  pipeline). That is where the single source of truth comes from: the same code
  serves every caller.

## Consequences

- API-key routes need Python and `uv` on the PC, beside Node for the connector.
- GTA is a private repository, so installing it needs GitHub access.
- DMW pins a GTA commit on GTA's `dev` integration branch until GTA tags a release.
  The connector and any server-side reader upgrade their pins together.
- The stdio contract is versioned. A breaking change raises its major version, and
  `initialize` rejects a mismatched caller.
- The connector's TypeScript API clients are not continued. The connector
  integration is a separate task.
- A separate process costs about three seconds of start-up per launch, and the
  connector restarts it if it fails.

## Open points

- **Agent sessions move into GTA after MVP 2.** GTA also has its own local CLI
  adapters (Claude Code, Codex, Gemini CLI), which overlap with DMW's ACP agent
  routes. The intended convergence is GTA driving local agents through ACP with the
  official Python SDK (`agent-client-protocol`), replacing its per-CLI adapters over
  time. The connector would then stop driving ACP itself. GTA's stdio contract
  reserves a `session.*` namespace for this:
  - new;
  - prompt with streamed updates;
  - permission requests answered by a caller-supplied policy;
  - cancel and close.

  Nothing is built yet. This needs its own decision against ADR-0019's
  agent-runtime port.
- **Batch completion.** The contract reserves a `batch.*` namespace for bulk
  completions, for example the model steps of a mass-extraction Workflow.

## Acceptance (2026-10-20)

Accepted by Johannes
([verbatim](../sources/johannes-intent-2026-10-20.md#on-accepting-adr-0020-and-modularity-same-day-verbatim)):
"if we regret it later, at least its easy to change as its easier to replace a separated
module or component rather than some hardstuck stuff in the main code base". The costs
were accepted on the condition that they stay as listed, so two guards come with it:

- **Enforced boundary.** A connector check fails when a provider SDK becomes a connector
  dependency, or when connector code outside the GTA client names a provider API host or a
  provider-specific request field. Duplication cannot creep back in unnoticed.
- **Review trigger.** After MVP 2, count the DMW changes that also needed a GTA change
  (contract or behaviour). If that becomes routine rather than occasional, the boundary
  is in the wrong place; revisit this ADR with the numbers.

## Amendment 1 (28 Oct): the server's API-key route

- Status: **built provisionally, awaiting acceptance** (the orchestrator, under Johannes's
  overnight delegation of 28 Oct). Records his revision of FR-CONN-3 on 21 Oct
  ([verbatim](../sources/johannes-intent-2026-10-21.md#server-keys-batching-memory-profiles-source-control-same-morning-verbatim))
  and the proposed requirement amendments under FR-CONN-3 and C-3.
- Besides the connector's GTA sidecar, the server runs the pinned GTA (`gta serve --stdio`) for
  administrator-held API keys under [ADR-0023](0023-server-side-api-key-routes.md) (proposed;
  its lean slice built provisionally). Subscriptions and users' own keys stay on the connector.
  This amends "every model call goes through the connector's GTA sidecar" for that one route.
