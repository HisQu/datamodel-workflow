# PR · Server provider routes

Status: proposed design for [ADR-0023](../adr/0023-server-side-api-key-routes.md); the lean
slice is built provisionally, awaiting acceptance · Owner: module C
(`dmw.threads.server_keys`) for server keys, grants, the GTA client and the server host;
module A keeps who may manage them (`Action.MANAGE_SERVER_KEYS`) · Container: DMW server ·
Language: Python

## Responsibility

Let approved users run model turns from the browser. The turns use API keys that an
account administrator set up on the server, within budgets. Keys stay unreadable
everywhere except inside GTA's memory.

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
| Server key | `threads_server_keys` | route ID, API kind, `base_url`, `trial_allowed`, `host_pays_allowed`, models listed by GTA, ciphertext, nonce, KEK ID, hint, added by, times, state (`active`, `revoked`) |
| Key-use grant | `threads_server_key_grants` | user (none for the pool), kind (`standard`, `trial`, `pool`), routes (list or all), budget, expiry, state, the server host's connector ID and sealed device key, usage counters for the current period, issued by, times, revision |

Not owned: the turn state machine and the Thread log (threads T-1 to T-11), hosting and
dispatch (threads), DMW's tools (MCP endpoint), provider translation and the tool loop
(GTA, ADR-0020), connector records and their authentication (module A), users' own keys
(connector CN-9, CN-10).

## PR-1 · Where turns run: the server host

- **One server host per granted user.** Issuing a grant pairs a connector for the user
  through module A's pairing service (label "DMW server", platform `server`), with an
  Ed25519 device key that the vault seals. The server serves it in-process: an
  in-process socket pair connects it to the connector hub, and it signs the hub's
  challenge like any connector. The hub, hosting, dispatch, sessions, MCP tokens, results
  and presence are unchanged.
- **Online** while the grant is active, not expired and the vault is unlocked. Revoking a
  grant revokes its connector through module A, so the hub closes the connection and
  attached Threads become saved, as for any revoked connector.
- **Report.** `api_routes` lists the active server keys the grant covers (for a trial,
  only `trial_allowed` keys), with the models GTA listed when the key was added. One
  profile, `server_dmw_tools`: no workspace; read, write, execute and fetch denied. No
  agents. Features: none, so tool turns fail with `tool_runtime_unavailable` (ADR-0015).
- **Turns.** On `turn.start` the host checks the input digest, admits and reserves
  (PR-4, PR-5), sends `turn.accepted`, runs GTA's `completion.tool_loop` (PR-7), streams
  text and tool progress, settles the budget and sends `turn.finished`. `turn.cancel`
  cancels the GTA request. A refused turn gets `turn.rejected`, not retriable.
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
- **Adding a key** (account administrator): the server asks GTA to list the route's models
  with the key (`capabilities.discover`, free). It stores the key only if that succeeds.
  The response carries the route, the models and the hint, never the key.
- **Revoking a key** deletes its ciphertext at once. The admin page reminds the
  administrator to revoke it at the provider too.
- **Backups.** MongoDB backups hold ciphertext only. The KEK is backed up on its own. A
  lost KEK means entering the keys again and re-issuing grants.

## PR-3 · Where a key may never appear

| Place | How it is kept out |
|---|---|
| Server log, GTA's stderr | Keys are `SecretStr` from the request body to the vault. GTA writes no logs; its stderr is discarded. Problems carry GTA's `gta_code`, never provider text. |
| Thread entries, exports | Results carry the route ID, model and usage only, and pass the existing secret screening (T-16). |
| API responses, browser | No response model has a key field. |
| Agent context, MCP traffic | The key goes to GTA in `credentials` of each call. GTA's MCP requests carry only the Thread-scoped DMW token. |
| Connector protocol | The server host's frames carry route IDs, never keys. |

## PR-4 · Grants: who may use the keys

- **Action** `MANAGE_SERVER_KEYS` (installation): account administrators only. Members
  cannot be given it through `MemberPermissions`.
- **Grant states:** `active ⇄ suspended`, `active | suspended → revoked`. Expiry is not a
  state: admission compares `expires_at` with the turn's time.
- **Admission is pure:** `admit_turn(grant, key, now) → Admitted | Refused(reason)`. It
  reads no database and no clock. Reasons: `grant_inactive`, `grant_expired`,
  `route_not_granted`, `route_not_trial`, `key_revoked`.
- **Trial grants:** `kind: trial`, `expires_at` required, only `trial_allowed` keys,
  budget counted in total. Defaults in configuration: 14 days, 100 calls, 300,000 tokens.
  KISSKI keys are never `trial_allowed` (Johannes, 2026-10-21).

## PR-5 · Budgets

- **Units:** calls (provider requests) and tokens (input + output). DMW keeps no price
  tables (Q-50). A budget is optional; without one, only the provider's own limits apply.
- **Period:** calendar month (UTC) for standard grants, the grant's lifetime for trials.
  The counters carry their period and restart when it changes.
- **Reserve, then settle.** At `turn.start` the host reserves `maximum_tool_rounds + 1`
  calls with one conditional update (`used + reserved + need ≤ limit` and tokens below
  the limit), so two concurrent turns cannot both take the last budget. After the turn it
  releases the reservation and adds the calls and tokens GTA reported. A call whose token
  counts are unknown is charged `unknown_usage_tokens_per_call`, never 0. A turn that may
  have reached the provider but reports no call (it timed out, was cancelled or lost GTA)
  stays charged at its whole reservation, each call at that estimate, counted as
  `unknown_calls` so later usage can lower it (Q-50).
- **At the limit** no call starts: `turn.rejected` with `rate_limited` and reason
  `server_budget_exhausted`. A turn is never cut off mid-way by a budget.

## PR-6 · Routing

Unchanged from connector hosting: the host picks the Thread's connector ("DMW server") and
an `api_key` route on it, per Thread or step (FR-CONN-2). Capabilities come from the
server host's report and the usual overrides.

**Who pays** for each turn, decided when the server host admits it:

1. The **causer**: the turn's `requested_by`; else the author of the last message it
   covers; else (an automatic Workflow step) the Thread's host.
2. Candidates, in order: the causer's own grant; the host's grant, only if the key is
   `host_pays_allowed` and the Thread's `host_pays_server_keys` setting is on and the
   causer is not the host; the pool. Each must admit the key (state, expiry, routes,
   trial). The first whose budget takes the reservation pays.
3. No candidate: `permission_denied` with reason `no_payer` (or the causer's own grant's
   refusal, such as `grant_expired`). Candidates without budget: `rate_limited`,
   `server_budget_exhausted`.

Each usage record carries `payer` (`kind`, `user_id`, `grant_id`); connectors leave it
`null`, since the PC's owner pays there. A participant without a grant cannot spend the
host's grant unless both the key and the Thread allow it (Johannes, 2026-10-21: host-pays
is against many providers' terms and risks a ban).

**The switch.** The host turns `host_pays_server_keys` on in the Go live… form (the same
form that picks the route). The form shows the switch, with a warning to check the
provider's terms, only when the chosen route is a route of a server host whose key an
administrator marked `host_pays_allowed`. `GET /threads/{t}/route-options` carries that
fact per route as `host_pays_allowed` (false for a connector's own routes), so the web
app asks no administrator endpoint. Choosing another route turns the setting off.

## PR-7 · The tool loop in GTA

`completion.tool_loop` (GTA contract 1.2.0) takes a route, a completion request with the
messages so far, credentials, an MCP server (`url`, bearer `token`), the allowed tool names
and `maximum_tool_rounds`. GTA lists the MCP server's tools, keeps the allowed ones sorted
by name, calls the model, runs every requested call against the MCP server, and repeats
until the model answers without tool calls or the round limit is reached. It streams
`completion.event` notifications, adding `tool_call` events. The result is the new
messages, the stop reason and the usage of every round. On a provider failure the error
data carries the usage of the rounds that ran.

The server host calls it with the turn's `mcp` access, replaced by the server's loopback
MCP address (`[server_keys] mcp_url`). The connector keeps its TypeScript loop until it
moves onto `completion.tool_loop` (a follow-up), which then leaves one loop.

## PR-8 · What a browser-only user can do

| Can | Cannot |
|---|---|
| Free chat in a Thread hosted on "DMW server" | Use their own subscription (Claude Code, Codex, Gemini CLI) |
| Workflow agent steps with DMW's MCP tools and skills through MCP | Run item-tool steps (ADR-0015) |
| Built-in checks, reviews, curation, everything without a model | Give an agent a local folder or workspace |
| See their remaining budget in the connector list | See or export any server key |

## PR-9 · Provider terms

Fetched 2026-10-21 unless stated. Johannes's legal reading is not replaced by this table.

| Provider | What the terms say | What an organisation key may serve | Status |
|---|---|---|---|
| Anthropic API | [Commercial Terms](https://www.anthropic.com/legal/commercial-terms) (effective 2025-06-17): A.1 allows using the Services "to power products and services Customer makes available to its own customers and end users"; D.5 "Customer is responsible for all activity under its account"; D.4 no resale "except as expressly approved"; B "Anthropic may not train models on Customer Content". | Approved DMW users, including trial users, under the installation's account. | Usage Policy not fetched: to verify. |
| OpenAI API | Services Agreement §1.1 permits Customer Applications for End Users (citation audit LIT-903, read 2026-10-20). The page returned 403 on 2026-10-21. [Production best practices](https://developers.openai.com/api/docs/guides/production-best-practices): set key expiry, project spend and rate limits, service-account keys. | Approved DMW users. Use a dedicated OpenAI project with a spend limit and a service-account key. | Current §1.1 text and data use: to verify. |
| Gemini API | [Additional Terms](https://ai.google.dev/gemini-api/terms) (effective 2026-03-23): "You may use only Paid Services when making API Clients available to users in the European Economic Area" (also Switzerland, UK). The API counts as paid "only when accessing the API through a Cloud Project associated with an active billing account." Users must be 18 or older. | Approved DMW users **only on a billing-enabled Cloud project** (Johannes agreed, 2026-10-21). Free-tier users bring their own key to their connector, with guidance. | Key-sharing clause in the Google APIs Terms: to verify. |
| KISSKI (GWDG SAIA) | [SAIA docs](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html): "DO NOT share your API key with other users!"; example limits 10/min, 200/h, 400/day, 3,000/month. KISSKI terms v2 (2024-04-03, citation audit LIT-919): non-commercial research only, no personal data, a usage report. | The research group's standard grants only, never trials (Johannes agreed, 2026-10-21). No user ever sees the key. | Application text naming DMW's group use: to verify. |

## Configuration

`[server_keys]` in `kernel/configuration_defaults.toml` (one owner, NFR-13/14):
`gta_command` (the command that runs GTA; `serve --stdio` is appended),
`mcp_url` (the server's own MCP endpoint as GTA reaches it), `idle_stop_seconds` (600),
`request_timeout_seconds`, `unknown_usage_tokens_per_call`, `[server_keys.trial]` `days`,
`calls`, `tokens`. Keys and grants are records, not configuration.
The KEK is the server's one vault, `[vault]` (`dmw.kernel.secret_vault`; external connections
seal their tokens with it too, ADR-0035): `key_encryption_key_file` (empty: server keys
off) and `previous_key_encryption_key_files`.

## Testing

- **Pure:** the admission table (each refusal reason), the grant state machine, the
  budget arithmetic (reserve, settle, unknown usage charged, period roll-over).
- **Vault:** round trip; a ciphertext moved to another record fails; a previous KEK still
  decrypts; a missing KEK leaves server keys off and the server up.
- **Permissions:** a member cannot add keys or grants; a user without a grant has no
  server host; a refused turn reaches no provider.
- **Budget stop:** a grant with one turn's budget runs one turn and rejects the next with
  `server_budget_exhausted`.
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
(0.5); GTA in the server's Docker image (0.25); batches hold through `RouteBudget` at a
grant's reset (0.25); grant events in the permission history, Q-67 (0.25); trial
invitations (0.5); per-key installation caps (0.25).

## Proposed requirement text

For Johannes to accept. Not yet applied to [requirements.md](../requirements.md).

| ID | Text | Acceptance |
|---|---|---|
| FR-CONN-3 (replaces) | Provider traffic leaves from the user's PC through their connector, or from the DMW server through a server key. A server key is an API key that an account administrator set up, for users an administrator approved. The server never uses a subscription or consumer login and never runs an agent program. | With the connector offline, a user without a key-use grant causes no model call. A granted user's turn runs on "DMW server" and records the route and usage. |
| FR-CONN-4 (amends) | Users' own keys stay on the PC by default, optionally in the end-to-end encrypted account keychain. Server keys are separate: encrypted at rest under a key held outside the database, readable only inside the server's provider layer. | The server can read no user's key. A database dump alone yields no readable server key. |
| FR-CONN-8 (new) | Account administrators grant key use per user, optionally per route, with a budget and an expiry. A trial grant gives a small budget for a short time on keys marked for trials. | A user without an active grant is refused before any provider contact. An expired or used-up trial is refused. |
| FR-CONN-9 (new) | Budgets per grant, in calls and tokens. Usage is reserved before a turn and settled after. At a limit no call starts. | Two concurrent turns cannot overspend the last budget. Unknown usage is never counted as 0. |
| C-3 (replaces) | Model calls go from users' PCs with their own subscriptions and keys, or from the DMW server with administrator-held API keys only, for approved users within budgets. | Reason: the providers' terms (AR-1), and DMW must work from the browser at demo stage and for first use. |
| NFR-6 (amends acceptance) | No leaked keys. | No user key is readable on the server. Server keys are readable only with the key-encryption key kept outside the database. No key appears in logs, Threads, exports, API responses or MCP traffic. |

Architecture §1's driver "Model calls only from users' PCs" and §2's context diagram need
the matching change once this is accepted.

## As built

Built 2026-10-21, provisionally, awaiting acceptance of ADR-0023.

- **Server:** `dmw.threads.server_keys`: `grants.py` (states, pure admission, budget
  arithmetic), `vault.py` (AES-GCM, KEK files), `device_keys.py` (Ed25519), `records.py`
  (`threads_server_keys`, `threads_server_key_grants`), `gta_client.py` (the sidecar,
  idle stop), `report.py`, `host.py` (in-process socket, signed authentication, hello,
  heartbeat, turns, cancel, session close), `turns.py` (admission, reservation,
  `completion.tool_loop`, progress, settlement), `service.py` (keys, grants, hosts).
  Module A gains `Action.MANAGE_SERVER_KEYS` and exports `connector_signing_input`; the
  composition root pairs and revokes hosts through `api/server_keys_ports.py`. Admin API:
  `GET /api/server-keys`, `POST /keys`, `POST /keys/{id}/revoke`, `POST /grants`,
  `PUT /grants/{id}`, `POST /grants/{id}/{suspend|resume|revoke}`.
- **Refusals** reuse existing problem codes: `permission_denied` with `details.reason`
  (`grant_inactive`, `grant_expired`, `route_not_granted`, `route_not_trial`,
  `key_revoked`) and `rate_limited` with `reason: server_budget_exhausted`. No new error
  code, so the connector protocol's schema is unchanged.
- **GTA:** `completion.tool_loop` (contract 1.2.0) is merged into GTA's `dev` (`8844849`).
  The connector (`[gta] requirement`) and the server (`[threads.server_keys]
  gta_requirement`) pin that commit; `test_server_host_pin.py` fails when they differ.
  The server runs it through `uv tool run --from <pin>` unless `gta_command` overrides it;
  the first start installs it (`start_timeout_seconds`, 300). A JSON-RPC error on
  `tools/call` (arguments that do not match) reaches the model as a tool error, so it can
  correct itself; the connector's own loop still fails the turn on such an error.
- **Capabilities:** listings give no context window for OpenAI-compatible models, so a
  step that requires `context_tokens` needs an installation override for the provider's
  host, as connector API routes do (CAP-1).
- **Who pays:** as PR-6. The pool is a grant of kind `pool` with no user and no server
  host; at most one is open. Hosting a Thread from the browser still needs a grant of
  one's own (it pairs the "DMW server"); paying can come from the pool. The opt-in is
  the Thread setting `host_pays_server_keys`; the Thread page has no control for it yet
  (the threads feature's settings form).
- **Measured** on Windows 11, Python 3.13, GTA from `feat/tool-loop` with the OpenAI,
  Anthropic and Google SDKs installed: start plus `initialize` 1.5 s; 74 MB working set
  (57 MB private) idle; 86 MB (64 MB private) after a model listing and one tool loop on
  the OpenAI-compatible path. The Anthropic and Gemini paths load their SDKs on first
  use and were not measured. GTA stops after `idle_stop_seconds` without a call.
- **Web app:** `frontend/src/features/serverKeys/` (page, forms, API, tests,
  `serverKeys.json` in English and German). It is not yet routed: the shell needs a
  `profileServerKeys: "/profile/server-keys"` path, a route to `ServerKeysPage`, and a
  link in the profile navigation for administrators.

### After the slice

1. The connector moves onto `completion.tool_loop`; its TypeScript loop goes (0.5 day).
2. The server's Docker image carries uv and SSH access for the pinned GTA, or installs
   it at build time and sets `gta_command` (0.25).
3. A control for `host_pays_server_keys` on the Thread's settings (threads feature).
4. Batches hold through `RouteBudget` at a grant's reset (0.25).
5. Grant events in the permission history, Q-67 (0.25); trial invitations (0.5);
   per-key installation caps (0.25).
6. Revoking a key ends turns already running on it (today they finish).
