# PR · Server provider routes

Status: proposed design for [ADR-0023](../adr/0023-server-side-api-key-routes.md), not built
· Owner: module C (`dmw.threads.provider_routes`) for routes, keys, the GTA gateway, the
runner and the usage ledger; module A for key-use grants · Container: DMW server ·
Language: Python

## Responsibility

Let approved users run model turns from the browser. The turns use API keys that an
administrator set up on the server, within budgets. Keys stay unreadable everywhere
except inside GTA's memory.

## Satisfies

FR-CONN-3, C-3 and NFR-6 as proposed for amendment ([below](#proposed-requirement-text)),
FR-CONN-2 (route per Thread or step), FR-CONN-6 (capabilities), FR-CONN-7 (usage), NFR-1
(first use from the browser), NFR-13 and NFR-14 (one owner per setting), NFR-17 (GTA
reused). Source: [Johannes, 2026-10-21](../sources/johannes-intent-2026-10-21.md#verbatim).

## Owns

| Record | Collection | Owner | Content |
|---|---|---|---|
| Server route | `provider_routes` | C | name, API kind, `base_url`, models, quotas, installation cap, `trial_allowed`, state, revision |
| Key version | `provider_route_keys` | C | route, version ID, ciphertext, nonce, KEK ID, hint, added by, times, state |
| Key-use grant | `accounts_key_grants` | A | user, kind, routes, projects, budget, expiry, state, issued by, revision |
| Usage ledger | `provider_usage_ledger` | C | one reservation and one settlement per turn: grant, route, key version, project, user, calls, tokens, cost if reported |
| Budget counters | `provider_budget_counters` | C | derived sums per (layer, subject, period); can be rebuilt from the ledger |

Not owned: the turn state machine and the Thread log (threads T-1 to T-11), DMW's tools
(MCP endpoint), provider translation (GTA, ADR-0020), users' own keys (connector CN-9,
CN-10).

## PR-1 · Where calls run: GTA as a server sidecar

- The server starts a pinned GTA as `gta serve --stdio`, with the same versioned contract
  the connector uses (ADR-0020). It starts on the first server-route call and stops after
  `idle_stop_seconds` without one. No resident memory goes to it while unused (C-2).
- One GTA pin for the connector and the server. A check fails when the two differ.
- `GtaGateway` is an explicit state machine (`stopped → starting → ready → stopping`;
  `ready → restarting` after a crash, with back-off; `failed`), like the connector's
  `GtaSidecar`.
- Server code names no provider host and no provider request field. The connector's
  `check-provider-boundary` rule gets a server twin in `just check`.
- **To measure before sign-off:** GTA's resident memory with the four providers' extras
  loaded, and the start time on the server.

## PR-2 · Keys at rest, rotation and revocation

- **Envelope encryption.** Each key version is encrypted with AES-256-GCM
  (`cryptography`'s `AESGCM`) under the active key-encryption key (KEK). The nonce is
  96 random bits. The associated data is
  `dmw-server-key/1|<route id>|<key version id>`, so a ciphertext moved to another record
  fails to decrypt. v1 used the same construction for personal keys
  (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/connection_secrets.py:28-110`).
- **The KEK** is 32 random bytes, base64, in a file outside MongoDB: a Docker secret
  (`/run/secrets/…`) or a 0600 file. The configuration names only file paths by KEK ID
  (`key_encryption_key_files`) and the active ID. A file is used rather than an
  environment variable because environment variables show up in process listings,
  crash reports and `docker inspect`. The configuration check reports "present" or
  "missing", never a value. Without a readable active KEK, server routes are `unavailable`
  and the rest of the server runs.
- **Backups.** MongoDB backups hold ciphertext only. The KEK is backed up on its own
  (the operator's password manager). A lost KEK means entering the keys again.
- **Adding a key** (account administrator, web page or API, HTTPS or loopback only, with
  the password entered again within the last `recent_authentication_seconds`). The server
  sends the key to GTA's route status and model listing, which are both free, as the
  connector's `keys set` does. It stores the key only if the provider accepts it (`ok`,
  `rate_limited` or `insufficient_credits`). The response carries the route, the version
  and the hint, never the key.
- **Rotation.** A new key version is added to the same route and becomes active. New
  turns use it. Turns already running finish on the old version, which is then retired
  and its ciphertext deleted.
- **Revocation (compromise).** The version's ciphertext is deleted at once and GTA is
  re-initialised without it. Turns in flight end as `failed`, and those that may have
  reached the provider wait for an explicit retry (T-11). The page reminds the
  administrator to revoke the key at the provider too, since DMW cannot.
- **KEK rotation.** Add the new KEK file, make it active, run
  `dmw admin provider-keys rekey`. It re-encrypts every version with conditional writes.
  Then remove the old file.

## PR-3 · Where a key may never appear

| Place | How it is kept out |
|---|---|
| Server log, GTA's stderr | Keys are typed as `SecretStr` from the request body to the vault. GTA's stderr passes through the server's redaction (T-16 patterns). Problems carry GTA's `gta_code`, never provider text (CN-6). |
| Thread entries, exports | Turn results carry route ID, key version ID and usage only. T-16's patterns run on every result. |
| API responses, browser | No response model has a key field. A schema test enforces it. |
| Agent context, MCP traffic | The key goes from the vault to GTA in `initialize` only. Tool calls go to the MCP endpoint with a Thread-scoped DMW token. |
| Connectors | Server keys are never sent over the connector protocol. |

## PR-4 · Permissions: who may add keys, who may use them

- **New installation actions** (permissions.py): `MANAGE_PROVIDER_ROUTES` (routes, keys,
  quotas, caps) and `MANAGE_KEY_GRANTS`. Both are for account administrators only and
  can't be granted to members through `MemberPermissions`.
- **Key-use grant.** Fields: `user_id`, `kind` (`standard` or `trial`), `routes` (a list
  or all), `projects` (a list or all), `budget` (PR-5), `expires_at` (optional for
  standard grants, required for trial grants), `issued_by`, `state`. One active grant per
  user and kind. Every change is a permission event (`key_grant_issued`, `…_suspended`,
  `…_resumed`, `…_revoked`, `…_expired`, `…_exhausted`; Q-67).

```mermaid
stateDiagram-v2
  [*] --> active: issue
  active --> suspended: suspend
  suspended --> active: resume
  active --> exhausted: total budget used (trial)
  exhausted --> active: raise budget
  active --> expired: expires_at passed
  expired --> active: extend
  active --> revoked: revoke
  suspended --> revoked: revoke
  exhausted --> revoked: revoke
  expired --> revoked: revoke
  revoked --> [*]
```

- **Admission is pure:** `admit_server_turn(principal, grant, route, project_id, now) →
  Admitted | Refused(reason)`. It reads no database and no clock. It checks that the
  account is active, the grant is active and not expired, the route and project are
  covered, and, for a trial grant, that the route is `trial_allowed`. Project
  membership is checked as for any turn.
- **Trial grants (Johannes's demo question): recommended yes.** An administrator creates
  a *trial invitation*: the existing invitation with a trial grant attached, issued on
  acceptance. The defaults (configurable) are 14 days, 100 calls and 300,000 tokens in
  total, on `trial_allowed` routes only. When it is used up or expires, the person keeps
  their account and can still use their own connector. No self-service trial without an
  administrator. A demo project with published or fictional content is the
  administrator's choice, through ordinary membership.

## PR-5 · Budgets and usage

- **Units** (Q-50, v1 V1-K13): calls and tokens (input + output, with reasoning tokens
  counted as output). Cost is counted only where GTA reports it. DMW keeps no price
  tables. A cost limit can only be set on a route that reports cost.
- **Layers.** Every layer must allow the call:
  1. **Route quota**, declared by the administrator per server route:
     `requests_per_minute/hour/day/month` and an installation cap per month. Where GTA
     reports the provider's own rate-limit status (KISSKI's `x-ratelimit-remaining-*`),
     that is used too.
  2. **Grant budget**: per day and per month for standard grants, in total for trials.
  3. **Project cap** per route (optional): only narrows; it never widens a grant.
- **Reserve, then settle.** At admission, the turn reserves one call per provider
  request it may make (`maximum_tool_rounds` + 1). It also reserves its output limit for
  each, plus its input estimate (GTA's token count where offered, otherwise characters ÷
  `characters_per_token_estimate`). The reservation is a conditional `$inc` on every
  layer's counter, so two concurrent turns cannot both take the last budget. After the
  turn, the settlement replaces the reservation with GTA's reported usage. Where usage is
  unknown, the reservation stays charged, never 0. The ledger is insert-only and keyed by
  turn ID, so a repeated settlement is a no-op.
- **At the limit.** No call starts. An interactive turn is not requested. The runner
  records `blocked` with `server_budget_exhausted` (layer, subject, `resets_at`), and the
  Thread offers the user's connector routes. A batch holds: `RouteBudget.next_call_at`
  returns the reset time. Its first parameter generalises from `connector_id` to the
  route's owner (connector or server). An exhausted trial pauses its batch instead of
  holding it. Reservations already made complete, so a turn is never cut off in the
  middle by a budget.
- **Usage records** reuse T-12's `UsageRecord`. New fields: `route_kind: server_key`,
  `server_route_id`, `key_version_id`, `grant_id`, `charged_user`. Sums per key, user and
  project are queries on the ledger. The admin page shows them.

## PR-6 · Routing

- **Route kinds:** `agent` (the host's connector, the user's subscription), `api_key`
  (the host's connector, the user's own key), `server_key` (the server, an administrator's
  key). A route is chosen per Thread or step (FR-CONN-2). Route options (CAP-3) list the
  server routes the user's grant covers beside the connector's routes. Each option shows
  whose key and whose budget it uses.
- **Default order:** the user's own connector routes when their connector is online, then
  server routes. This keeps the shared budgets for those who have no connector.
- **Capabilities** of server routes come from the server's GTA listing and probe. They are
  stored as a report of the `server` owner (ADR-0017). Overrides gain the route kind
  `server_key`.
- **Server hosting.** A user without a connector starts or takes over a Thread as host
  with `host_kind: server` (a `hosting_changed` entry). Such a Thread is live while the
  server runs. Attaching a connector later makes it an ordinary connector-hosted Thread.
  Sessions are caches (T-5), so nothing is lost.
- **Who is charged:** the user who caused the turn. For `reply` turns that is the author
  of the addressing message. For automatic steps, the user whose action completed the
  previous step or started the Workflow. For batches, the starter. For reruns and
  `on_request` steps, the requester. This user is recorded in the turn request as
  `charged_user` and must hold a grant. In a shared Thread each participant is charged for
  their own server-route turns. A participant without a grant uses their own connector
  (Q-101).
- **Batches** on a server route run without any PC awake. That gives mass extraction a
  home, limited by the route quota (KISSKI's documented example: 10 per minute, 400 per
  day, 3,000 per month).

## PR-7 · Agents with tools on a server route

- The server route runner runs GTA's API-key session (history, tool loop, prompt cache
  key per Thread), as CN-6 describes for the connector. Where that loop lives is open
  point 3.
- Tools are DMW's MCP tools only, under a Thread-scoped token from the MCP endpoint. Calls
  go through the same handler and scope checks as a connector's calls, in process. There
  is no workspace, no file system, no shell and no fetch. This is a fixed profile, the
  server equivalent of `dmw_tools_only`.
- Skills reach the model through DMW's MCP (read skill), not by folder sync (ADR-0016).
- Item-tool steps never run on the server (ADR-0015). In a server-hosted Thread they are
  `blocked` with `connector_required` until a connector is attached. Built-in tools (the
  checks) run on the server as before.

## PR-8 · What a browser-only user can do

| Can | Cannot |
|---|---|
| Free chat in a Thread on a granted server route | Use their own subscription (Claude Code, Codex, Gemini CLI) |
| Workflow agent steps with DMW's MCP tools and skills through MCP | Run item-tool steps (ADR-0015) |
| Built-in checks, reviews, curation, everything without a model | Give an agent a local folder or workspace |
| Start a batch on a server route, within quota | Use local derived data and indexes (ADR-0018) |
| See their own usage and remaining budget | See or export any server key |

## PR-9 · Provider terms

Fetched 2026-10-21 unless stated. Johannes's legal reading is not replaced by this table.

| Provider | What the terms say | What an organisation key may serve | Status |
|---|---|---|---|
| Anthropic API | [Commercial Terms](https://www.anthropic.com/legal/commercial-terms) (effective 2025-06-17): A.1 allows using the Services "to power products and services Customer makes available to its own customers and end users"; D.5 "Customer is responsible for all activity under its account"; D.4 no resale "except as expressly approved"; B "Anthropic may not train models on Customer Content". | Approved DMW users, including trial users, under the installation's account. | Usage Policy not fetched: to verify. |
| OpenAI API | Services Agreement §1.1 permits Customer Applications for End Users (citation audit LIT-903, read 2026-10-20). The page returned 403 on 2026-10-21. [Production best practices](https://developers.openai.com/api/docs/guides/production-best-practices): set key expiry, project spend and rate limits, service-account keys. | Approved DMW users. Use a dedicated OpenAI project with a spend limit and a service-account key. | Current §1.1 text and data use: to verify. |
| Gemini API | [Additional Terms](https://ai.google.dev/gemini-api/terms) (effective 2026-03-23): "You may use only Paid Services when making API Clients available to users in the European Economic Area" (also Switzerland, UK). In the EEA the Paid data terms apply to unpaid quota too. "Do not submit sensitive, confidential, or personal information to the Unpaid Services." The API counts as paid "only when accessing the API through a Cloud Project associated with an active billing account." Users must be 18 or older. | Approved DMW users **only on a billing-enabled Cloud project**. A free-tier key may not serve DMW's EEA users. Google will not train on the data either way in the EEA. | Key-sharing clause in the Google APIs Terms: to verify. Conflicts with Johannes's free-tier wish: open point 1. |
| KISSKI (GWDG SAIA) | [SAIA docs](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html): "DO NOT share your API key with other users!"; the key is booked with a form stating "your credentials and intentions"; example limits 10/min, 200/h, 400/day, 3,000/month. KISSKI terms v2 (2024-04-03, citation audit LIT-919): non-commercial research only, no personal data, a usage report. | The server route keeps the key unshared, since no user ever sees it. Serving the group rests on the application, which Johannes says mandated this use. | Application text naming DMW's group use: to verify. Trials: open point 2. |

## Configuration

`[provider_routes]` in `kernel/configuration_defaults.toml` (one owner, NFR-13/14):
`key_encryption_key_files` (ID → path, empty by default), `active_key_encryption_key`,
`idle_stop_seconds` (600), `recent_authentication_seconds` (600),
`characters_per_token_estimate` (3), `[provider_routes.trial]` `days` (14), `calls` (100),
`tokens` (300000). Routes, quotas, caps and grants are records, not configuration.

## Testing

- **Pure:** the admission table (each refusal reason); the grant state machine; budget
  arithmetic (reserve, settle, unknown stays charged, project only narrows, periods roll
  over); the charged-user rule per turn kind.
- **Vault:** round trip; a ciphertext moved to another record fails; KEK rotation; a
  missing KEK turns routes `unavailable` and leaves the server up.
- **End to end with the real pinned GTA** against a local fake OpenAI-compatible server,
  as the connector's tests do. Cases: a server-route turn with an MCP tool call and
  cached tokens; a rate limit that holds a batch until the window opens; a refused key;
  insufficient credits; two concurrent turns racing for the last budget (one admitted).
- **Key-leak test.** A canary key (`sk-dmwcanary-<random>`). The fake provider echoes it
  in an error body and an `Authorization` header dump, to simulate a provider leak.
  The test runs add, validate, rotate, revoke, a tool turn, a failed turn, a batch, an
  export and the admin listing. It captures server logs, GTA's stderr, every HTTP
  response, every WebSocket frame to browsers and connectors, every MCP request and
  response, Thread exports, and a dump of every MongoDB collection (ciphertext fields
  excluded). It asserts the canary is absent as raw text, base64, hex and URL-encoded,
  and as any 12-character substring. Only the four-character hint may appear.
- **Permissions:** a member cannot add keys or grants; no grant gives
  `server_route_not_granted`; a trial cannot use a route that is not `trial_allowed`; an
  expired trial is refused at the expiry instant.
- **Schema:** no response model in the OpenAPI document has a key field.

## Build plan

| # | Step | Agent-days |
|---|---|---|
| 1 | GTA: API-key `session.*` with caller-executed tool calls (PR in GTA); connector moves onto it (open point 3) | 2.5 |
| 2 | Module A: grant domain, state machine, admission function, actions, permission events, trial invitations, admin API | 1.5 |
| 3 | Vault and route records, write-only admin API, KEK loading and `rekey`, key validation through GTA | 1.5 |
| 4 | Server GTA gateway: lifecycle, idle stop, shared pin check, server boundary check, memory measurement | 1 |
| 5 | Server route runner: `server_key` route kind, server hosting, charged user, in-process MCP with a scoped token, problems | 2 |
| 6 | Ledger and budgets: reserve and settle, counters, `RouteBudget` for server routes, batch hold and pause | 1.5 |
| 7 | Web app: admin page (routes, keys, grants, usage), route picker, blocked messages with reset time | 1.5 |
| 8 | Key-leak test, docs, carry-over row for v1's keyring | 1 |

About 12.5 agent-days. Without step 1, with a Python tool loop on the server instead,
about 10.5. Steps 2 and 3 can run in parallel, then 4 to 6, then 7. Everything is "built
provisionally, awaiting acceptance" until Johannes accepts ADR-0023.

## Proposed requirement text

For Johannes to accept. Not yet applied to [requirements.md](../requirements.md).

| ID | Text | Acceptance |
|---|---|---|
| FR-CONN-3 (replaces) | Provider traffic leaves from the user's PC through their connector, or from the DMW server through a server route. A server route uses an API key that an account administrator set up, for users an administrator approved. The server never uses a subscription or consumer login and never runs an agent program. | With the connector offline, a user without a key-use grant causes no model call. A granted user's turn runs on a server route and records route, key version and charged user. |
| FR-CONN-4 (amends) | Users' own keys stay on the PC by default, optionally in the end-to-end encrypted account keychain. Server keys are separate: encrypted at rest under a key held outside the database, readable only inside the server's provider layer. | The server can read no user's key. A database dump alone yields no readable server key. |
| FR-CONN-8 (new) | Account administrators grant key use per user, optionally per project and route, with a budget and an expiry. A trial grant gives a small budget for a short time on routes marked for trials. | A user without an active grant is refused before any provider contact. An expired or used-up trial is refused. |
| FR-CONN-9 (new) | Budgets per server route, per grant and per project, in calls and tokens, and cost where reported. Usage is reserved before a turn and settled after. At a limit no call starts; batches hold until the limit resets. | Two concurrent turns cannot overspend the last budget. Unknown usage is never counted as 0. |
| C-3 (replaces) | Model calls go from users' PCs with their own subscriptions and keys, or from the DMW server with administrator-held API keys only, for approved users within budgets. | Reason: the providers' terms (AR-1), and DMW must work from the browser at demo stage and for first use. |
| NFR-6 (amends acceptance) | No leaked keys. | No user key is readable on the server. Server keys are readable only with the key-encryption key kept outside the database. No key appears in logs, Threads, exports, API responses or MCP traffic. |

Architecture §1's driver "Model calls only from users' PCs" and §2's context diagram need
the matching change once this is accepted.

## Open points

1. **Gemini's free tier.** The Gemini terms allow only Paid Services when serving users in
   the EEA, and in the EEA Google does not train on the data even on free quota.
   **Proposal:** a Gemini server route only on a billing-enabled Cloud project with a low
   budget alert. Use the free tier only for an administrator's own tests, never as a
   server route.
2. **KISSKI for trials.** The KISSKI terms are non-commercial research only, and the
   application states the intended use. **Proposal:** the KISSKI route serves standard
   grants for the RG group. It is not `trial_allowed` unless the application covers
   demos for outside researchers. Trials use a paid route.
3. **Where the API-key tool loop lives.** The server needs CN-6's session and tool loop.
   **Proposal:** move it into GTA's reserved `session.*` namespace (a GTA PR), and have
   the connector and the server both use it, so there is one loop (NFR-17). The
   alternative is a second loop in Python with shared conformance fixtures: 2 days
   faster, but duplicated.
4. **Project-level grants.** Only account administrators grant key use. **Proposal:** keep
   it so for the MVP. Later, an administrator may give a project a budget that its
   project administrators hand out to members.
