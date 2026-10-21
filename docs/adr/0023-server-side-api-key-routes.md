# ADR-0023: The server calls providers only with administrator-held API keys, for approved users within budgets

- Status: proposed
- Date: 2026-10-21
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
  tier"); audit [D-1](../architecture-audit-2026-10-20.md) and
  [AR-1, §9.1](../architecture-audit-2026-10-20.md#91-ar-1-consumer-subscriptions-team-use-and-quotas).

## Context

On 2026-10-20 Johannes kept C-3: every model call leaves from a user's PC. On 2026-10-21
he revised it: "the server can only call through API keys not through a conenctor,
thats the difference, that way we have no trouble with the terms of service and the app
stays functional from the browser at demo stages or for first use." And: "the keys in the
cloud should only be useable for elegable users that were signed off for key use
permission by an admin, that way we can make sure the budgets don't get overrun
immediately." The PC keychain stays. The supplied KISSKI key "was mandated for this use".
He asks whether people who only want a quick demo can be approved for that.

AR-1 found that consumer logins may not answer other people's prompts, while API keys and
organisation contracts are the documented path for multi-user use. The terms fetched on
2026-10-21 are in [provider-routes.md PR-9](../components/provider-routes.md#pr-9--provider-terms).

The server has little memory and no Java (C-2). Once keys are stored and grants issued,
the storage format, the permission model and the usage ledger are hard to change.

## Options

**A. Where server-side calls run**

1. **A headless connector on the server** (the audit's D-1 proposal). Rejected by
   Johannes: "not through a conenctor".
2. **GTA in the server process,** as a Python library. No extra process, no start-up
   delay. But provider SDKs enter the server's dependencies (NFR-12). Provider errors and
   tracebacks are raised inside the process that writes logs and answers the browser.
   And a hung provider call shares the event loop.
3. **GTA as a sidecar of the server** (`gta serve --stdio`, the contract the connector
   already uses), started on demand and stopped when idle. It costs one Python process
   while in use and about 3 s to start. Keys, provider SDKs and crashes stay out of the
   server process.

**B. Keys at rest**

1. **Plain values in the server's configuration or environment.** Simple. But keys end up
   in compose files, process listings and backups, there is no rotation without a restart,
   and they cannot be entered from the admin page.
2. **The age format with a server identity** (as ADR-0010). One format in DMW. But age has
   no associated data, so a ciphertext could be moved between records unnoticed.
3. **Envelope encryption with AES-256-GCM** (`cryptography`, already a server dependency).
   A versioned key-encryption key sits outside the database, and associated data binds
   each ciphertext to its record. v1 did the same
   (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/connection_secrets.py:28-110`).

**C. Who may use the keys**

1. **Every signed-in user.** Ruled out by Johannes.
2. **A project role.** Project administrators would hand out the installation's budget.
3. **A key-use grant per user, issued by an account administrator,** optionally limited to
   projects and routes, with its own budget and expiry. A trial grant is the same record
   with a smaller budget, a short expiry and only trial-enabled routes.

## Decision

A3, B3, C3.

- **Server routes.** A server route has a name, a provider API kind (`openai`,
  `anthropic`, `gemini`, `openai_compatible` with a `base_url`) and a key. Only an account
  administrator creates, rotates and revokes routes and keys. A server route only ever
  calls a provider API with an API key. It never uses a subscription, a consumer login, an
  agent CLI or ACP.
- **One provider layer.** Server routes call GTA, as connector routes do (ADR-0020). GTA
  runs as a sidecar of the server, started on the first server-route call and stopped
  after an idle period. Server code never names a provider host or request field. The
  connector's boundary check is extended to the server.
- **Keys at rest.** Each key version is encrypted with AES-256-GCM under the active
  key-encryption key (KEK). Associated data: `dmw-server-key/1|<route id>|<key version
  id>`. The KEK is 32 random bytes in a file outside the database (a Docker secret). The
  configuration names only the path. Several KEKs may be listed, by ID, so rotation needs
  no downtime. Without a KEK file, server routes are off and everything else runs.
- **Where a key is readable.** Plaintext exists only in the vault's decrypt call, for as
  long as it takes to pass it to GTA in `initialize`, and inside GTA's memory. It never
  enters a log, a Thread entry, an API response, the browser, an agent's context, MCP
  traffic, an export or a backup in clear. The admin page is write-only. It shows the
  route, the provider, a hint (the last four characters, as the providers' own consoles
  show, so the administrator can find the key there to revoke it), the times and the
  status.
- **Key-use grants.** A new grant record in module A, with an explicit state machine
  (`active`, `suspended`, `exhausted`, `expired`, `revoked`). Each grant names a user, the
  routes (or all routes) and the projects (or all projects), a budget, an optional expiry,
  and its kind (`standard` or `trial`). Grants are recorded in the permission history
  (Q-67). A pure function decides admission.
- **Trial grants: yes** (Johannes's demo question). An administrator approves a person for
  a demo, typically through a trial invitation. The person gets a trial grant with a small
  budget and an expiry, on routes the administrator marked `trial_allowed`. Self-service
  trials without an administrator are ruled out.
- **Budgets.** Limits count calls and tokens; cost counts only where the provider reports
  it (Q-50; no price tables). Usage is reserved when a turn is admitted and settled from
  GTA's usage afterwards. Unknown usage stays charged at the reservation, never 0. Three
  layers apply: the route's quota (provider rate limits and an installation cap), the
  user's grant, and an optional project cap per route. A project cap only narrows. At a
  limit no call starts. An interactive turn is blocked with the reset time, and a batch
  holds through the existing `RouteBudget` seam.
- **Routing.** A route is chosen per Thread or step (FR-CONN-2), now from three kinds:
  `agent` and `api_key` on the host's connector, and `server_key` on the server. A Thread
  can be hosted by the server. Its agent turns then run on server routes with DMW's MCP
  tools only. Item-tool steps and PC workspaces still need a connector (ADR-0015 stands).
  The user charged for a turn is the user who caused it. That user must hold a grant, so
  in a shared Thread each participant's server-route turns are charged to that
  participant (consistent with Q-101).

```mermaid
flowchart LR
  B[Browser user] -->|message, step| TH[Threads runner]
  TH --> RS{Route of the turn}
  RS -->|agent / api_key| HUB[Connector hub] --> CON[Host's connector<br/>own subscription or own key]
  RS -->|server_key| ADM[Admission:<br/>grant, budgets]
  ADM -->|refused| BLK[blocked: reason, reset time]
  ADM -->|reserved| SR[Server route runner<br/>session, tool loop]
  SR -->|DMW MCP tools, Thread-scoped token| MCP[MCP endpoint]
  SR -->|JSON-RPC stdio| GTA[GTA sidecar<br/>keys in memory only]
  V[Key vault<br/>AES-GCM, KEK file] -->|initialize only| GTA
  GTA --> P[Provider APIs<br/>Anthropic, OpenAI, Gemini, KISSKI]
  SR -->|usage| L[Usage ledger<br/>reserve, settle]
  A[Account administrator] -->|keys, grants, caps| V & ADM
```

## Consequences

- DMW works from the browser for approved users: free chat, Workflow agent steps with
  DMW's tools, built-in checks. Item-tool steps, local workspaces, subscription agents and
  local derived data still need a connector.
- The installation pays for server-route usage, so budgets and grants become
  administrator work. The admin page shows each key's and grant's usage.
- The server gains one optional process (GTA) while server routes are in use. Its memory
  must be measured before sign-off (C-2, NFR-10). GTA's pin is shared by the connector and
  the server, and both upgrade together (ADR-0020).
- Losing the KEK file means entering the keys again. It is backed up separately from
  MongoDB.
- ADR-0020's sentence "in DMW, every model call goes through the connector's GTA sidecar"
  becomes "through a GTA sidecar: the connector's or the server's".
- The connector's API-key session and tool loop (CN-6) is needed on the server too. To keep
  one loop, the proposal is to move it into GTA's reserved `session.*` namespace, so both
  callers use it (open point 3 in provider-routes.md).
- Revoking a key in DMW does not revoke it at the provider. The admin page says so, and
  links to the provider's console.

## Open points

Gemini's free tier against the terms for EEA users, KISSKI for trials, where the tool loop
lives, and whether grants may be project-scoped by project administrators. See
[provider-routes.md, Open points](../components/provider-routes.md#open-points).
