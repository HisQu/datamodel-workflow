# ADR-0023: The server calls providers only with administrator-held API keys, for approved users within budgets

- Status: proposed (the lean slice below is built provisionally, awaiting acceptance)
- Date: 2026-10-21 (revised the same day to the lean slice)
- Deciders: Johannes
- Requirements: FR-CONN-2, FR-CONN-3 and C-3 (both to be amended, below), FR-CONN-4,
  FR-CONN-6, FR-CONN-7, NFR-1, NFR-6, NFR-12, NFR-13, NFR-14, NFR-17, C-2. Amends
  [ADR-0020](0020-llm-api-access-through-gta.md) ("every model call goes through the
  connector's GTA sidecar"). Keeps [ADR-0010](0010-account-keychain-in-age-format.md),
  [ADR-0015](0015-tools-run-on-the-hosts-connector.md) and
  [ADR-0019](0019-agent-runtime-port.md) unchanged.
  Detail: [provider-routes.md](../components/provider-routes.md).
  Source: [Johannes, 2026-10-21](../sources/johannes-intent-2026-10-21.md#verbatim)
  ("On D-1", "On KISSKI", "On the server calling providers itself", "On the Gemini free
  tier", "On moving the API tool loop into GTA", "On the effort for server-side keys");
  audit [D-1](../architecture-audit-2026-10-20.md) and
  [AR-1, §9.1](../architecture-audit-2026-10-20.md#91-ar-1-consumer-subscriptions-team-use-and-quotas).

## Context

On 2026-10-20 Johannes kept C-3: every model call leaves from a user's PC. On 2026-10-21
he revised it: "the server can only call through API keys not through a conenctor,
thats the difference, that way we have no trouble with the terms of service and the app
stays functional from the browser at demo stages or for first use." And: "the keys in the
cloud should only be useable for elegable users that were signed off for key use
permission by an admin, that way we can make sure the budgets don't get overrun
immediately." The PC keychain stays. The supplied KISSKI key "was mandated for this use".

The first version of this ADR estimated 12.5 agent-days. Johannes asked why: v1 already
routed models with API keys from the server. The answer: v1 ran one-shot completions
inside its own process. In v2 every agent turn runs on a *host* (a connector) that holds
the Thread live, gets a Thread-scoped MCP token, runs the tool loop, streams progress and
reports one result. The first plan rebuilt that path a second time for the server (a new
hosting kind, a new route kind, a runner, a ledger with three budget layers). This
revision reuses the path instead.

AR-1 found that consumer logins may not answer other people's prompts, while API keys and
organisation contracts are the documented path for multi-user use. The terms fetched on
2026-10-21 are in [provider-routes.md PR-9](../components/provider-routes.md#pr-9--provider-terms).

The server has little memory and no Java (C-2).

## Options

**A. Where server-side turns run**

1. **A headless connector program on the server** (the audit's D-1 proposal). Rejected by
   Johannes: "not through a conenctor". A connector program could also run subscription
   agents, which the terms rule out.
2. **A new server hosting kind** beside connector hosting (this ADR's first version): a
   `server_key` route kind, `host_kind: server`, its own runner and ledger. About 10 to
   12.5 agent-days, and a second copy of dispatch, sessions and results.
3. **The server as a host, in-process.** For each approved user the server keeps one
   *server host*: a connector record of that user, served inside the server process. It
   speaks the existing connector protocol over an in-process socket. It offers only
   `api_key` routes backed by the administrator's keys and runs no agent program. Hosting,
   route choice, dispatch, MCP tokens, results, usage records and the browser's views are
   reused unchanged.

**B. Where the API-key tool loop runs**

1. **A second loop in Python** on the server, beside the connector's TypeScript loop.
   Duplicated (NFR-17).
2. **In GTA** (Johannes: "If thats the best choice for non redundancy yes"). A new
   `completion.tool_loop` method takes the messages, the allowed tools and the Thread's
   MCP endpoint and token, calls the model, calls DMW's MCP tools and repeats. The
   connector and the server both call it.

**C. Keys at rest:** plain configuration values; the age format (ADR-0010); or
AES-256-GCM envelope encryption under a key-encryption key (KEK) held outside MongoDB, as
v1 did (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/connection_secrets.py:28-110`).

**D. Who may use the keys:** every signed-in user (ruled out by Johannes); a project role;
or a key-use grant per user, issued by an account administrator.

## Decision

A3, B2, C3 (AES-GCM), D3.

- **Server keys.** An account administrator adds a key with a name (its route ID), a
  provider API kind (`openai`, `anthropic`, `gemini`, `openai_compatible` with a
  `base_url`) and a `trial_allowed` flag. The server checks it through GTA's model listing
  before storing it. A server key is only ever used as an API key: never a subscription,
  consumer login, agent CLI or ACP.
- **Server hosts.** Issuing a grant pairs a server host for the user (label "DMW server").
  It is online while the grant is active and the vault is unlocked. It reports the routes
  the grant covers, with the models GTA listed, and one permission profile without a
  workspace (`server_dmw_tools`). The user attaches a Thread to it like to any connector.
  Item-tool steps are refused by the existing check (it does not offer `tool_runs/1`),
  so ADR-0015 stands.
- **One provider layer.** The server runs the pinned GTA as `gta serve --stdio`, started
  on the first call and stopped after an idle period. Turns call `completion.tool_loop`,
  which calls DMW's MCP endpoint with the turn's Thread-scoped token, as the connector's
  agents do. The key goes to GTA per call, never in a message or a tool call.
- **Keys at rest.** AES-256-GCM, 96-bit random nonce, associated data
  `dmw-server-key/1|<key id>` (and `dmw-server-host/1|<connector id>` for the server
  host's device key). The KEK is 32 random bytes, base64, in a file outside the database
  (a Docker secret). The configuration names only paths. Without a readable KEK, server
  keys are off and everything else runs.
- **Where a key is readable.** Only in the vault's decrypt call and in GTA's memory. Never
  in a log, a Thread entry, an API response, the browser, an agent's context, MCP traffic
  or an export. The admin page is write-only and shows a four-character hint.
- **Key-use grants.** One grant per user, issued, changed, suspended and revoked only by
  account administrators. States `active`, `suspended`, `revoked`; expiry is a date the
  pure admission function checks. A grant names its routes (or all), an optional budget
  (calls and tokens per month, or in total for a trial) and an optional expiry. A *trial
  grant* is the same record with `kind: trial`: an expiry is required and only
  `trial_allowed` keys count.
- **Budgets.** At `turn.start` the server host reserves the turn's calls
  (`maximum_tool_rounds + 1`) with a conditional update, so two turns cannot both take
  the last budget. After the turn it settles the reported calls and tokens. Unknown token
  counts are charged at a configured estimate, never 0. A refused turn is rejected before
  any provider contact: `permission_denied` with the refusal reason (such as
  `grant_inactive`), or `rate_limited` with reason `server_budget_exhausted`.
- **Who pays** (Johannes, 2026-10-21: "we need to make sure the client sending the message
  pays or its from global pool. Because otherwise it is against the TOS and we can get
  banned"). The user who caused a turn pays: the participant who asked for it, else the
  author of the message it answers, else, for an automatic Workflow step, the host. Their
  own grant pays; else the installation's **pool**, one grant without a user that an
  administrator opens with its own budget; else the turn is refused (`no_payer`). The host
  pays for another participant's turn only where an administrator marked the key
  `host_pays_allowed` (the provider's terms allow it; off by default) **and** the Thread's
  host turned on `host_pays_server_keys` (off by default). Every usage record names its
  payer (`own`, `host` or `pool`, the user and the grant).

```mermaid
flowchart LR
  B[Browser user] -->|attach Thread to<br/>'DMW server'| TH[Threads: hosting, dispatch,<br/>results unchanged]
  TH -->|turn.start over<br/>in-process socket| SH[Server host<br/>admission, budget]
  SH -->|refused| RJ[turn.rejected]
  SH -->|completion.tool_loop<br/>key per call| GTA[GTA sidecar]
  GTA -->|tools/list, tools/call<br/>Thread-scoped token| MCP[DMW MCP endpoint]
  GTA --> P[Provider APIs]
  V[Key vault<br/>AES-GCM, KEK file] --> SH
  A[Account administrator] -->|keys, grants| V
  SH -->|turn.finished, usage| TH
```

## Consequences

- DMW works from the browser for approved users: free chat and Workflow agent steps with
  DMW's tools. Item-tool steps, local workspaces, subscription agents and local derived
  data still need the user's own connector.
- The installation pays for server-key usage; grants and budgets become administrator
  work. A user's connector list shows "DMW server" beside their PCs.
- The server gains one optional process (GTA) while server keys are in use. Its memory is
  measured in [provider-routes.md](../components/provider-routes.md#pr-1--where-turns-run-the-server-host).
- GTA gains `completion.tool_loop` (contract 1.2.0). Until the connector moves onto it,
  its TypeScript loop stays: one follow-up removes it.
- Losing the KEK file means entering the keys again. It is backed up apart from MongoDB.
- ADR-0020's sentence "in DMW, every model call goes through the connector's GTA sidecar"
  becomes "through a GTA sidecar: the connector's or the server's".
- Revoking a key in DMW does not revoke it at the provider. The admin page says so.

## Build plan (lean slice)

| # | Step | Agent-days |
|---|---|---|
| 1 | GTA: `completion.tool_loop` with an MCP client, contract 1.2.0, tests (local branch, PR by Johannes) | 0.5 |
| 2 | Server: key vault, server keys and grants (records, state machine, pure admission, budget reserve and settle) | 0.5 |
| 3 | Server: GTA client (stdio, idle stop), server host (in-process socket, signed authentication, report, turns) | 0.75 |
| 4 | Admin API and admin page (keys, grants, usage) in their own folders | 0.5 |
| 5 | Tests: canary-key leak, refusal, budget stop, end-to-end turn with real GTA and a fake provider | 0.5 |

About 2.75 agent-days, against 12.5. After the slice, each about 0.25 to 0.5 days: the
connector moves onto `completion.tool_loop`; the server's GTA in the Docker image; batches
hold through `RouteBudget` at a grant's reset; grant events in the permission history
(Q-67); trial invitations; per-key installation caps. Everything is "built provisionally,
awaiting acceptance" until Johannes accepts this ADR.

## Resolved open points (Johannes, 2026-10-21)

- **The server host:** accepted ("connector running on server kinda, but you can set it
  up responsibly").
- **Who pays in shared Threads:** the sender or the pool; host-pays only where the
  provider allows it and the Thread opts in (above).
- **GTA:** `completion.tool_loop` merged into GTA's `dev` and pinned by the connector and
  the server ("The dev branch of GTA is all yours").

- **Gemini:** server keys only on billed Cloud projects. People who want the free tier
  bring their own key to their connector, with guidance.
- **KISSKI:** for the research group only, never `trial_allowed`.
- **Who grants:** account administrators only, for now.
- **Trials:** yes, as trial grants.
