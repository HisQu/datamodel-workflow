# PR · Server provider routes

Status: proposed design for [ADR-0023](../adr/0023-server-side-api-key-routes.md); the lean
slice is built provisionally, awaiting acceptance; revised for MA-C4 on 2026-10-28 · Owner:
module C (`dmw.threads.server_keys`) for server keys, their budgets, the GTA client, the
server hosts and the providers' spend; module A keeps who may manage them
(`Action.MANAGE_SERVER_KEYS`) and who may use them (`Action.USE_SERVER_KEYS`, the group
permission "Run agents on the server's API keys") · Container: DMW server · Language: Python

## Responsibility

Let the members of the groups a project names run LLM turns from the browser
(Johannes, 2026-10-28: "only users that were added in the project settings to a group of
people who are allowed to use paid server tokens with the servers API keys can use the
Server"). The turns use API keys that an account administrator set up on the server, each
within its monthly budget. Keys stay unreadable everywhere except inside GTA's memory.

## Satisfies

FR-CONN-3, C-3 and NFR-6 as proposed for amendment ([below](#proposed-requirement-text)),
FR-CONN-2 (route per Thread or step), FR-CONN-6 (capabilities), FR-CONN-7 (usage), NFR-1
(first use from the browser), NFR-13 and NFR-14 (one owner per setting), NFR-17 (GTA
reused, one tool loop). Source: [Johannes, 2026-10-21](../sources/johannes-intent-2026-10-21.md#verbatim).

## Why the first plan was expensive

v1 called GTA as a library inside its server for one-shot completions, with keys from an
environment keyring (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/provider.py`,
`connection_secrets.py`). v2 has no such call site: every agent turn runs on a *host*. The
host holds the Thread live, receives `turn.start`, gets a Thread-scoped MCP token, runs
the tool loop, streams progress and reports one `turn.finished` with usage. The first
plan (12.5 agent-days) built a second hosting kind for the server beside that path. The
lean slice makes the server one more host on the same path.

## Owns

| Record | Collection | Content |
|---|---|---|
| Server key | `threads_server_keys` | route ID, API kind, `base_url`, LLMs listed by GTA, ciphertext, nonce, KEK ID, hint, budget (calls and tokens per month), usage counters for the current month, added by, times, state (`active`, `revoked`), revision |
| Server host | `threads_server_hosts` | one per person: the connector ID and the sealed device key, paired at |

`threads_server_key_grants` (per-user grants and the pool) is retired since 2026-10-28 and
no longer read; keys stored before then read their `trial_allowed` and `host_pays_allowed`
flags away and have no budget.

Not owned: the turn state machine and the Thread log (threads T-1 to T-11), hosting and
dispatch (threads), DMW's tools (MCP endpoint), provider translation and the tool loop
(GTA, ADR-0020), connector records and their authentication (module A), users' own keys
(connector CN-9, CN-10).

## PR-1 · Where turns run: the server host

- **One server host per person who may use the keys.** The first time module A lets a
  person use the keys in some project (`ServerKeyUsers.everyone`), the server pairs a
  connector for them through module A's pairing service (label "DMW server", platform
  `server`), with an Ed25519 device key that the vault seals. The server serves it in-process: an
  in-process socket pair connects it to the connector hub, and it signs the hub's
  challenge like any connector. The hub, hosting, dispatch, sessions, MCP tokens, results
  and presence are unchanged.
- **Online** while some project still lets the person use the keys and the vault is
  unlocked; the hosts are matched to the projects' rules every 30 seconds and whenever a
  key changes. Otherwise offline, not revoked: Threads attached to it wait, and the
  connector stays the person's.
- **It follows the grant, not its device** (PRV-178). A password change or reset revokes
  every connector of the account, the host's device too, and a person or an administrator
  can revoke it by hand. While the grant holds, the next sync finds the device revoked,
  pairs a new one and replaces the host's record in one conditional write; so a revoke by
  hand is undone in that the host is available again, under a new connector ID. A Run that
  was live on the old device is saved with no connector attached, as on any revoke; its host
  continues it as any saved Run, by choosing where it runs, where the server host is offered
  among their online connectors. Each new pairing leaves the old device's record, revoked; the Connectors page
  lists active devices only. The host counts toward `maximum_connectors_per_user`: a
  person with that many active PCs gets no host until one is revoked.
- **Report.** `api_routes` lists every active server key, with the LLMs GTA listed when
  the key was added; who may run on them is checked per turn (PR-4). One
  profile, `server_dmw_tools`: no workspace; read, write, execute and fetch denied. No
  agents. Features: every input purpose's (`step_instructions/1`), since the host is of the
  server's release; no tool feature, so tool turns fail with `tool_runtime_unavailable`
  (ADR-0015).
- **Turns.** On `turn.start` the host checks the input digest, admits and reserves
  (PR-4, PR-5), sends `turn.accepted`, runs GTA's `completion.tool_loop` (PR-7), streams
  text and tool progress, settles the budget and sends `turn.finished`. `turn.cancel`
  cancels the GTA request, however often it comes, and nothing else: the settlement and
  the result always follow. A refused turn gets `turn.rejected`, not retriable. A turn
  cancelled while it is admitted lets the admission end, releases what it reserved and
  finishes `cancelled` with `provider_contact: none`, since a `cancelling` turn's record
  ends only on a result.
- **Sessions.** The host keeps each agent session's message history in memory, as the
  connector does. After a server restart a `continue` turn finds no session and fails
  with `agent_session_unavailable`; the Thread starts a fresh one (sessions are caches,
  T-5).
- **GTA.** One `gta serve --stdio` for the server, started on first use and stopped after
  `idle_stop_seconds`. It is started from `[server_keys] gta_command`. Keys go to GTA per
  call (`credentials`), never in `initialize`, so a restarted GTA needs no state.
- **Measured** on Johannes's PC (Windows, Python 3.13, GTA with OpenAI, Anthropic and
  Google SDKs): see [As built](#as-built).

## PR-2 · Keys at rest

- **Envelope encryption.** AES-256-GCM (`cryptography`'s `AESGCM`), 96 random bits of
  nonce, associated data `dmw-server-key/1|<key id>` for API keys and
  `dmw-server-host/1|<connector id>` for server hosts' device keys. A ciphertext moved to
  another record fails to decrypt. v1 used the same construction
  (`connection_secrets.py:28-110`).
- **The KEK** is 32 random bytes, base64, in a file outside MongoDB (a Docker secret or a
  0600 file). `[vault] key_encryption_key_file` names the active file;
  `previous_key_encryption_key_files` lists older ones still accepted for decryption. The
  KEK ID is the first 16 hex digits of its SHA-256. A file, not an environment variable,
  because environment variables show up in process listings and `docker inspect`. The
  configuration check reports "present" or "missing", never a value.
- **Adding a key** (account administrator): the server asks GTA to list the route's LLMs
  with the key (`capabilities.discover`, free). It stores the key only if that succeeds.
  The response carries the route, the LLMs and the hint, never the key.
- **Revoking a key** deletes its ciphertext at once. The admin page reminds the
  administrator to revoke it at the provider too.
- **Backups.** MongoDB backups hold ciphertext only. The KEK is backed up on its own. A
  lost KEK means entering the keys again and removing the server hosts' records
  (`threads_server_hosts`), so the hosts pair again.

## PR-3 · Where a key may never appear

| Place | How it is kept out |
|---|---|
| Server log, GTA's stderr | Keys are `SecretStr` from the request body to the vault. GTA writes no logs; its stderr is discarded. Problems carry GTA's `gta_code`, never provider text. |
| Thread entries, exports | Results carry the route ID, LLM and usage only, and pass the existing secret screening (T-16). |
| API responses, browser | No response body has a key field. |
| Agent context, MCP traffic | The key goes to GTA in `credentials` of each call. GTA's MCP requests carry only the Thread-scoped DMW token. |
| Connector protocol | The server host's frames carry route IDs, never keys. |

## PR-4 · Who may use the keys: a group permission

Built provisionally, awaiting acceptance (MA-C4; Johannes, 2026-10-28). Since permissions
revision 3 (accepted by Johannes on 1 Nov 2026; [ADR-0023's amendment](../adr/0023-server-side-api-key-routes.md#amendment-1-nov-2026-key-use-is-a-group-permission),
[accounts.md GS-2 and GS-4](accounts.md#gs-4--grant-authority)).

- **Managing keys:** `MANAGE_SERVER_KEYS` (installation): "Manage server keys and budgets",
  which only the installation's Administrators hold at its first start ([accounts.md GS-2](accounts.md#gs-2--permissions)).
- **Giving key use:** "Run agents on the server's API keys" is one of a group's permissions,
  installation group or project group. Only holders of "Manage server keys and budgets" give
  or take it, with a reason. As built, giving is held to that (GS-4's check and a required
  reason); taking it away is not yet: whoever may set the group's grants removes it, with no
  reason required (open, 2 Nov 2026). Spending stays with administrators (Q-SK-1; Johannes,
  2026-10-28: "Just follow industry leading standards"), as organisations' administrators
  control spending at OpenAI (projects), GitHub (spending controls) and Azure (resource
  grants). Once they put it on a group, that group's managers choose who is in it (Johannes,
  28 Oct: "only users that were added in the project settings to a group of people who are
  allowed to use paid server tokens with the servers API keys can use the Server").
- **Using keys:** `USE_SERVER_KEYS` (project) needs that permission from any of the
  person's groups there, and, as every project permission, that they may view the project;
  it is not an administrator's as such. The installation's approval list and the project
  rule `server_key_groups` decide nothing any more; the move switched the permission on for
  each group a project named and the installation approved, in that project only, so nobody
  gained or lost key use (accounts.md GS-10).
- **Admission** asks module A per turn, through the port `ServerKeyUsers.may_use(causer,
  project)`: refused, the turn is `turn.rejected` with `permission_denied` and reason
  `not_a_server_key_user`, before any provider contact. The server host's own report and
  pairing ask `ServerKeyUsers.everyone()`.

Retired with it: per-user key-use grants (states, routes, expiry, trial grants and their
`[server_keys.trial]` defaults), the installation's pool, a key's `trial_allowed`, and the
host paying for others (`host_pays_allowed`, the Thread setting `host_pays_server_keys`).

## PR-5 · Budgets

- **On each key.** Units: calls (provider requests) and tokens (input + output). DMW keeps
  no price tables (Q-50). A budget is optional; without one, only the provider's own limits
  apply.
- **Period:** the calendar month (UTC). The counters carry their period and restart when
  it changes.
- **Reserve, then settle.** At `turn.start` the host reserves `maximum_tool_rounds + 1`
  calls on the key with one conditional update on the key's revision (`used + reserved +
  need ≤ limit` and tokens below the limit), so two concurrent turns cannot both take the
  last budget; a key changed since it was read is read again once, then the turn is refused
  as `server_key_changed`. After the turn the host releases the reservation and adds the
  calls and tokens GTA reported. A call whose token counts are unknown is charged
  `unknown_usage_tokens_per_call`, never 0. A turn that may have reached the provider but
  reports no call (it timed out, was cancelled or lost GTA) stays charged at its whole
  reservation, each call at that estimate, counted as `unknown_calls` so later usage can
  lower it (Q-50).
- **At the limit** no call starts: `turn.rejected` with `rate_limited` and reason
  `server_budget_exhausted`. A turn is never cut off mid-way by a budget.

## PR-6 · Routing

Unchanged from connector hosting: the host picks the Thread's connector ("DMW server") and
an `api_key` route on it, per Thread or step (FR-CONN-2). Capabilities come from the
server host's report and the usual overrides.

**The sender pays.** Each turn counts as its **causer's** use: the turn's `requested_by`;
else the author of the last message it covers; else (an automatic Workflow step) the
Thread's host. A server host runs any participant's turn (R2), but only a causer whom the
Thread's project lets use the keys gets it run; anyone else is refused (PR-4) and runs on
their own connector. Each usage record carries `payer` (`user_id`, `key_id`); connectors
leave it `null`, since the PC's owner pays there. Records made before 2026-10-28 named a
grant (`kind`, `grant_id`) and read as having no payer.

## PR-7 · The tool loop in GTA

`completion.tool_loop` (GTA contract 1.2.0) takes a route, a completion request with the
messages so far, credentials, an MCP server (`url`, bearer `token`), the allowed tool names
and `maximum_tool_rounds`. GTA lists the MCP server's tools, keeps the allowed ones sorted
by name, calls the LLM, runs every requested call against the MCP server, and repeats
until the LLM answers without tool calls or the round limit is reached. It streams
`completion.event` notifications, adding `tool_call` events. The result is the new
messages, the stop reason and the usage of every round. On a provider failure the error
data carries the usage of the rounds that ran.

The server host calls it with the turn's `mcp` access, replaced by the server's loopback
MCP address (`[server_keys] mcp_url`). The connector keeps its TypeScript loop until it
moves onto `completion.tool_loop` (a follow-up), which then leaves one loop.

## PR-8 · What a browser-only user can do

| Can | Cannot |
|---|---|
| Free chat in a Thread hosted on "DMW server", where a project names a group of theirs | Use their own subscription (Claude Code, Codex, Gemini CLI) |
| Workflow agent steps with DMW's MCP tools and skills through MCP | Run item-tool steps (ADR-0015) |
| Built-in checks, reviews, curation, everything without an LLM | Give an agent a local folder or workspace |
| Run until the key's monthly budget is used up | See or export any server key |

## PR-9 · Provider terms

Fetched 2026-10-21 unless stated. Johannes's legal reading is not replaced by this table.

| Provider | What the terms say | What an organisation key may serve | Status |
|---|---|---|---|
| Anthropic API | [Commercial Terms](https://www.anthropic.com/legal/commercial-terms) (effective 2025-06-17): A.1 allows using the Services "to power products and services Customer makes available to its own customers and end users"; D.5 "Customer is responsible for all activity under its account"; D.4 no resale "except as expressly approved"; B "Anthropic may not train models on Customer Content". | The members of the groups projects name, under the installation's account. | Usage Policy not fetched: to verify. |
| OpenAI API | Services Agreement §1.1 permits Customer Applications for End Users (citation audit LIT-903, read 2026-10-20). The page returned 403 on 2026-10-21. [Production best practices](https://developers.openai.com/api/docs/guides/production-best-practices): set key expiry, project spend and rate limits, service-account keys. | The members of the groups projects name. Use a dedicated OpenAI project with a spend limit and a service-account key. | Current §1.1 text and data use: to verify. |
| Gemini API | [Additional Terms](https://ai.google.dev/gemini-api/terms) (effective 2026-03-23): "You may use only Paid Services when making API Clients available to users in the European Economic Area" (also Switzerland, UK). The API counts as paid "only when accessing the API through a Cloud Project associated with an active billing account." Users must be 18 or older. | The members of the groups projects name, **only on a billing-enabled Cloud project** (Johannes agreed, 2026-10-21). Free-tier users bring their own key to their connector, with guidance. | Key-sharing clause in the Google APIs Terms: to verify. |
| KISSKI (GWDG SAIA) | [SAIA docs](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html): "DO NOT share your API key with other users!"; example limits 10/min, 200/h, 400/day, 3,000/month. KISSKI terms v2 (2024-04-03, citation audit LIT-919): non-commercial research only, no personal data, a usage report. | The research group only (Johannes agreed, 2026-10-21): name its group in its projects only. No user ever sees the key. | Application text naming DMW's group use: to verify. |

## PR-10 · The providers' spend, monitoring only

Johannes, 2026-10-28: "I would just want the ability to monitor that information not
needing to set that in our app, just the monitoring if that needs something extra just make
sure the set up exists and the trivia/wiki on that explains how to set it up". Built
provisionally with ADR-0023.

- **What is shown** in the admin console, beside DMW's count per key (PR-5): each
  provider's spend this month and its monthly limit, where known. DMW decides nothing by
  it. A reading that fails says why and is never shown as zero.
- **Admin keys** are files, like the other secrets, named in
  `[threads.server_keys.provider_spend]`; empty: that provider is not read. They are read
  per request, sent only to their own provider, and never logged or returned.
- **OpenAI:** `GET /v1/organization/costs` (`start_time` the month's start, `bucket_width
  1d`, `limit 31`; amounts in dollars) and `GET /v1/organization/spend_limit`, or
  `/v1/organization/projects/{project_id}/spend_limit` when `openai_project_id` is set
  (`threshold_amount` in cents). Both need an Admin API key (`sk-admin-…`).
- **Anthropic:** `GET /v1/organizations/cost_report` (`starting_at` the month's start;
  amounts in cents as decimal strings), with an Admin API key (`sk-ant-admin01-…`). The
  Spend Limits API is for Claude Enterprise organizations only, "not available to Claude
  Platform (Claude Console) organizations", so the Console's limit is typed into
  `anthropic_spend_limit_usd` and shown as stated.
- **Freshness:** one reading is reused for `cache_seconds` (300). Anthropic's data appears
  within about five minutes and it asks for polling about once a minute at most; a
  deadline (`request_timeout_seconds`) bounds every call, and a provider that pages past
  three pages for one month is not read.
- **Sources, checked 2026-10-28:**
  [OpenAI Costs](https://developers.openai.com/api/reference/cli/resources/admin/subresources/organization/subresources/usage/methods/costs),
  [OpenAI organization spend limit](https://developers.openai.com/api/reference/cli/resources/admin/subresources/organization/subresources/spend_limit/methods/retrieve),
  [OpenAI project spend limit](https://developers.openai.com/api/reference/cli/resources/admin/subresources/organization/subresources/projects/subresources/spend_limit/methods/retrieve),
  [OpenAI Admin APIs](https://developers.openai.com/api/docs/guides/admin-apis),
  [Anthropic Usage and Cost API](https://platform.claude.com/docs/en/manage-claude/usage-cost-api),
  [Anthropic Get Cost Report](https://platform.claude.com/docs/en/api/beta/organization/cost_report/retrieve),
  [Anthropic Spend Limits API](https://platform.claude.com/docs/en/manage-claude/spend-limits-api).
- **Help:** [Server keys](../../frontend/src/features/help/content/en/server-keys.md) says
  how to set it up.

## Configuration

`[server_keys]` in `kernel/configuration_defaults.toml` (one owner, NFR-13/14):
`gta_command` (the command that runs GTA; `serve --stdio` is appended),
`mcp_url` (the server's own MCP endpoint as GTA reaches it), `idle_stop_seconds` (600),
`request_timeout_seconds`, `unknown_usage_tokens_per_call`, and
`[server_keys.provider_spend]` (PR-10). Keys, their budgets and the server hosts are records,
not configuration; who may use the keys is each project's rule.
The KEK is the server's one vault, `[vault]` (`dmw.kernel.secret_vault`; external connections
seal their tokens with it too, ADR-0035): `key_encryption_key_file` (empty: server keys
off) and `previous_key_encryption_key_files`.

## Testing

- **Pure:** who may use the keys (module A's `can`), the key state machine, the budget
  arithmetic (reserve, settle, unknown usage charged, period roll-over), records from before
  grants retired.
- **Vault:** round trip; a ciphertext moved to another record fails; a previous KEK still
  decrypts; a missing KEK leaves server keys off and the server up.
- **Permissions:** a member cannot add keys; only a group a project names gives its
  members a server host and their turns; a refused turn reaches no provider.
- **Budget stop:** a key with one turn's budget runs one turn and rejects the next with
  `server_budget_exhausted`.
- **Provider spend:** against a loopback fake of both Admin APIs: the month summed, a
  refused admin key shown as not read, never as zero, and no key in any reading.
- **End to end** with the real GTA (`completion.tool_loop`) against a local fake
  OpenAI-compatible provider and the server's MCP endpoint: a turn with one DMW tool call
  ends `completed` with usage.
- **Canary-key leak test:** a canary key (`sk-dmwcanary-<random>`), which the fake
  provider echoes in an error. The test captures server logs, every HTTP response
  (including the admin listing), every hub frame, every MCP request and response, the
  Thread export and a dump of every MongoDB collection with ciphertext fields removed. It
  asserts the canary is absent as raw text, base64 and any 12-character substring.

## Build plan (lean slice)

| # | Step | Agent-days |
|---|---|---|
| 1 | GTA `completion.tool_loop` with an MCP client, contract 1.2.0 (local branch; PR by Johannes) | 0.5 |
| 2 | Vault, server keys, grants: records, state machine, pure admission, budget | 0.5 |
| 3 | GTA client and server host (in-process socket, signed authentication, report, turns) | 0.75 |
| 4 | Admin API and admin page | 0.5 |
| 5 | Tests listed above | 0.5 |

About 2.75 agent-days. After the slice: the connector moves onto `completion.tool_loop`
(0.5); GTA in the server's Docker image (0.25); per-key installation caps (0.25). The
grant follow-ups planned here (batches holding at a grant's reset, grant events in the
permission history, trial invitations) went with grants, retired on 28 Oct (above: who may
use the keys, and budgets on keys).

## Proposed requirement text

For Johannes to accept. Not yet applied to [requirements.md](../requirements.md).

| ID | Text | Acceptance |
|---|---|---|
| FR-CONN-3 (replaces) | Provider traffic leaves from the user's PC through their connector, or from the DMW server through a server key. A server key is an API key that an account administrator set up; in a project, only the members of the groups its settings name may use it. The server never uses a subscription or consumer login and never runs an agent program. | With the connector offline, a user in no named group causes no LLM call. A group member's turn runs on "DMW server" and records the route, the usage and its sender. |
| FR-CONN-4 (amends) | Users' own keys stay on the PC by default, optionally in the end-to-end encrypted account keychain. Server keys are separate: encrypted at rest under a key held outside the database, readable only inside the server's provider layer. | The server can read no user's key. A database dump alone yields no readable server key. |
| FR-CONN-8 (new) | A project's settings name the groups whose members may use the server's paid API keys there (MA-C4, Johannes 2026-10-28). The sender of a turn pays: it counts as their use. | A sender in no named group is refused before any provider contact. |
| FR-CONN-9 (new) | Budgets per server key, in calls and tokens per month. Usage is reserved before a turn and settled after. At a limit no call starts. The admin console shows each key's use and, where an admin key is set up, the provider's spend and limit, for monitoring only. | Two concurrent turns cannot overspend the last budget. Unknown usage is never counted as 0. A provider spend that was not read is never shown as 0. |
| C-3 (replaces) | LLM calls go from users' PCs with their own subscriptions and keys, or from the DMW server with administrator-held API keys only, for the groups projects name, within each key's budget. | Reason: the providers' terms (AR-1), and DMW must work from the browser at demo stage and for first use. |
| NFR-6 (amends acceptance) | No leaked keys. | No user key is readable on the server. Server keys are readable only with the key-encryption key kept outside the database. No key appears in logs, Threads, exports, API responses or MCP traffic. |

Architecture §1's driver "Model calls only from users' PCs" and §2's context diagram need
the matching change once this is accepted.

## As built

Built 2026-10-21, provisionally, awaiting acceptance of ADR-0023. Revised 2026-10-28 for
MA-C4 (Johannes, 2026-10-28): who may use the keys was the project rule `server_key_groups`,
since permissions revision 3 the group permission (PR-4; module A, `ServerKeyUsers`); budgets moved onto the keys; one server host per person who may
use them (`threads_server_hosts`); the per-user grants, the pool, trial grants and the host
paying for others are gone; the providers' spend is read for the admin console (PR-10). The
admin API is `GET /api/server-keys` (keys with budget and usage, and the server hosts),
`POST /keys`, `PUT /keys/{id}/budget`, `POST /keys/{id}/revoke` and
`GET /server-keys/provider-spend`.

- **Server:** `dmw.threads.server_keys`: `budgets.py` (the key's states, budget
  arithmetic, refusals), `device_keys.py` (Ed25519), `records.py` (`threads_server_keys`,
  `threads_server_hosts`), `gta_client.py` (the sidecar, idle stop), `report.py`,
  `server_host.py` (in-process socket, signed authentication, hello, heartbeat, turns,
  cancel, session close), `hosts.py` (one host per person who may use the keys),
  `parties.py` (the causer and the Thread's project), `turns.py` (admission, reservation on
  the key, `completion.tool_loop`, progress, settlement), `provider_spend.py` (PR-10),
  `service.py` (keys, budgets, hosts). The vault is the kernel's (`dmw.kernel.secret_vault`).
  Module A has `Action.MANAGE_SERVER_KEYS`, `Action.USE_SERVER_KEYS` and `ServerKeyUsers`;
  the composition root pairs hosts through `api/server_keys_ports.py` and hands
  `accounts.server_key_users` to server keys.
- **Refusals** reuse existing problem codes: `permission_denied` with `details.reason`
  (`not_a_server_key_user`, `key_revoked`), `rate_limited` with
  `reason: server_budget_exhausted`, and `illegal_state_transition` with
  `reason: server_key_changed`. No new error code.
- **GTA:** `completion.tool_loop` (contract 1.2.0) is merged into GTA's `dev` (`8844849`).
  The connector (`[gta] requirement`) and the server (`[threads.server_keys]
  gta_requirement`) pin that commit; `test_server_host_pin.py` fails when they differ.
  The server runs it through `uv tool run --from <pin>` unless `gta_command` overrides it;
  the first start installs it (`start_timeout_seconds`, 300). A JSON-RPC error on
  `tools/call` (arguments that do not match) reaches the LLM as a tool error, so it can
  correct itself; the connector's own loop still fails the turn on such an error.
- **Capabilities:** listings give no context window for OpenAI-compatible LLMs, so a
  step that requires `context_tokens` needs an installation override for the provider's
  host, as connector API routes do (CAP-1).
- **Who pays:** as PR-6: the sender, on the key's budget. The connector protocol's
  `UsagePayer` is `{user_id, key_id}` (it was `{kind, user_id, grant_id}`; the connector
  never sends it).
- **Measured** on Windows 11, Python 3.13, GTA from `feat/tool-loop` with the OpenAI,
  Anthropic and Google SDKs installed: start plus `initialize` 1.5 s; 74 MB working set
  (57 MB private) idle; 86 MB (64 MB private) after an LLM listing and one tool loop on
  the OpenAI-compatible path. The Anthropic and Gemini paths load their SDKs on first
  use and were not measured. GTA stops after `idle_stop_seconds` without a call.
- **Web app:** `frontend/src/features/serverKeys/` (page with keys, budgets and use, the
  server hosts and the providers' spend; forms, API, tests, `serverKeys.json` in English and
  German), under **Administration › Server keys**. The project settings name the groups
  (`projects/settings/groups/GroupChoiceField.tsx`). Help: `server-keys.md` (en, de).

### After the slice

1. The connector moves onto `completion.tool_loop`; its TypeScript loop goes (0.5 day).
2. The server's Docker image carries uv and SSH access for the pinned GTA, or installs
   it at build time and sets `gta_command` (0.25).
3. Batches hold through `RouteBudget` at a key's monthly reset (0.25).
4. A participant outside the named groups waits, shown as waiting, instead of being
   refused on a server host (threads' `runs_for`, which today asks only whether the host
   serves participants).
5. Revoking a key ends turns already running on it (today they finish).
