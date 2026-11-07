# C-N1 · Connector protocol

Status: draft for M3 · Owner: module C (`dmw.threads.connector_hub`) for the server side,
the connector for the client side · Contract between two programs (ADR-0011)

The exact messages between the DMW server and a connector, and the pairing that comes
before them. The server's Pydantic models are the source of truth; this document explains
them.

## Satisfies

FR-CONN-1 to 3, FR-CONN-6, FR-CONN-7 (transport of reports and usage), FR-THREAD-5 (a
result names the entry it answers), FR-WF-6 (no repeated turns), NFR-5 (one error shape),
NFR-6 (no secrets on the wire beyond the scoped MCP token).

## Transport and framing

- **WebSocket over TLS**: `wss://<server>/api/connectors/live`. Plain `ws://` only to a
  loopback server. The connector pairs with an origin and adds the API's fixed path `/api`
  itself (Q-35); the signed challenge names the origin only. The connector always connects outward, so the server needs no access to PCs
  (architecture §6).
- Subprotocol `dmw-connector.v1` in `Sec-WebSocket-Protocol`; the server refuses other
  values.
- One **text frame** is one message: a UTF-8 JSON object. Binary frames are a protocol
  error. A frame larger than `maximum_frame_bytes` (announced in `connection.welcome`;
  the connector uses the smaller of that and its own limit) closes the connection with
  1009.
- **Envelope** (every message):

| Field | Type | Meaning |
|---|---|---|
| `protocol` | `"dmw-connector/1"` | major version (below) |
| `message_id` | UUIDv7 | unique per sender; logged; the `request_id` of problems about this message |
| `type` | string | the message type, the discriminator |
| `sent_at` | RFC 3339 UTC, milliseconds | sender's clock; informational |
| `in_reply_to` | UUIDv7 or `null` | the message this one answers |
| `payload` | object | per type, below |

Timestamps are RFC 3339 UTC (`2026-10-19T12:00:00.000Z`); IDs are canonical UUIDv7 text;
a digest of bytes is `sha256:<hex>` and a digest of a JSON value `sha256-jcs:<hex>`, the
SHA-256 of its RFC 8785 (JCS) bytes (content D-4); binary values are base64url without
padding. A turn's `input_digest` is the JCS digest of `input`: the list of
`{"purpose", "text"}` objects, keys sorted, no whitespace, non-ASCII as is. A tool value's
`digest`, `run_digest`, a tool turn's `input_digest` and `setup_digest` are JCS digests
too.

## Versioning and features

- `protocol` carries an integer **major** version. It changes only for breaking changes;
  the server may support several, and picks the highest one both list in the handshake.
  No common version: `protocol_version_unsupported`, close 4426, and the connector tells
  the user to update.
- Within a major version, fields are only ever **added, as optional**. Both sides ignore
  fields they do not know (Pydantic `extra="ignore"` on inbound models; generated types
  likewise). Required fields never change.
- **Exception: strict `agent_account` payloads** (7 Nov 2026, accepted by the orchestrator).
  The payloads of `agent_account.start`, `agent_account.started` and `agent_account.changed`
  forbid fields they do not know (`extra="forbid"`; `additionalProperties: false` in the
  schema). The reason is that nothing secret can cross the wire: signing an agent in or out
  happens beside sign-in addresses, device codes and account names, none of which may reach
  the server, and these payloads have no field to hold one. The server refuses an extra field
  (`protocol_message_invalid`, naming the field and never its value), and the connector's
  outbound check refuses to send one. Scope: these three payloads only, versioned by
  `agent_account/N`: a new field is a new version of the feature. Their envelopes keep the
  tolerance above.
- New message types are sent only to a peer that listed the matching **feature** in the
  handshake (`keychain` after the MVP, for example). A message of an unknown type gets `error`
  with `message_type_unsupported`; it is not fatal.
- A new **value** of an existing enum is sent only where both sides agreed to its feature, as
  a new message type is: the connector reports `agent_session.closed` with `evicted` only
  where the server agreed to `agent_session_eviction/1` (X-2, 29 Oct). The server sends an
  input block of purpose `step_instructions` only to a connector that agreed to
  `step_instructions/1`; a turn carrying one fails before any contact elsewhere, with
  `agent_unavailable` (WD-1+3 D-2).
- **The agent setup record** (agent-profiles.md AP-3, AP-4; C1-P2 and C1-P9, 7 Nov 2026). Each
  personal server and plugin in `turn.finished`'s `agent_setup` gains `switched_off`: what DMW
  did. The connector still sends `loaded`, which stays required, so a server before this change
  reads the record as before. This server reads a record or stored entry that has only `loaded`
  as `switched_off = not loaded`, rewriting nothing. `memory_write` gains the value `on`, sent
  only where the server agreed `personal_memory_write/1`; without it the connector keeps Claude
  Code's own memory off for the turn.
- A feature is retired when a side stops listing it; its messages are then never sent to that
  side, and the other side refuses the turn with the feature's update remedy (decision O-2,
  3 Nov; first used for `tool_runs/1`, below).

## Connection lifecycle

```mermaid
sequenceDiagram
  participant C as Connector
  participant S as Server (connector hub)
  C->>S: WebSocket upgrade (subprotocol dmw-connector.v1)
  S->>C: auth.challenge (nonce)
  C->>S: auth.response (connector ID, signature, versions, features)
  S->>C: connection.welcome (heartbeat, frame limit, MCP URL)
  C->>S: connector.hello (capability report, running turns, live sessions, pending results)
  S->>C: connector.hello.ack
  C->>S: turn.finished (each pending result, again)
  S->>C: turn.finished.ack
  loop every heartbeat interval
    C->>S: heartbeat
    S->>C: heartbeat.ack
  end
  S->>C: turn.start (turn 7, entry 42)
  C->>S: turn.accepted
  C-->>S: turn.progress (lossy)
  C->>S: turn.finished (turn 7)
  S->>C: turn.finished.ack (entry 45)
```

## Authentication

1. On open, the server sends `auth.challenge` with a fresh 32-byte nonce.
2. The connector signs, with its Ed25519 device key, the UTF-8 bytes of
   `dmw-connector-auth/1\n<server origin>\n<connector id>\n<nonce>`, and sends
   `auth.response`. `<server origin>` is the origin the connector was paired with and
   connected to (scheme, host and port, lowercase, no trailing slash), never the one the
   challenge names; a challenge naming another origin is refused. The server compares it
   with its own `public_origin`. So a signature made for one server is useless at another,
   and the nonce makes it single-use.
3. The server checks the signature against the stored public key (module A), and that
   the device is active and its user enabled. Then `connection.welcome`; otherwise
   `connection.rejected` with `authentication_required` (never saying why, as module A
   does) and close 4401.
4. No `auth.response` within `authentication_timeout_seconds`: close 4401. Any other
   message before authentication: close 4401.
5. One connection per connector: a second authenticated connection with the same
   connector ID replaces the first, which gets `connection.closing` (`replaced`) and close
   4409; a replaced connector stops instead of reconnecting, because two processes share
   one identity. A local lock file keeps a second process on the same PC from starting.
6. A revoked device gets `connector.revoked` and close 4403; it stops.

## Delivery, acknowledgements and idempotency

- Within a connection, frames arrive in order; the server handles each connection's
  messages one at a time, in order.
- **Reliable messages** stay in the sender's outbox until acknowledged and are sent
  again after a reconnect (and within a connection after `turn_dispatch_timeout_seconds`).
  The receiver handles repeats idempotently by the natural key.

| Message | Acknowledged by | Idempotency key |
|---|---|---|
| `turn.start` | `turn.accepted`, `turn.rejected` or `turn.status` | `turn_id` + `attempt` |
| `turn.finished` | `turn.finished.ack` | `turn_id` (the log append's key, [threads.md T-1](threads.md#t-1--one-append-only-gap-free-log-per-thread)) |
| `turn.cancel` | `turn.cancel.ack` | `turn_id` |
| `agent_session.close` | `agent_session.closed` | `session_key` |
| `connector.hello`, `capabilities.changed` | `…ack` | the latest report wins |
| `keychain.put` (after the MVP) | `keychain.put.result` | `expected_revision` |

- **Lossy messages** (`turn.progress`, `heartbeat`) are never repeated.
- `agent_account.start` goes out at most once per operation, only to the connection current
  when the person asked. It is never queued and never sent again, also not after a reconnect,
  because signing out is destructive. Its answer and the reports after it count only on that
  connection, while it is the connector's current one; an operation whose connection ended
  before its end is `no_answer`.
- A repeated `turn.start` for a turn the connector already accepted is answered with
  `turn.status` (its state there), never by starting it again ([connector.md CN-12](connector.md#cn-12--crash-reconnect-and-the-journal)).
- A turn `connector.hello` reports running whose result the server already decided, such
  as one refused after its send ([threads.md T-11](threads.md#t-11--resume-never-repeats-paid-calls-fr-wf-6)), gets `turn.cancel`;
  so does a `turn.accepted` that arrives after the turn's result, one rule for both.
- The server answers only replies that name its newest frame (`in_reply_to`): a
  `turn.rejected` moves a turn only as the answer to its newest `turn.start`, and a
  `turn.cancel.ack` counts only for the `turn.cancel` it names, on the same connection. An
  `unknown` answer to that cancel proves a never-accepted turn was never started, since the
  server sends a turn's frames in the order its record granted them ([threads.md, Turn](threads.md#states-and-lifecycle)).
- A `turn.finished` for a turn the server still holds as `dispatched` (its
  `turn.accepted` was lost) is applied as accepted, then finished.
- So is a tool call on the MCP endpoint from the turn's own agent session while the turn
  is still `dispatched` ([mcp-endpoint.md, step 2](mcp-endpoint.md#handling-one-tool-call)).
  The connector starts the agent right after it sends `turn.accepted` and never waits
  for the server to store it.
- Progress carries `progress_sequence`, increasing per turn; the hub drops anything not
  newer than what it has, and anything after the turn finished.

## Heartbeat

- The connector sends `heartbeat` every `heartbeat_interval_seconds` (from
  `connection.welcome`); the server answers `heartbeat.ack`.
- The server counts the connector offline after `missed_heartbeats_before_offline`
  intervals without any message from it, closes the socket, and starts the host grace
  period ([threads.md T-8](threads.md#t-8--host-live-and-saved)).
- The connector reconnects when it has had no message for two intervals.
- Application-level heartbeats, not only WebSocket pings, because they also carry the
  running turns and free capacity, and some proxies drop control frames.

## Reconnect and resumption

A reconnect is a new connection with a new authentication; there is no session to resume
at transport level. State is rebuilt from the hello:

1. The connector's `connector.hello` lists `running_turns` (ID and state),
   `live_agent_sessions` and `pending_result_turn_ids`.
2. After `connector.hello.ack`, the connector sends every pending `turn.finished` again.
3. The server then reconciles, per turn it holds for this connector: listed as running →
   stays `running`; has a pending result → wait for it; `dispatched` and not listed →
   send `turn.start` again (same turn ID and attempt); `running` and neither listed nor
   pending → `failed`, `turn_interrupted`, `provider_contact: possible`.
4. Agent sessions the server holds as active but not listed are closed on the server.
5. Then queued turns for live Threads of this connector are dispatched.

## Messages

### Server to connector

| Type | Payload | Notes |
|---|---|---|
| `auth.challenge` | `nonce`, `server_origin`, `server_time`, `protocol_versions: [int]` | first message |
| `connection.welcome` | `connection_id`, `protocol_version`, `user_id`, `heartbeat_interval_seconds`, `missed_heartbeats_before_offline`, `maximum_frame_bytes`, `mcp_endpoint_url`, `features: [str]`, `server_time` | after a valid `auth.response` |
| `connection.rejected` | `problem` | then close |
| `connection.closing` | `reason`: `server_shutdown`, `replaced`; `reconnect_after_seconds` or `null` | then close |
| `connector.hello.ack`, `capabilities.changed.ack` | `{}` | |
| `capabilities.refresh` | `agent_id` or `null` (all) | the user asked to refresh LLMs (CN-4) |
| `turn.start` | `TurnStart` (below) | reliable |
| `turn.cancel` | `turn_id`, `reason`: `participant`, `thread_closed`, `host_changed`, `timeout` | reliable |
| `turn.finished.ack` | `turn_id`, `entry_number` | the number of the `turn_finished` entry |
| `agent_session.close` | `session_key`, `reason`: `thread_saved`, `thread_closed`, `host_changed`, `settings_changed`, `reset`, `token_expiring` | reliable |
| `turn.start` (tool run, feature `tool_runs/2`) | `ToolRunStart`: `run` holds the tool file, the server's tool SDK, the `request.json` that SDK reads, the workspace files to copy and each frozen input as a file set by digest; `input_digest` covers `run`; `approval`, the PC's tool approval setting; `file_read` gives the turn's reads of its file sets ([below](#as-built-the-tool-agnostic-connector-tool_runs2-3-nov-2026)) | reliable |
| `workspace.changed` | feature `workspaces/1`: `project_id`, `workspace_id`, `revision`, `clone_path` (`/git/<id>.git`), `user_branch`, `device_branch`, `git_token` and `token_expires_at` (for this connector and project), `mounts`: `source_id`, `name`, `pinned`, `head`, `policy` (`automatic`, `on_demand`), `update_available`, `selection` (paths to materialise; empty: nothing) | sent after the welcome and after every change; the connector applies it between turns |
| `workspace.source_moved` | feature `workspaces/1`: `workspace_id`, `source_id`, `old`, `new`, `policy` | a mounted source's pin moved (`automatic`) or has a newer commit (`on_demand`); `workspace.changed` carries the new state |
| `page.open` | feature `pages/1`: `section`: `agents`, `approvals` | the person asked in the web app to open this PC's own page there (F85); lossy, answered once with `page.opened` |
| `agent_sign_in.start` | feature `agent_sign_in/1`: `agent_id` | the person asked in the web app to sign one of this PC's agents in (F122); the connector starts the agent's own login, the one its page and `agents login` start, and only the person at the PC completes it; lossy, answered once with `agent_sign_in.started` |
| `agent_account.start` | feature `agent_account/1`: `operation_id` (the server's), `agent_id`, `setup`: `extend`, `dmw_only`; `action`: `sign_in`, `sign_out`, `change_account` | the person asked in the web app to sign one of this PC's agents in or out, or to change its account (C1-I1); the connector runs the agent's own login or logout in that setup, and only the person at the PC completes it; lossy, sent once, answered once with `agent_account.started`; a strict payload |
| `tool_approval.answer` | feature `tool_approvals/1`: `request_id`, `turn_id`, `tool_ref`, `input_digest`, `answer`: `approved`, `denied`; `answered_by` (user ID) | the host answered a waiting tool version in the Thread ([connector.md TA-6](connector.md#ta-6--answering-in-the-thread-relayed-by-the-server-29-oct)); the connector decides; lossy, answered once with `tool_approval.answered` |
| `update.install` | feature `updates/1`: `{}` | the PC's owner chose Update on the Connectors page (F159); the connector lists the feature only under a tray (`run --tray`) and passes it on there as `{"kind":"install_update"}`; the tray asks the release channel, checks the newer release's signature against the key it was built with and installs it once the turns end. It names no release and no moment, so the server chooses neither; lossy and never answered: the report after the restart names the new version ([connector-release.md](../connector-release.md) RE-4) |
| `heartbeat.ack` | `server_time` | |
| `connector.revoked` | `{}` | then close 4403 |
| `error` | `problem` | a non-fatal problem with the message `in_reply_to` |
| `keychain.snapshot`, `keychain.put.result` | (after the MVP, feature `keychain`) | below |

`TurnStart`:

| Field | Type | Meaning |
|---|---|---|
| `turn_id`, `attempt` | UUIDv7, int ≥ 1 | `attempt` grows only when a turn is re-sent after a retriable rejection |
| `thread_id`, `project_id` | UUIDv7 | |
| `request_entry_number` | int | the `turn_requested` entry this turn is |
| `based_on_entry_number` | int | the last entry its input reflects |
| `kind` | `reply`, `step` | |
| `step_key` | string or `null` | |
| `route` | `{kind: "agent", agent_id, model_id or null}` or `{kind: "api_key", route_id, model_id}` | `model_id: null` keeps the agent's default |
| `permission_profile` | string | a profile name the connector reported |
| `agent_session` | `{mode, key}`; `mode` is `continue`, `fresh` or `isolated` | [threads.md T-5](threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth) |
| `input` | list of `{purpose, text}` | the frozen input, in order |
| `input_digest` | digest | the connector checks it before use; a mismatch rejects the turn |
| `tools` | `{dmw: [str], skill_servers: [str], agent_skills: [str]}` | |
| `limits` | `{timeout_seconds, maximum_tool_rounds}` | |
| `mcp` | `{url, token, expires_at}` or `null` | present for `fresh` and `isolated`; the token is the only secret the server ever sends |

### Connector to server

| Type | Payload | Notes |
|---|---|---|
| `auth.response` | `connector_id`, `signature`, `connector_version`, `protocol_versions: [int]`, `features: [str]` | |
| `connector.hello` | `report: CapabilityReport`, `running_turns: [{turn_id, state}]`, `live_agent_sessions: [key]`, `pending_result_turn_ids: [id]` | reliable |
| `capabilities.changed` | `report: CapabilityReport` | after configuration or login changes, or a refresh |
| `turn.accepted` | `turn_id`, `attempt` | journaled before it is sent |
| `turn.rejected` | `turn_id`, `attempt`, `retriable: bool`, `problem`; with `tool_consent_required` and feature `tool_approvals/1`, `pending_approval`: `request_id`, `input_digest`, `expires_at` and the `tool`'s details as the PC's page shows them | nothing was contacted; `retriable` means the same turn may be sent again unchanged, as the next attempt; the server shows `pending_approval` in the Thread and keeps no answer of its own (TA-6) |
| `turn.status` | `turn_id`, `state`: `accepted`, `running`, `cancelling`, `finishing`, `delivered`, `unknown` | answer to a repeated `turn.start` |
| `turn.progress` | `turn_id`, `progress_sequence`, `events: [ProgressEvent]` | lossy; coalesced to at most `progress_events_per_second` |
| `turn.finished` | `TurnFinished` (below) | reliable |
| `turn.cancel.ack` | `turn_id`, `state`: `cancelling`, `already_finished`, `unknown` | |
| `agent_session.closed` | `session_key`, `reason`: `closed_by_server`, `agent_exited`, `connector_restarted`; with feature `agent_session_eviction/1`, `evicted` | `evicted`: the session was idle and gave its agent process slot to a new session, the least recently used first ([connector.md CN-14](connector.md#cn-14--agent-process-slots-an-idle-session-gives-way-x-2-29-oct)); the server closes its record, so the Thread's next turn is `fresh` |
| `page.opened` | feature `pages/1`: `outcome`: `opened`, `too_soon`, `browser_never`, `no_browser`, `no_page` | `in_reply_to` the `page.open`; the connector makes the one-time sign-in link itself, so it never reaches the server; it is also printed in the connector's window |
| `agent_sign_in.started` | feature `agent_sign_in/1`: `outcome`: `started`, `already_open`, `not_available` | `in_reply_to` the `agent_sign_in.start`; `not_available`: no such agent is on, or the connector is starting or stopping, so the web app opens the page instead; no credential reaches the server |
| `agent_account.started` | feature `agent_account/1`: `operation_id`; `outcome`: the operation's state (`starting` when new) or why none started: `busy`, `not_available`, `unsupported`; `failure` with `failed` only | `in_reply_to` the `agent_account.start`; a repeated operation ID is answered with its state and starts nothing; a strict payload |
| `agent_account.changed` | feature `agent_account/1`: `operation_id`, `state`: `starting`, `awaiting_person`, `checking`, `succeeded`, `failed`, `cancelled`, `expired`; `failure` with `failed` only: `no_method`, `login_failed`, `not_verified`, `still_signed_in`, `agent_failed` | lossy, one per change, the last one an end; the connector owns the transitions, and the server applies each report on the operation's connection in the order it came and keeps an end; no address, code, text or account name; a strict payload |
| `tool_approval.answered` | feature `tool_approvals/1`: `outcome`: `recorded`, `not_pending`, `expired`, `not_owner` | `in_reply_to` the `tool_approval.answer`; `recorded` only for the paired account, for that exact waiting request, once, before it expires |
| `heartbeat` | `running_turn_ids`, `free_turn_slots` (`null`: unlimited) | lossy |
| `error` | `problem` | |
| `keychain.get`, `keychain.put` | (after the MVP) | below |

`ProgressEvent`: `{kind: "message_delta", message_index, text}`, `{kind: "tool_call",
tool_call_id, title, tool_kind, status}`, `{kind: "plan", entries: [{content, priority,
status}]}` ([connector.md CN-5](connector.md#cn-5--running-a-turn-through-acp-the-subscription-route))
or, from a tool turn, `{kind: "work_progress", done, total}`: the tool's own count of its work,
such as documents converted, which its SDK writes and the connector reads about once a second
(F67); before it, with feature `tool_model_provisioning/1`, `{kind: "model_download",
received_bytes, finished}`: the bytes of the local model the tool names, fetched once per PC
before the tool's time starts (vector-search.md V-4), and `finished` once it is there and the
tool starts.

`TurnFinished`:

| Field | Type | Meaning |
|---|---|---|
| `turn_id`, `attempt` | | |
| `outcome` | `completed`, `failed`, `cancelled` | |
| `stop_reason` | `end_turn`, `max_tokens`, `max_turn_requests`, `refusal`, `cancelled` or `null` | |
| `agent_messages` | list of strings | every agent message of the turn, in order; the last is the answer |
| `local_tool_calls` | list of `{tool_call_id, title, tool_kind, status, locations}` | `locations` workspace-relative; anything outside becomes `<outside workspace>` |
| `usage` | `{records: [UsageRecord], total: UsageTotals}` | `null` values where unknown ([threads.md T-12](threads.md#t-12--usage-fr-conn-7)) |
| `agent` | `{name, version, model_id}` | what actually ran |
| `session_use` | `continued`, `fresh`, `isolated` | |
| `agent_compacted_context` | bool | the agent reported a compaction |
| `provider_contact` | `none`, `possible`, `confirmed` | `confirmed` once any provider output arrived |
| `problem` | problem or `null` | required when `outcome` is `failed` |
| `started_at`, `finished_at` | timestamps | connector clock |

### Capability report

`CapabilityReport`: `connector_version`, `platform {os, arch}`, `agents: [AgentReport]`,
`api_routes: [ApiRouteReport]`, `permission_profiles: [ProfileReport]`,
`skill_servers: [name]`, `maximum_concurrent_turns`: the PC owner's agents-at-once setting,
`null` for unlimited ([connector.md CN-14](connector.md#cn-14--agent-process-slots-an-idle-session-gives-way-x-2-29-oct)).

| Report | Fields |
|---|---|
| `AgentReport` | `agent_id`, `status` (`ready`, `not_installed`, `not_logged_in`, `failed`), `problem`, `agent_info {name, title, version}`, `adapter {package, version}`, `acp_protocol_version`, `prompt_capabilities {image, audio, embedded_context}`, `mcp_transports {http, sse, stdio}`, `models: [{model_id, display_name}]`, `models_observed_at`, `profile_kind` (`dedicated`, `user`), `runtime` (`acp`; optional, ADR-0019) |
| `ApiRouteReport` | `route_id`, `status`, `problem`, `base_url_host`, `key_present`, `models: [{model_id, display_name}]`, `models_source` (`configured`, `provider_list`), `models_observed_at`, `api` (`openai_chat_completions`, `anthropic_messages`; optional) |
| `CapabilityFact` | in `CapabilityReport.facts` (optional, empty from older connectors): `subject {route_kind, route_id, model_id}` (`model_id` `null`: the whole route), `key`, `value` (boolean, integer or text), `source` (`reported`, `probed`, `observed`, `override_host`), `observed_at`, `evidence` ([capabilities.md](capabilities.md#as-built)) |
| `ProfileReport` | `name`, `has_workspace`, `read`, `write`, `execute`, `fetch` (`allow`, `deny`), `skill_servers: [name]` |

No paths, no keys, no workspace names beyond the profile's own name.

### Keychain (after the MVP)

Feature `keychain`. `keychain.get {}` → `keychain.snapshot {keychain: Keychain or null,
revision}`. `keychain.put {expected_revision, keychain: Keychain}` → `keychain.put.result
{revision}`, or `error` with `content_version_conflict`. `Keychain` is the
`dmw-keychain/1` document of [connector.md CN-10](connector.md#cn-10--the-optional-account-keychain-end-to-end-encrypted):
`format`, `recipient`, `wrapped_identities: [{label, age_file}]`, `entries: [{entry_id,
age_file}]`, where `age_file` is base64url. The server stores and returns it unread.

## Errors

- Every problem is the kernel's `ProblemDetails` shape (RFC 9457, architecture §7):
  `type` (`urn:dmw:error:<code>`), `title`, `status`, `detail`, `instance`, `code`,
  `request_id`, `details`. On this socket `request_id` is the `message_id` the problem is
  about, and `instance` is `urn:dmw:connector-message:<message id>`. `status` is the code's
  HTTP status, kept so a problem means the same on every surface.
- Codes come from the one registry (`kernel/errors.py`); the exported schema carries them
  as an enum, so the connector cannot invent one. New codes for this protocol:

| Code | Status | Raised by | When |
|---|---|---|---|
| `protocol_message_invalid` | 400 | either | a message does not match its schema |
| `message_type_unsupported` | 400 | either | unknown type, or a feature not agreed |
| `protocol_version_unsupported` | 426 | server | no common major version |
| `connector_revoked` | 403 | server | the device was revoked |
| `connector_offline` | 409 | server (HTTP) | attaching a Thread to an offline connector |
| `connector_lost` | 503 | server | a running turn's connector did not return |
| `connector_busy` | 503 | connector | no free agent slot or tool run slot, or the connector is stopping for an update (retriable); the server keeps the turn queued and shows it as waiting for a free slot (CN-14) |
| `agent_unavailable` | 503 | connector | agent not installed, not logged in or failed |
| `model_unavailable` | 422 | connector | the agent or route does not offer the LLM |
| `permission_profile_unknown` | 422 | connector | no such profile |
| `skill_server_unavailable` | 503 | connector | a required skill server is missing or not allowed |
| `agent_session_unavailable` | 409 | connector | `continue` for a session it no longer has; not retriable, because the input must change: the server requests a new, fresh turn ([threads.md T-5](threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth)) |
| `turn_input_digest_mismatch` | 400 | connector | the input does not match its digest |
| `agent_failed` | 502 | connector | the adapter returned an error or exited |
| `turn_interrupted` | 503 | connector, server | the connector restarted during the turn |
| `turn_timed_out` | 504 | connector | the turn exceeded `timeout_seconds` |
| `permission_answer_impossible` | 502 | connector | no `once` option fits the profile's answer |
| `provider_authentication_failed` | 502 | connector | the provider refused the key or login |
| `provider_rate_limited` | 429 | connector | still limited after the allowed retries |
| `provider_request_failed` | 502 | connector | any other provider error; details: provider status and error type |
| `context_limit_exceeded` | 422 | connector, server | the input or history is too long for the LLM |

- **Fatal** problems close the connection: 4400 (unparsable envelope or binary frame),
  4401 (authentication), 4403 (revoked), 4409 (replaced), 4426 (version), 1009 (frame
  too large), 1011 (server error). Everything else is an `error` message, and the
  connection stays open.
- A problem's `detail` and `details` never contain keys, tokens, prompts, outputs or
  local paths.

## Tying a result to its log entry

- `turn.start.request_entry_number` is the `turn_requested` entry; `based_on_entry_number`
  is the last entry its input reflects.
- The connector returns the turn ID only; the server looks up the turn, appends
  `turn_finished` with `answers_entry = request_entry_number`, whatever number the log
  has reached by then, and returns that number in `turn.finished.ack`.
- Entries appended after `based_on_entry_number` were not seen by the agent; the
  pending messages among them go into the next turn ([threads.md T-6](threads.md#t-6--when-the-agent-answers)).
  Nothing is overwritten; there is only one order.

## Example

```json
{"protocol": "dmw-connector/1", "message_id": "0192f0d0-1111-7000-8000-000000000001",
 "type": "turn.start", "sent_at": "2026-10-19T12:00:00.000Z", "in_reply_to": null,
 "payload": {
   "turn_id": "0192f0d0-2222-7000-8000-000000000002", "attempt": 1,
   "thread_id": "0192f0d0-3333-7000-8000-000000000003",
   "project_id": "0192f0d0-4444-7000-8000-000000000004",
   "request_entry_number": 42, "based_on_entry_number": 41,
   "kind": "step", "step_key": "annotate",
   "route": {"kind": "agent", "agent_id": "claude-code", "model_id": null},
   "permission_profile": "dmw_tools_only",
   "agent_session": {"mode": "isolated", "key": "0192f0d0-5555-7000-8000-000000000005"},
   "input": [{"purpose": "step_prompt", "text": "You annotate one document of a fictional corpus. …"},
             {"purpose": "turn_note", "text": "DMW tools in this step: read_source_text, search_ontology_terms, submit_annotations."}],
   "input_digest": "sha256-jcs:9f2c…",
   "tools": {"dmw": ["read_source_text", "search_ontology_terms", "submit_annotations"],
             "skill_servers": [], "agent_skills": []},
   "limits": {"timeout_seconds": 1800, "maximum_tool_rounds": 50},
   "mcp": {"url": "https://dmw.example.invalid/mcp", "token": "dmwm_…",
           "expires_at": "2026-10-19T14:00:00.000Z"}}}
```

## Pairing (HTTP)

Before the first connection, following the OAuth 2.0 device authorization grant (RFC
8628, ADR-0009). Records and checks are module A's (`accounts_device_authorizations`,
`accounts_connector_devices`); routes in `dmw.api.routes.connectors`.

```mermaid
sequenceDiagram
  participant C as Connector
  participant S as Server
  actor U as User in the browser
  C->>S: POST /connectors/device-authorizations (public key, label, platform, version)
  S-->>C: device_code, user_code WDJB-MJHT, verification URL, interval
  C->>U: shows the code, opens the URL
  U->>S: GET …/lookup?user_code=… (logged in)
  S-->>U: device label, platform, key fingerprint
  U->>S: POST …/{user_code}/approve
  loop every interval
    C->>S: POST …/poll (device_code)
    S-->>C: pending … then approved (connector_id)
  end
```

| Route | Auth | Body → result |
|---|---|---|
| `POST /connectors/device-authorizations` | none | `public_key` (Ed25519, 32 bytes), `label` (1–80), `platform {os, arch}`, `connector_version` → `device_code` (`dmwd_`, 32 random bytes), `user_code` (8 characters from `BCDFGHJKLMNPQRSTVWXZ`, shown as `XXXX-XXXX`, RFC 8628 §6.1), `verification_uri`, `verification_uri_complete`, `expires_in`, `interval` |
| `GET /connectors/device-authorizations/lookup?user_code=` | session | label, platform, version, key fingerprint (first 16 bytes of the key's SHA-256, hex in groups), created at |
| `POST /connectors/device-authorizations/{user_code}/approve` · `/deny` | session, CSRF | approve creates the connector device for the session's user |
| `POST /connectors/device-authorizations/poll` | the `device_code` | `{status, connector_id}`; `status` is `pending`, `slow_down`, `approved`, `denied` or `expired` |
| `GET /connectors` · `DELETE /connectors/{id}` | session | the user's connectors with presence and last report; revoke (owner or administrator) |

- Only SHA-256 digests of the device code and the normalised user code are stored. A
  device authorization is approved at most once, by one user, within
  `device_authorization_lifetime_seconds`.
- The browser page shows the device details and asks the user to approve only a code
  they started themselves (RFC 8628 §5.4, remote phishing).
- Polling faster than `interval` gets `slow_down`. A user has at most
  `maximum_connectors_per_user` active connectors.

### Pairing ticket (F122, built provisionally, awaiting acceptance)

The web app's "Connect this PC" link carries a ticket, so the PC pairs with one
confirmation, on the PC itself, as Tailscale's device approval does. Records are module A's
(`accounts_pairing_tickets`).

```mermaid
sequenceDiagram
  actor U as User in the browser
  participant S as Server
  participant T as Connector app (tray)
  participant C as Connector
  U->>S: POST /connectors/pairing-tickets (logged in)
  S-->>U: ticket dmwp_…, ticket_id
  U->>T: dmw-connector://pair?server=…&ticket=…
  T->>C: pair <server> --ticket-stdin --look-up
  C->>S: POST /connectors/pairing-tickets/look-up (ticket)
  S-->>C: the account's email
  T->>U: "Connect this PC to <server> as <email>?" Connect
  T->>C: pair <server> --ticket-stdin
  C->>S: POST /connectors/device-authorizations (…, pairing_ticket)
  S-->>C: device_code, approved for the ticket's account
  C->>S: POST …/poll → approved (connector_id)
```

| Route | Auth | Body → result |
|---|---|---|
| `POST /connectors/pairing-tickets` | session, CSRF | → `ticket` (`dmwp_`, 32 random bytes), `ticket_id`, `expires_in`; the account's older pending tickets end |
| `POST /connectors/pairing-tickets/look-up` | the ticket | `ticket` → the account's `email`, `expires_in`; `resource_not_found` for any ticket that no longer counts |
| `GET /connectors/pairing-tickets/{ticket_id}` | session | the user's own ticket: `state`, `connector_id` once used, so the browser that made it marks that PC as the one it is on (W-06) |
| `POST /connectors/device-authorizations` with `pairing_ticket` | the ticket | approved for the ticket's account at once; an invalid ticket starts nothing (`resource_not_found`), and the connector then pairs the browser's way |

- The ticket is the account's approval, made in its own signed-in page; the person's
  Connect in the tray, after reading the server and the account, is the PC's. The server
  can't tell a confirmed ticket from a stolen one, so a ticket is used at most once (a
  conditional write, like a decision), lives `device_authorization_lifetime_seconds`, only
  the account's newest counts (a unique index on pending tickets), and it counts only while
  the session that made it does: a sign-out, a password reset or a disable ends it for
  good. A device paired while that session ended is revoked at once, as a session started
  meanwhile is.
- Only its SHA-256 is stored. The tray passes it to the connector on input, never as an
  argument, and shows the account by its email, which no other account can have.
- A link without a ticket, or one whose account the server doesn't name, pairs as above,
  approved in the browser.

## Schema and generated types

- Source of truth: Pydantic models in `server/src/dmw/threads/protocol/`.
- `dmw-export-schemas <schema folder>` (server) writes
  `schema/connector-protocol/server-to-connector.schema.json` and
  `connector-to-server.schema.json`: JSON Schema 2020-12, one discriminated union on
  `type` each, the error code enum included; and `frozen-source-scope.schema.json`, C's
  descriptor of a frozen source scope (`frozen_scopes/models.py` `FrozenScope`), which the
  connector checks a tool input against before it reads the scope's units (C3-09). It also
  writes `schema/thread-live/` ([threads.md T-17](threads.md#t-17--schemas)).
- `schema/connector-protocol/examples/<type>.json`: one example per message type,
  written by hand, fictional values. Server tests parse each with the Pydantic models and
  write it back unchanged; connector tests validate each with Ajv against the exported
  schema. `error.json` serves both directions. `turn.start` carries the true digest of its
  input, and `auth.response` a true signature of the `auth.challenge` example by the
  fictional test key whose 32 private bytes are 0x00 to 0x1f (public key
  `A6EHv_POEL4dcN0Y50vAmWfk1jCbpQ1fHdyGZBJVMbg`), so both ends can check their signing
  and digests against them.
- The exported schema has no OpenAPI `discriminator` keywords; every union member names its
  `type` (or `kind`) with `const`, so plain `oneOf` selects it. Pydantic models accept fields they do
  not know, and the schema does not forbid them, except in the three `agent_account` payloads
  ([Versioning and features](#versioning-and-features)). Keychain messages (after the MVP) are not in it yet;
  they join behind the `keychain` feature.
- In `connector/`: `npm run protocol:generate` runs `protocol:export` (`uv run
  --directory ../server dmw-export-schemas ../schema`) and `protocol:types`
  (`json-schema-to-typescript` into `src/protocol/generated/`), like the web app's
  `npm run api:generate`. Ajv validates every inbound message at runtime against the
  same schema.
- CI job `connector-protocol` fails when the exported schema or the generated types
  differ from the committed files, as `api-schema` does for OpenAPI.

## Configuration

Section `[threads.connector_hub]`:

| Setting | Default | Range |
|---|---|---|
| `public_origin` | `""`; required before the first pairing | the server's origin as connectors reach it, such as `https://dmw.example.invalid` |
| `heartbeat_interval_seconds` | 15 | 5 to 120 |
| `missed_heartbeats_before_offline` | 3 | ≥ 2 |
| `authentication_timeout_seconds` | 10 | ≥ 1 |
| `maximum_frame_bytes` | 4194304 (4 MiB) | ≥ `[threads] maximum_turn_input_bytes` + 64 KiB |
| `turn_dispatch_timeout_seconds` | 30 | ≥ 5 |
| `progress_events_per_second` | 20 | ≥ 1 |
| `supported_protocol_versions` | `[1]` | |
| `device_authorization_lifetime_seconds` | 600 | 60 to 3600 |
| `device_authorization_poll_interval_seconds` | 5 | ≥ 1 |
| `maximum_connectors_per_user` | 10 | ≥ 1 |

Section `[threads.live_updates]` (the browser socket, [threads.md T-15](threads.md#t-15--live-updates-for-browsers)):
`allowed_origins` (default `[]`: same origin only), `maximum_subscriptions_per_connection`
(50), `maximum_queued_messages_per_connection` (256: a browser further behind is closed
with 1013 and connects again), `session_recheck_seconds` (60: the session is checked again,
and the socket closed with 4401 once it ended).

## Testing

Contract: every example parses on both sides; every message type has an example (CI).
Server: authentication (valid, wrong origin, replayed nonce, revoked, timeout); one
connection per connector; reliable messages repeated after reconnect are applied once;
`turn.finished` before `turn.accepted`; the reconciliation table above; heartbeat loss.
Connector: see [connector.md](connector.md#testing).

## Open points

None of its own; the ADR (0011) is proposed.

## As built in M3 (server)

Code: `server/src/dmw/threads/connector_hub/`, the route in
`server/src/dmw/api/routes/connectors/socket.py`.

- `GET /connectors` lists each connector with `status {online, last_seen_at,
  report_received_at, report}`: presence from the hub and the full latest capability
  report (Q-57 option (a), with the whole report instead of a summary). `last_seen_at` is
  the last message while online; when offline, the last message of the last connection,
  kept with the report (`null` before the first report).
- `GET /connectors/server-address` returns `{origin}`: `threads.connector_hub.public_origin`,
  or `null` while unset, so the web app shows `dmw-connector pair <origin>` (Q-65).
- A connector silent for `missed_heartbeats_before_offline` intervals is closed with 1001.
- On every heartbeat the server checks that the device is still active and its user
  enabled; if not, it revokes the connector's tokens and closes with 4401. A revocation
  in the web app closes at once with `connector.revoked` and 4403.
- `connection.welcome.features` is empty: no feature exists before `keychain` (after the MVP).
- The server serves WebSockets through uvicorn with the `websockets` library.


## As built: tool runs without a step (W2-6, 2026-10-28)

No new message. A tool run without a step (an agent's `run_tool` call, a participant's
run of a tool) goes out as the existing tool `turn.start`; its `step_key` is `ad_hoc`,
which the connector does not read.

- **Feature `tool_runs_in_turn/1`** (2026-10-28, built provisionally, awaiting acceptance):
  an agent's run names its agent turn in `called_in`, sent only when both sides list the
  feature. Since PK-2 every tool run counts only against `maximum_concurrent_tool_runs` and
  holds no agent slot ([connector.md CN-14](connector.md#cn-14--agent-process-slots-an-idle-session-gives-way-x-2-29-oct)),
  so agent turns holding every slot still get the runs their `run_tool` calls wait on, and
  `called_in` no longer changes admission. A tool run never waits on another turn, so the
  tool run limit can delay one but not deadlock it. A connector without the feature gets no
  `called_in` and admits the run as any tool turn.

## As built: the tool-agnostic connector (`tool_runs/2`, 3 Nov 2026)

Johannes, 3 Nov 09:02: "The connector needs to be agnostic for any tooling while mainly
providing the llm support, the sandbox and so on should just work as if the model are running
tools on your computer in the sandbox area" ([source](../sources/johannes-intent-2026-11-03-connector.md)).
The server now sends everything a tool run needs as files; the connector knows no content
kind, value kind or SDK function. Protocol major version 1 stays.

- **`turn.start`** of a tool run carries `ToolRunStart`. Its `run` holds the tool file with its
  Git blob ID, the runtime, model use and model, the limits, `run_digest`, the declared outputs
  (only an `upload` declaration, no kind), the server's tool SDK (`sdk`: version and files),
  `request.json`'s text (`dmw-tool-request/2`, the server's format), the workspace files to
  copy, and each frozen input as a file set (`digest`, `file_count`, `total_bytes`).
  `input_digest` is `sha256-jcs:` of `run`. Beside `run`, outside the digest, `approval` is
  the PC owner's tool approval setting, `automatic` or `ask_in_app` ([connector.md
  TA-6](connector.md#ta-6--answering-in-the-thread-relayed-by-the-server-29-oct)): under
  `automatic` a new tool and SDK version runs without asking, as in the agent's mode that never
  asks; under `ask_in_app` it waits for an answer in the Run.
- **File sets** are read with the turn's `file_read` access: `GET …/files/{input}?offset=` for
  pages of the listing (`FileSetPage`, path order), `POST …/files/{input}/contents` with
  `{paths}` for files (`FileContentsPage`, base64, in the order asked, at least one).
  Entries are `{path, digest, size_bytes, label?}`; `digest` is `sha256:` or a Git blob ID
  (`git-blob-sha1:`, `git-blob-sha256:`). A set's digest is `sha256:` over each entry's
  RFC 8785 form and a line feed. The connector checks the listing against it and each file
  against its entry before the tool starts.
- **`turn.finished`** carries `ToolRunFinished`: `run_report` with each output's value and
  digest, no kind (the server applies the declared kinds), and the runtime identity with
  `sdk_digest`, the digest of the SDK files the connector staged. The server fails a completed
  run whose `sdk_digest` is not the digest of the SDK it sent.
- **Retired:** `tool_runs/1` (`ToolTurnStart`, `ToolTurnFinished`), `source_inputs/1`,
  `source_versions/1`, `statement_units/1`, `record_units/1` and the `…/inputs/…` read routes.
  The server lists none of them; a connector without `tool_runs/2` gets the existing
  `tool_runtime_unavailable` with reason `connector_outdated` for tool turns, and agent turns
  keep working (decision O-1). A connector of `tool_runs/2` lists no `tool_runs/1`, so an older
  server sends it no tool turn and refuses them with its own update remedy, which names the
  wrong side. The connector names the right one: welcomed without `tool_runs/2`, it logs
  `tool_runs_off` and its tray status says tool runs are off until the server is updated.
- Schemas and examples: `turn.start.tool_run.json`, `turn.finished.tool_run.json`,
  `file-set-page`, `file-contents-page`, `run-file` and `staged-file` in
  `schema/connector-protocol/` ([README-tool-runs.md](../../schema/README-tool-runs.md)).

## As built: agent account operations (`agent_account/1`, 7 Nov 2026)

Code: `server/src/dmw/threads/protocol/agent_account_messages.py`,
`server/src/dmw/threads/connector_hub/account_operations.py`, and the route in
`server/src/dmw/api/routes/connectors/pairing.py`. Built provisionally, awaiting acceptance;
the connector's side and the web app's follow (C1-P3, C1-P4).

- `POST /connectors/{connector_id}/agents/{agent_id}/account` takes `{client_request_id,
  setup, action}`. Only the PC's owner may ask (`owned`; 404 otherwise; 409
  `connector_offline`). It answers the operation `{operation_id, agent_id, setup, action,
  state, failure}`: the connector's state or refusal; `requested` while its answer is not in
  yet; `update_needed` for a connector without the feature, which is sent nothing; `no_answer`
  when no answer came in 10 s, its connection ended, or no end came within 15 minutes. A
  repeat of the same key returns the same operation and sends nothing; the same key for
  another request is 409 `idempotency_key_conflict`. 422 `request_validation_failed` for an
  unknown field or an agent ID that is not a configuration name.
- `GET /connectors` carries each PC's followed operations in `status.account_operations`,
  newest first. The web app's existing follow refresh reads them; there is no other route
  to poll.
- The hub keeps them in memory only: at most 8 per PC, ended ones for 10 minutes. At 8, the
  oldest ended one goes for a new one; with 8 live ones, the server answers `busy` itself and
  sends nothing. A second request for an agent and setup with a live operation is sent, and the
  connector answers `busy`: only it knows what holds that sign-in. A restart forgets them and
  sends nothing again. Several hub processes are not supported, as for `page.open`.
- `agent_sign_in/1` and `POST …/agents/{agent_id}/sign-in` stay for older connectors.
