# C-N · Connector

Status: draft for M3 (account keychain: M4) · Owner: the connector program ·
Container: each user's PC · Language: TypeScript on Node 24 LTS (`connector/`, ADR-0005)

## Responsibility

Run the turns the DMW server hands to this PC, through the user's own agents or API
keys, inside the limits the user set, and report exactly what happened.

## Satisfies

FR-CONN-1 to 7 (FR-CONN-4's account keychain in M4), C-3, FR-THREAD-9 (DMW's tools for
the agent); NFR-5, NFR-6, NFR-12 to NFR-14 for its part.

## Owns

- The device key pair and the pairing with one user account per server.
- The local configuration: agents, API routes, workspaces, permission profiles, skill
  servers.
- API keys in the operating system's keychain, and the client side of the account
  keychain.
- The journal of accepted turns and undelivered results; agent processes and sessions;
  the in-memory history of API-key sessions.

Not owned: what a turn contains or when it runs (module C), the protocol's types (the
server's Pydantic models, [connector-protocol.md](connector-protocol.md)), DMW's tools
(the MCP endpoint).

## Inside the connector

```mermaid
flowchart LR
  subgraph PC[User's PC]
    subgraph CON[Connector]
      HUB[Hub client<br/>auth, heartbeat, outbox] --> TR[Turn runner<br/>state per turn]
      TR --> ACP[ACP route<br/>agent processes, sessions,<br/>permission answers]
      TR --> API[API-key route<br/>chat completions, tool loop]
      API --> MCPC[MCP client]
      TR --> J[(Journal)]
      SEC[Secret store<br/>OS keychain, account keychain] --> API
      CFG[(connector.toml)] --> TR
    end
    ACP -->|stdio, ACP v1| AG[Agent adapters:<br/>claude-agent-acp, codex-acp]
  end
  HUB <-->|wss, dmw-connector/1| S[DMW server]
  AG -->|MCP, Streamable HTTP| M[DMW MCP endpoint]
  MCPC --> M
  AG --> PR[Providers]
  API --> PR
```

| Folder (`connector/src/`) | Concern |
|---|---|
| `cli/` | commands: `pair`, `run`, `status`, `keys`, `keychain`, `agents`, `forget` |
| `config/` | load and validate `connector.toml` against its JSON Schema |
| `protocol/` | generated types, envelope validation (Ajv), message builders |
| `hub/` | WebSocket client, authentication, heartbeat, reconnect, outbox and acks |
| `journal/` | durable local state of turns and results |
| `turns/` | the turn state machine and dispatch to a route |
| `routes/acp/` | agent process manager, ACP client, permission answers, progress mapping |
| `routes/api/` | OpenAI-compatible client and tool loop |
| `mcp/` | MCP client for the API-key route; the stdio bridge |
| `secrets/` | `SecretStore` port (OS keychain), account keychain |
| `capabilities/` | discovery and the report |
| `logging/` | local structured log with redaction |

Every external library sits behind a port in its folder (NFR-12): `@agentclientprotocol/sdk`
(Apache-2.0), `@modelcontextprotocol/sdk` (MIT), `openai` (Apache-2.0, used with a base
URL), `@napi-rs/keyring` (MIT), `age-encryption` (BSD-3-Clause), `ajv` (MIT),
`smol-toml` (BSD-3-Clause). WebSocket, Ed25519 and hashing come from Node itself.

## Decisions

### CN-1 · Barebones T3 Code

What DMW takes from T3 Code (`pingdotgg/t3code`, MIT), and what it leaves (Johannes,
Q-6: "i just need the barebones functionality really"):

| Taken | Left out |
|---|---|
| Agents the user is logged into, driven through ACP adapters | provider switching with context hand-off artifacts |
| One DMW MCP entry per Thread for the agent | subagent graphs, checkpoints, rollback |
| App-owned IDs; provider IDs mapped only at the edge | steering into a running turn |
| Idempotent commands: a repeated ID returns the earlier result | an approvals UI (MVP answers by profile, CN-8) |
| Health checks never open sessions | a desktop UI: the connector is a command-line program; the web app shows its state |
| Answer permission requests "once", never "always" | |

### CN-2 · Pairing and device identity

- `dmw-connector pair --server https://…` creates an **Ed25519 key pair**; the private
  key goes into the OS keychain and never leaves it.
- Pairing follows the OAuth device authorization grant (RFC 8628): the connector sends
  its public key, label, platform and version; it shows a short user code and opens the
  verification page; the user, logged in in the browser, sees the device and the code
  and approves; the connector polls until approved, denied or expired. Details:
  [connector-protocol.md](connector-protocol.md#pairing-http).
- From then on the connector proves itself on every connection by signing the server's
  challenge ([connector-protocol.md](connector-protocol.md#authentication)). The server
  stores only the public key, so a server breach gives no usable credential, and nothing
  can be replayed.
- Only `https` origins are accepted; `http` only for a loopback server. Redirects are
  not followed during pairing (v1 Connect did the same,
  `legacy/dmw/datamodel-workflow-refactor/connect/README.md`).
- `forget` deletes the local key; revoking happens in the web app.

### CN-3 · Local configuration

One TOML file in the user's configuration folder (`%APPDATA%\DMW\connector\`,
`~/Library/Application Support/DMW/connector/`, `$XDG_CONFIG_HOME/dmw/connector/`),
validated against `connector/schema/connector-config.schema.json` at start. Nothing in it
is secret: keys are named, never written.

```toml
[[servers]]
origin = "https://dmw.example.invalid"

[agents.claude-code]
adapter = "@agentclientprotocol/claude-agent-acp"   # a pinned dependency, or command = [...]
profile = "dedicated"                       # or "user": the user's normal agent profile
profile_environment_variable = "CLAUDE_CONFIG_DIR"
restrictive_mode = "default"                # the agent's mode option to select, if offered

[agents.codex]
adapter = "@agentclientprotocol/codex-acp"
profile = "dedicated"
profile_environment_variable = "CODEX_HOME"

[api_routes.kisski]
base_url = "https://chat-ai.example.invalid/v1"
key = "kisski"                              # name of a key in the secret store
models = []                                 # empty: ask the provider's /models

[workspaces.rg-notes]
path = "D:/Research/rg-notes"

[permission_profiles.dmw_tools_only]        # the default (Q-24 proposal)
workspace = ""                              # empty: a fresh empty folder per session
read = "deny"
write = "deny"
execute = "deny"
fetch = "deny"
skill_servers = []

[permission_profiles.notes-read]
workspace = "rg-notes"
read = "allow"
write = "deny"
execute = "deny"
fetch = "deny"
skill_servers = ["zotero"]

[skill_servers.zotero]
command = ["zotero-mcp"]                    # or url = "https://…" with key = "<name>"

[limits]
maximum_concurrent_turns = 2
maximum_agent_processes = 4
cancel_grace_seconds = 10
```

- Agent adapters are pinned dependencies of the connector package and run with the
  connector's own Node; `command` starts an adapter the user installed instead. The connector never installs, updates or logs in an agent by
  itself; `dmw-connector agents login <agent>` starts the agent's own login with the
  dedicated profile set.
- `profile = "dedicated"` gives the agent its own configuration folder under the
  connector's data folder, so the user's other MCP servers, hooks and settings are not
  loaded into a Thread that other people steer (v1 Connect used dedicated `CODEX_HOME`
  and `GEMINI_CLI_HOME` profiles for the same reason). Q-46.
- Workspaces and profiles are reported to the server by name and access level only,
  never by path ([connector-protocol.md](connector-protocol.md#capability-report)).

### CN-4 · Capability discovery and reporting

- **Agents:** at start and when the configuration changes, the connector starts each
  configured adapter and calls ACP `initialize` only. That gives the agent's name and
  version, `promptCapabilities` (image, audio, embedded context) and `mcpCapabilities`
  (http, sse). It opens no session: opening one can start MCP servers, run hooks or open
  a login page (T3 Code, `docs/internals/providers.md`: "Health checks must not start
  sessions").
- **Models of an agent:** ACP lists models only as a session `configOptions` entry with
  category `model`, without capabilities. The connector reports the model list it saw in
  the most recent session of that agent, with `observed_at`. Before any session, it
  reports none, and the server offers the models its manifest knows for that agent. The
  user can ask for a refresh, which opens one probe session with no MCP servers in an
  empty folder.
- **API routes:** the configured `models`, or the provider's `GET /models`, and whether
  the key is present (never the key).
- **Status:** `ready`, `not_installed`, `not_logged_in` (when the adapter reports it) or
  `failed` with a problem. "Cached model lists do not establish current access" (T3
  Code): an old list is marked by its `observed_at`.
- **Matching happens on the server** (module C), so there is one place for it (NFR-14):
  observed facts first (an agent without image prompts cannot take image input), then
  the server's capability manifest (`model-capabilities.toml`, entries matched by route
  kind, agent and model ID pattern, with `text`, `reasoning`, `tools`, `skills`,
  `image_input` as `yes`, `no` or `unknown`, and `context_tokens`), else `unknown`. A
  step can only use a model whose every required capability is `yes`; `unknown` is shown
  as unknown, not as suitable (Q-25, Q-45). Operators extend the manifest in their local
  configuration.

### CN-5 · Running a turn through ACP (the subscription route)

1. Check the turn: the agent is configured and `ready`, the permission profile exists,
   every skill server the turn needs is allowed by the profile. Otherwise
   `turn.rejected` with a final reason; nothing is contacted.
2. Journal the turn as accepted, then send `turn.accepted`.
3. Find the session for the turn's session key. For `fresh` and `isolated`, start a new
   adapter process (one per session: crashes stay contained) with the dedicated profile,
   `initialize` with `fs.readTextFile`, `fs.writeTextFile` and `terminal` all `false`, then
   `session/new` with `cwd` (the profile's workspace, or a new empty folder) and
   `mcpServers` (CN-7, plus allowed skill servers). For `continue` without that session:
   `turn.rejected` (`agent_session_unavailable`).
4. Select the requested model and the configured restrictive mode with
   `session/set_config_option`, if the agent offers them. A requested model that is not
   offered fails the turn with `model_unavailable` before any prompt.
5. `session/prompt` with the turn's input blocks as text content blocks, in order.
6. Map `session/update` to `turn.progress` (lossy, numbered):

| ACP update | Progress event |
|---|---|
| `agent_message_chunk` | `message_delta` (message index from `messageId`, text) |
| `agent_thought_chunk` | dropped (not shown, not recorded) |
| `tool_call`, `tool_call_update` | `tool_call` (ID, title, kind, status, workspace-relative locations) |
| `plan` | `plan` (entries, status) |
| `usage_update` | kept for the result (context size; cumulative cost, from which the turn's cost is the difference before and after, when both are known) |
| `compaction_update` | kept for the result (the agent compacted its context) |
| others | dropped |

7. Answer `session/request_permission` by the profile (CN-8).
8. On the `session/prompt` response, map `stopReason`: `end_turn`, `max_tokens`,
   `max_turn_requests` and `refusal` give outcome `completed` with that stop reason;
   `cancelled` gives `cancelled`. A JSON-RPC error or a crashed adapter gives `failed`
   with `agent_failed` and `provider_contact: possible`.
9. Journal the result, send `turn.finished`, keep it until `turn.finished.ack`.

The result holds every agent message of the turn in order (the last is the answer), the
local tool calls (kind, status, title, workspace-relative paths; no content), usage, the
agent's name and version and the model actually selected, and whether the session was
continued, fresh or isolated. Isolated sessions are closed after the turn.

### CN-6 · Running a turn with an API key

- `POST {base_url}/chat/completions` through an OpenAI-compatible client, streaming,
  with usage requested (`stream_options.include_usage`). Most providers accept this
  format (OpenAI, KISSKI, Ollama, Gemini's and Anthropic's compatibility endpoints; Q-6).
- **Messages:** a `fresh` session starts with the `agent_instructions` block as the system
  message; the other blocks form one user message. A `continue` session appends to the
  history kept in memory for that session key. History is never written to disk.
- **Tools:** the DMW tools of the turn, listed through the MCP client (CN-7), become
  function tools (name, description, input schema). Each tool call goes to the MCP
  endpoint; its result goes back as a tool message. The loop ends when the model calls no
  tool, or at the turn's `maximum_tool_rounds` (stop reason `max_turn_requests`). Skill
  servers on this route come later.
- **Stop reasons:** `stop` → `end_turn`, `length` → `max_tokens`, `content_filter` →
  `refusal`.
- **Usage:** one record per request from the provider's `usage` (prompt, completion and
  cached tokens); cost stays `null`, because this API does not report it.
- **Errors:** 401/403 → `provider_authentication_failed`; 429 → retried within the turn's
  time budget after `Retry-After`, at most `maximum_rate_limit_retries` times, because
  the provider refused the request; any other error → `provider_request_failed` with
  the provider's status and error type, never its body. Nothing else is retried.

### CN-7 · DMW's tools for the agent, scoped to one Thread

- A `fresh` or `isolated` turn carries the MCP endpoint's URL and a token scoped to that
  one agent session of that one Thread ([mcp-endpoint.md](mcp-endpoint.md#tokens)).
- Agents that report `mcpCapabilities.http` get an HTTP MCP server
  `{type: "http", name: "dmw", url, headers: [{name: "Authorization", value: "Bearer …"}]}`.
- Others get the stdio form, which every ACP agent supports:
  `{name: "dmw", command: <connector>, args: ["mcp-bridge"], env: [{name: "DMW_MCP_URL", …},
  {name: "DMW_MCP_TOKEN", …}]}`. The bridge passes JSON-RPC lines to the endpoint and back.
- The API-key route uses the MCP client directly with the same kind of token.
- Which DMW tools a turn may use is enforced by the server on every call; the connector
  also lists them in the turn's `turn_note` block, so the agent does not waste calls.

### CN-8 · Permissions and isolation on the PC

Johannes (Q-24): configurable by the user. The default profile `dmw_tools_only` is the
Q-24 proposal; the host picks the profile per Thread in the web app, by name.

- The agent's working folder is the profile's workspace, or a new empty folder per
  session that the connector deletes afterwards.
- The connector offers no client file system or terminal (step 3 of CN-5), and answers
  every `session/request_permission` from the profile:

| ACP tool kind | Answer |
|---|---|
| `read`, `search` | `read` setting, and only if every location is inside the workspace |
| `edit`, `delete`, `move` | `write` setting, same location rule |
| `execute` | `execute` setting |
| `fetch` | `fetch` setting |
| `think` | allow |
| `switch_mode`, `other` | deny, except calls of the `dmw` MCP server and of allowed skill servers |

- The answer uses the agent's own option IDs (T3 Code: "a display label is not
  necessarily a valid reply") and always the `allow_once` or `reject_once` kind, never an
  `always` kind, so an agent cannot remember a wider grant. Without a fitting option the
  turn is cancelled (`permission_answer_impossible`).
- **Honest limit:** this is not an operating-system sandbox. "Prompt instructions and
  tool denial do not create a native sandbox" (T3 Code, `docs/internals/providers.md`).
  An agent can still act within what it does without asking. The empty folder, the
  dedicated profile and the denied permissions make the default narrow; a stronger
  boundary (a container or a separate OS user) is open in Q-46.
- An `ask` setting, which would show the request to the host in the web app, is not in
  the MVP (Q-46).

### CN-9 · Keys stay on the PC by default (FR-CONN-4)

- API keys live in the OS keychain (Windows Credential Manager, macOS Keychain, Secret
  Service on Linux) through the `SecretStore` port, under service `dmw-connector` and
  account `<key name>`.
- `dmw-connector keys add <name>` reads the key from a hidden prompt, never from an
  argument or a file. `keys list` shows names only.
- Without a usable OS keychain the connector stops with a clear error (fail closed, as
  v1 Connect did). An encrypted-file fallback is open (Q-48).
- A key is read at the moment of a provider request and held only for that request.
  It never goes to the server, into a turn result, a log or an agent's environment.

### CN-10 · The optional account keychain, end-to-end encrypted

So a user can have their keys on every PC they pair, while the server holds nothing
readable (FR-CONN-4, Q-17: "state of the art"). Built in M4. Format `dmw-keychain/1`
(ADR-0010):

```mermaid
flowchart TB
  P[Keychain secret<br/>generated recovery phrase, or the user's passphrase] -->|age scrypt| W[Wrapped identity]
  I[age X25519 identity<br/>one per user keychain] --- W
  R[Recipient = public key] --> E1[Entry 1: age file] & E2[Entry 2: age file]
  I -->|decrypts| E1 & E2
```

- **Primitives:** the `age` v1 format (`age-encryption.org/v1`; X25519, HKDF-SHA-256,
  ChaCha20-Poly1305; scrypt for passphrases), through `age-encryption` (typage). A
  reviewed, widely used format instead of DMW's own construction.
- **Set-up** (`keychain init`, in the connector only): generate an X25519 identity; wrap
  it with a scrypt recipient of the keychain secret (work factor at least 2^18). The
  default secret is a generated recovery phrase of about 120 bits that the user writes
  down; a self-chosen passphrase must pass a strength estimate. Optionally a second
  wrapped copy under a second secret, for recovery.
- **Entries:** each is one age file for the recipient, whose plaintext is JSON
  `{entry_id, name, kind: "api_key", base_url, secret, created_at}`. Names are inside the
  ciphertext, so the server learns only how many entries there are, their sizes and times.
- **Adding** needs only the public recipient, so a paired connector can add a key
  without unlocking. **Reading** needs the identity: the connector asks for the secret
  once, unwraps the identity and keeps it in the OS keychain. **Changing the secret**
  rewraps the identity only. **Rotation** creates a new identity and re-encrypts every
  entry.
- **Server side** (module A, `accounts_keychains`): the recipient, the wrapped
  identities, the entries and a revision. Writes are conditional on the revision.
  Transport: protocol messages `keychain.get` and `keychain.put`
  ([connector-protocol.md](connector-protocol.md#keychain-m4)).
- **Never in the browser:** the secret is typed into the connector only. Script served by
  the server could read anything typed into a web page, which would defeat end-to-end
  encryption. The web app only shows that a keychain exists and can delete it.
- **Limits, stated:** a server breach allows offline guessing of the wrapped identity,
  which the generated secret and scrypt make impractical; a forgotten secret without a
  recovery copy means entering the keys again; the server could serve an older keychain
  revision, which the connector detects by remembering the last revision it saw.

### CN-11 · Cancellation

- `turn.cancel` from the server → ACP `session/cancel`; every open permission request is
  answered `cancelled`, as the ACP spec requires. The agent ends with `stopReason:
  cancelled` → `turn.finished` with `cancelled`.
- If the agent has not ended after `cancel_grace_seconds`, the connector kills the
  adapter's whole process tree (`taskkill /T` on Windows, the process group elsewhere):
  outcome `cancelled`, `provider_contact: possible`, session lost.
- API-key route: the request is aborted; outcome `cancelled`, `provider_contact:
  possible` once a request was sent.
- A turn that runs past its `timeout_seconds` is stopped the same way and finishes
  `failed` with `turn_timed_out`.

### CN-12 · Crash, reconnect and the journal

- **Journal:** one JSON file per server in the connector's data folder, replaced
  atomically (write, flush, rename). It holds each accepted turn's ID, Thread, state and
  times, and every result not yet acknowledged. No prompts or outputs beyond the result
  being delivered.
- A turn ID already in the journal is never started again; a repeated `turn.start` is
  answered with the turn's current state ([connector-protocol.md](connector-protocol.md#delivery-acknowledgements-and-idempotency)).
- **Reconnect** with exponential back-off and jitter (1 s doubling to 60 s). On
  reconnect, the hello lists running turns and live session keys, and every
  unacknowledged result is sent again.
- **Connector restart:** turns that were accepted but not finished are reported
  `failed`, `turn_interrupted`, `provider_contact: possible`. Their agent processes died
  with the connector; children are started so that they do. Sessions are gone; the
  server makes the next turn `fresh`.
- **Agent crash** during a turn: `failed`, `agent_failed`, `provider_contact: possible`;
  `session.closed` is sent for the lost session.

### CN-13 · What is logged where

| Where | What | Never |
|---|---|---|
| Connector log (rotating JSON lines in the data folder) | message types, turn and session IDs, durations, sizes, statuses, error codes, agent and model names | keys, tokens, the keychain secret, prompts, agent output, tool arguments, file contents, local paths outside the data folder |
| Protocol trace (off by default; `run --trace-protocol`, with a warning) | ACP and hub frames, local only, for debugging | uploaded anywhere |
| Server log | connections, authentication results, message types, IDs, sizes, durations, error codes | payloads, tokens, signatures, keychain data |
| Thread log | the turn result (CN-5) | keys, tokens, local paths outside the workspace |

Redaction runs on every log line: values shaped like keys or DMW tokens are replaced
before writing, as a second line of defence.

## States and lifecycle

A turn on the connector:

```mermaid
stateDiagram-v2
  [*] --> received: turn.start
  received --> rejected: check failed
  received --> accepted: journaled, turn.accepted sent
  accepted --> running: prompt sent
  running --> cancelling: turn.cancel
  running --> finishing: response or failure
  cancelling --> finishing: cancelled, or killed after grace
  finishing --> delivered: turn.finished.ack
  rejected --> [*]
  delivered --> [*]
```

`finishing` survives restarts: the result is in the journal until acknowledged.

## Configuration

`connector.toml` (CN-3). Command-line flags: `--server` (pair), `--config` (another
file), `--trace-protocol`. Values the server announces (heartbeat interval, frame limit)
override nothing local; the connector takes the smaller frame limit of the two.

## Quality

- **NFR-6:** keys only in the OS keychain or decrypted in memory for one request; the
  account keychain decrypts only on the PC; logs redact.
- **NFR-5:** every failure becomes a `turn.rejected` or `turn.finished` with a problem
  using the shared codes; nothing is dropped, an unknown provider outcome is reported as
  `provider_contact: possible`.
- **Memory:** one adapter process per active session, at most `maximum_agent_processes`;
  turns over `maximum_concurrent_turns` are rejected as busy and re-sent by the server.

## Testing

Offline: protocol messages validate against the exported schema and the shared examples;
the hub client against a scripted fake server (auth, heartbeat loss, reconnect, re-sent
`turn.start`, unacknowledged results); the ACP route against a scripted fake agent built
with the ACP SDK (updates, permission requests per profile, cancel, crash); the API-key
route against a local fake OpenAI-compatible server (tool loop, 429, errors); journal
recovery after a kill; keychain round trip, rewrap and rotation with fixed test vectors;
redaction. Manual, before each release: a real Claude Code and Codex session against a
local server with fictional data (architecture §10: recorded sessions keep the agent
layer honest).

## Open points

Q-45 (unknown capabilities), Q-46 (agent isolation defaults, `ask`, sandbox), Q-48 (no OS
keychain). Proposed 2026-10-20: CN-4's manifest is replaced by discovered facts
([capabilities.md](capabilities.md)); the connector gains a tool runtime, skill delivery,
caches and session resume ([processes.md P-4 to P-6, P-10, P-15](processes.md#p-4--where-tools-run)). Signed installers and running as a background service come after the MVP.

## Carry-over

None. v1 Connect (`legacy/dmw/datamodel-workflow-refactor/connect/`) is evidence for
pairing with a short-lived code, failing closed without a keychain, dedicated agent
profiles and never replaying a call; it is Python and is not carried.
