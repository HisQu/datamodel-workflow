# C-N · Connector

Status: draft for M3 (account keychain: after the MVP) · Owner: the connector program ·
Container: each user's PC · Language: TypeScript on Node 24 LTS (`connector/`, ADR-0005)

## Responsibility

Run the turns the DMW server hands to this PC, through the user's own agents or API
keys, inside the limits the user set, and report exactly what happened.

## Satisfies

FR-CONN-1 to 7 (FR-CONN-4's account keychain after the MVP), C-3, FR-THREAD-9 (DMW's tools for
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
      TR --> API[API-key route<br/>session history, tool loop]
      API --> MCPC[MCP client]
      API -->|stdio, JSON-RPC| GTA[GTA sidecar<br/>gta serve --stdio]
      TR --> J[(Journal)]
      SEC[Secret store<br/>OS keychain, account keychain] --> GTA
      CFG[(connector.toml)] --> TR
    end
    ACP -->|stdio, ACP v1| AG[Agent adapters:<br/>claude-agent-acp, codex-acp]
  end
  HUB <-->|wss, dmw-connector/1| S[DMW server]
  AG -->|MCP, Streamable HTTP| M[DMW MCP endpoint]
  MCPC --> M
  AG --> PR[Providers]
  GTA --> PR
```

| Folder (`connector/src/`) | Concern |
|---|---|
| `cli/` | commands: `pair`, `run`, `status`, `keys`, `keychain`, `agents`, `forget` |
| `config/` | load and validate `connector.toml` against its JSON Schema |
| `protocol/` | generated types, envelope validation (Ajv), message builders |
| `hubClient/` | WebSocket client, authentication, heartbeat, reconnect, outbox and acks |
| `journal/` | durable local state of turns and results |
| `turns/` | the turn state machine and dispatch to a route |
| `routes/acp/` | agent process manager, ACP client, permission answers, progress mapping |
| `routes/apiKey/` | the API-key route: session history and tool loop |
| `gta/` | the GTA sidecar (ADR-0020): installation, lifecycle, JSON-RPC, routes and keys |
| `mcp/` | MCP client for the API-key route; the stdio bridge |
| `secrets/` | `SecretStore` port (OS keychain), account keychain |
| `capabilities/` | discovery and the report |
| `logging/` | local structured log with redaction |

Every external library sits behind a port in its folder (NFR-12): `@agentclientprotocol/sdk`
(Apache-2.0), `@modelcontextprotocol/sdk` (MIT), GTA (MIT, Python, the pinned sidecar of
ADR-0020), `@napi-rs/keyring` (MIT), `age-encryption` (BSD-3-Clause), `ajv` (MIT),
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
- **From the web app's link (F122, 29 Oct; built provisionally, awaiting acceptance):** the
  link carries a ticket the signed-in page made. The tray asks the connector which account
  it names (`pair <server> --ticket-stdin --look-up`), shows "Connect this PC to ‹server› as
  ‹email›?", and on **Connect** runs `pair <server> --ticket-stdin`, which starts the
  authorization approved; no approval page opens. A ticket that no longer counts pairs the
  browser's way above. The person's Connect on the PC is the one confirmation; the browser's
  "open the app?" prompt is the browser's own.
- From then on the connector proves itself on every connection by signing the server's
  challenge ([connector-protocol.md](connector-protocol.md#authentication)). The server
  stores only the public key, so a server breach gives no usable credential, and nothing
  can be replayed.
- Only `https` origins are accepted; `http` only for a loopback server. Redirects are
  not followed during pairing (v1 Connect did the same,
  `legacy/dmw/datamodel-workflow-refactor/connect/README.md`).
- `forget` deletes the local key; revoking happens in the web app. `forget --all` deletes
  everything the connector keeps on the PC: every pairing and device key of this data folder,
  the API keys, the configuration and the data. It asks first; `--yes` answers for the install
  script's `--uninstall` without a terminal ([connector-release.md](../connector-release.md#re-7--linux-and-macos-one-command)).
- **Before the code (29 Oct):** `pair` reads the keychain before it asks the server for a
  code, so a PC without one (Q-48) stops before anyone approves it. `--if-not-paired` keeps a
  pairing the PC holds with its key, makes that server the active one (F118) and exits 0, unless `run` recorded that the server ended it
  (revoked or refused, #233): then it pairs again. The install script runs `pair` every time,
  and a second run upgrades without pairing again. `--no-run-hint` leaves out "Start it with":
  the script starts the connector's service itself, as the tray starts its connector.
- **Opening the browser (2026-10-26):** `pair` opens the verification page in the default
  browser only if it is on the server being paired. It only prints the link with
  `--no-browser`, or with `[tool_consent.page] open_browser = "never"`, the setting that
  also keeps `run` from opening the tool approval page (TA-1). The flag is for agents and
  scripts that pair before any `connector.toml` exists, where the default
  (`on_request`) would open the browser.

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

[agents.codex]
adapter = "@agentclientprotocol/codex-acp"
profile = "dedicated"
profile_environment_variable = "CODEX_HOME"

[gta]                                       # the pinned provider layer (ADR-0020)
requirement = "gta[anthropic,kisski] @ git+ssh://git@github.com/HisQu/GTA.git@<commit>"

[api_routes.openai]
api = "openai"                              # openai, anthropic, gemini or openai_compatible
key = "openai"                              # name of a key in the secret store

[api_routes.kisski]
api = "openai_compatible"
base_url = "https://chat-ai.example.invalid/v1"   # openai_compatible only
key = "kisski"
models = []                                 # empty: every model the provider lists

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
agents_at_once = 5                          # or "unlimited" (CN-14)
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
- **An agent's environment is an allow-list** of the connector's (security review M-6;
  `src/routes/acp/agentEnvironment.ts`): the operating system and program paths, home and
  user, locale, temporary folders, proxies and certificate authorities, whether a browser
  can open, and each pinned adapter's own variables (`CLAUDE_CONFIG_DIR`,
  `CLAUDE_CODE_EXECUTABLE`, `CLAUDE_CODE_GIT_BASH_PATH`; `CODEX_HOME`, `CODEX_PATH`,
  `CODEX_CA_CERTIFICATE`) or the configured `profile_environment_variable`. No
  `*_API_KEY`, token, cloud credential, SSH agent or `NODE_OPTIONS` reaches an agent that
  other participants steer, for either profile. An agent logs in with its own login
  (`agents login`), which it keeps in its configuration folder; one that relied on a key
  in the user's shell must be logged in instead. Tool runs get an empty environment (P-6).
- Workspaces and profiles are reported to the server by name and access level only,
  never by path ([connector-protocol.md](connector-protocol.md#capability-report)).

### CN-4 · Capability discovery and reporting

- **Agents:** at start and when the configuration changes, the connector starts each
  configured adapter and calls ACP `initialize` only. That gives the agent's name and
  version, `promptCapabilities` (image, audio, embedded context) and `mcpCapabilities`
  (http, sse). It opens no session: opening one can start MCP servers, run hooks or open
  a login page (T3 Code, `docs/internals/providers.md`: "Health checks must not start
  sessions").
- **LLMs of an agent:** ACP lists LLMs only as a session `configOptions` entry with
  category `model`, without capabilities. The connector reports the LLM list it saw in
  the most recent session of that agent, with `models_observed_at`. Before a session
  lists models, Codex's discovered catalogue can supply them; without either source,
  the connector reports none. At start, the connector opens one probe session for each
  ready agent without a session model list, with no prompt or MCP servers, in an empty
  folder; the user can also ask for a refresh. Every hour it opens such a session again
  for each ready agent no session showed LLMs of in that hour, and asks GTA again, which
  lists a route anew once its own recheck time passed. An hourly session that fails
  changes nothing; one refused for a login signs out the default login it opened, and
  only that one (TA-5b). LLMs a provider releases while
  the connector runs so reach the pickers without a refresh (discover-provider-facts;
  Johannes, 25 Nov). An agent offers only the LLMs its program knows: a bundled program
  learns new ones with the connector release that raises its adapter.
  `default_model_id` names the model a new session starts with, as the most recent
  session reported it, or is null when unknown.
  `reasoning_efforts` lists that session's `thought_level` values and names for its
  default model, or is empty when none are offered.
- **API routes:** the configured `models`, or the provider's `GET /models`, and whether
  the key is present (never the key).
- **Status:** `ready`, `not_installed`, `not_logged_in` (when the adapter reports it) or
  `failed` with a problem. "Cached model lists do not establish current access" (T3
  Code): an old list is marked by its `observed_at`.
- **Matching happens on the server** (module C), so there is one place for it (NFR-14).
  The shipped manifest this point first named is replaced by discovered facts with sources
  and reviewed overrides ([capabilities.md](capabilities.md#as-built); ADR-0017). How an
  unknown capability counts is [capabilities.md CAP-3](capabilities.md#cap-3--resolution-and-matching-happen-in-one-place-on-the-server)'s rule: it warns.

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
4. Select the requested LLM and the agent's mode of the Run's permission mode (TA-3) with
   `session/set_config_option`, if the agent offers them. A requested LLM that is not
   offered fails the turn with `model_unavailable` before any prompt.
   The optional `reasoning_effort` selects the agent's `thought_level` after the LLM
   and before any prompt (absent keeps its own effort); an unoffered effort fails with
   `model_unavailable` naming it in the problem detail. "Standard" comes instead as
   `preferred_reasoning_efforts`, the preferred level and the reported levels below it:
   the first one the session offers is selected, else the agent keeps its own, and the
   turn never fails for it. The report's list is a probe session's, and a turn's session
   may offer fewer. `turn.finished`'s `agent.reasoning_effort` is the level the session
   ran with, as the agent states it.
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
   with `agent_failed` and `provider_contact: possible`. Its details name the agent
   (`agent_id`) and the reason. A limit of the LLM account behind the agent is
   `usage_limit`, with `limit` (`five_hour`, `weekly`, `rate` or `usage`) and `resets_at`
   (an ISO instant, or `null`). The limit is read from the adapter's error data
   (codex-acp's `codexErrorInfo`, claude-agent-acp's `errorKind`). Claude Code's own
   5-hour and weekly limits come with no data, so they are read from its fixed words, as a
   last resort. Neither adapter gives the reset as data. It is read from each one's fixed
   words: Claude Code names its zone, and Codex writes in the PC's zone. A time that names
   no single instant gives `null`. The Run words the limit and offers a sign-in with
   another account on the PC's page.
9. Journal the result, send `turn.finished`, keep it until `turn.finished.ack`.

The result holds every agent message of the turn in order (the last is the answer), the
local tool calls (kind, status, title, workspace-relative paths; no content), usage, the
agent's name and version and the LLM actually selected, and whether the session was
continued, fresh, isolated or resumed.

What leaves the PC in three kinds ([ADR-0046](../adr/0046-connector-sets-up-the-pc.md) D-4; the
identity fields' scope is the orchestrator's provisional decision of 15 Nov):
- **Failure texts** are DMW's wording only; another program's text stays in the PC's log.
- **Identity fields** (the agent's name and version, the LLM ID it confirms, uv's version) are
  provenance, discovered at run time: they are sent only if they pass a shape check with a
  bounded length. Otherwise the name becomes the agent's ID on this PC and the other fields
  become `null`. The raw value goes to the log (`acp_agent_identity_unchecked`).
- **Transcript** (agent messages, tool-call titles) is the agent's own text, relayed as written. Isolated and resumed sessions are closed after the
turn. **As built (F105, 28 Oct):** the journal keeps each session key's agent session ID
(processes.md E-2); a `resume` turn reopens the session its `resumes` key names, in the
same working folder, with `session/resume`, else `session/load`, as the adapter's
`initialize` advertises, and is rejected `agent_session_unavailable` before any provider
contact when it can't ([workflows.md, As built: talk with the agent](workflows.md#as-built-talk-with-the-agent-f105-2026-10-28)).

### CN-6 · Running a turn with an API key

GTA calls the provider ([ADR-0020](../adr/0020-llm-api-access-through-gta.md)); the
connector keeps the session and DMW's tools.

- **One API kind per provider:** `openai`, `anthropic`, `gemini` or `openai_compatible`
  (KISSKI and other OpenAI-compatible servers, with a `base_url`). GTA picks the newest
  native API: OpenAI Responses (`store: false`), Anthropic Messages, Gemini
  `generateContent`, chat completions.
- **Messages:** a new session, `fresh` or `isolated`, starts with the `agent_instructions` block
  as the system message; the other blocks form one user message, a step's own `step_instructions` included,
  which is never a system message (WD-1+3 D-2). `schema/turn-messages/golden.json` holds the
  cases this connector and the server's own keys both reproduce. A `continue` session appends to the
  history kept in memory for that session key, as GTA messages with their opaque provider
  state (encrypted reasoning, thinking blocks, thought signatures), which go back unchanged.
  History is never written to disk.
- **Caching:** every request of a Thread carries the same `prompt_cache_key` (a hash of the
  Thread ID), and the tools are sorted by name, so the prompt prefix stays the same.
- **Tools:** the DMW tools of the turn, listed through the MCP client (CN-7), become GTA tool
  definitions. Before an LLM's first turn with tools the connector asks GTA for its probe
  (Q-93): GTA probes once and caches the answer. Native tool calls where the probe saw one,
  GTA's emulated tool calls otherwise. Each call goes to the MCP endpoint; its result goes
  back as a tool message. The loop ends when the LLM calls no tool, or at the turn's
  `maximum_tool_rounds` (stop reason `max_turn_requests`).
- **Streaming:** GTA's `completion.event` text deltas become `message_delta` progress; the
  first event confirms provider contact.
- **Usage:** one record per request from GTA's usage (input, output, cached input, cache
  writes, reasoning); unknown stays `null`; cost stays `null`. The turn's `agent` names the
  GTA that ran it: version, Git commit, contract and environment digest.
- **Errors:** GTA retries transient failures itself; the connector does not retry. A
  response cut off at its output limit ends the turn as `max_tokens` with its partial text,
  never sent again. GTA's `gta_code` maps to the problem: `authentication` →
  `provider_authentication_failed`, `insufficient_credits` →
  `provider_insufficient_credits` (the server adds the next allowed route),
  `rate_limited` → `provider_rate_limited`, `context_too_long` → `context_limit_exceeded`,
  anything else → `provider_request_failed` with the code, never a provider's text. GTA not
  starting → `agent_unavailable`.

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
- Every URL the server sends, the MCP endpoint and the upload URL, must have exactly the
  paired server's origin and no credentials; otherwise the turn is rejected with
  `protocol_message_invalid` before anything starts, and no token leaves. The connector's
  own MCP client, the stdio bridge and uploads refuse redirects (security review M-5).

### CN-8 · Permissions and isolation on the PC

Johannes (Q-24): configurable by the user. The default profile `dmw_tools_only` is the
Q-24 proposal; the host picks the profile per Thread in the web app, by name.

- The agent's working folder is the Run's box ([threads.md T-3c](threads.md#t-3c--a-runs-box-on-its-host);
  provisional, 1 Dec, awaiting acceptance). A profile's workspace is opened beside it.
  The box is read and edited under every profile, but its `inputs/` and skills; the
  workspace follows the profile's `read` and `write`. This replaces the empty folder per
  session, and the one-file exception T-3b made for the step's draft.
- The connector offers no client file system or terminal (step 3 of CN-5), and answers
  every `session/request_permission` from the profile:

| ACP tool kind | Answer |
|---|---|
| `read`, `search` | at least one location, each inside the box, or inside the workspace when `read` allows |
| `edit`, `delete`, `move` | at least one location, each inside the box but not its `inputs/` or skills, or inside the workspace when `write` allows; none in the agents' own configuration (`.claude/`, `.codex/`, `.gemini/`, `.agents/`, `.mcp.json`), whose hooks, skills and MCP entries would turn a write into running commands (security review M-8) |
| `execute` | `execute` setting; `sandboxed` (the built-in default) only where the agent's `command_sandbox` confines commands to the box (T-3c) |
| `fetch` | `fetch` setting |
| `think` | allow |
| `switch_mode`, `other` | deny, except calls of the `dmw` MCP server and of allowed skill servers |

- A Run's `permission_mode` (TA-3) the agent does not offer, or does not take, fails the
  turn with `agent_unavailable` (reason `permission_mode_unavailable`, the agent's ID and the
  Run's `permission_mode`) before any prompt, instead of running the agent in a mode the Run did not choose (security review
  M-8). The Run's host chooses another under **Runs with**. The mode decides what the agent
  asks about; what it asks is answered from the profile as below.
- The answer uses the agent's own option IDs (T3 Code: "a display label is not
  necessarily a valid reply") and always the `allow_once` or `reject_once` kind, never an
  `always` kind, so an agent cannot remember a wider grant. Without a fitting option the
  turn is cancelled (`permission_answer_impossible`).
- **Honest limit:** this is not an operating-system sandbox. "Prompt instructions and
  tool denial do not create a native sandbox" (T3 Code, `docs/internals/providers.md`).
  An agent can still act within what it does without asking. The default agent setup
  extends the user's configuration ([agent-profiles.md](agent-profiles.md)). Connector
  permission profiles still control allowed PC actions. Neither configuration choice is
  an operating-system sandbox; a stronger boundary (a container or a separate OS user) is
  open in Q-46.
- An `ask` setting, which would show the request to the host in the web app, is not in
  the MVP (Q-46).

### CN-9 · Keys stay on the PC by default (FR-CONN-4)

- API keys live in the OS keychain (Windows Credential Manager, macOS Keychain, Secret
  Service on Linux) through the `SecretStore` port, under service `dmw-connector` and
  account `<key name>`.
- `dmw-connector keys add <name>` reads the key from a hidden prompt, never from an
  argument or a file. `keys list` shows names only.
- Without a usable OS keychain the connector stops with a clear error (fail closed, as
  v1 Connect did). Q-48 decides fail closed without a usable OS keychain; no
  encrypted-file fallback is accepted.
- A key is read at the moment of a provider request and held only for that request.
  It never goes to the server, into a turn result, a log or an agent's environment.

### CN-10 · The optional account keychain, end-to-end encrypted

So a user can have their keys on every PC they pair, while the server holds nothing
readable (FR-CONN-4, Q-17: "state of the art"). Not built; after the MVP (requirements §11:
Johannes, 28 Oct, night, "keychain postpone i will pick it up myself when it is time"). Format `dmw-keychain/1`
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
  ([connector-protocol.md](connector-protocol.md#keychain-after-the-mvp)).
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
  `failed` with `turn_timed_out`. The connector does nothing more for a step's draft:
  the server, which ran its checks, hands in the draft the last check passed
  ([threads.md T-3b](threads.md#t-3b--an-agent-steps-large-output-is-a-draft-file)).
  So every released connector, 0.1.13 included, gets it unchanged.

### CN-12 · Crash, reconnect and the journal

- **Journal:** one JSON file per server in the connector's data folder, replaced
  atomically (write, flush, rename). It holds each accepted turn's ID, Thread, state and
  times, and every result not yet acknowledged. No prompts or outputs beyond the result
  being delivered.
- A turn ID already in the journal is never started again; a repeated `turn.start` is
  answered with the turn's current state ([connector-protocol.md](connector-protocol.md#delivery-acknowledgements-and-idempotency)).
- **Reconnect** with exponential back-off and jitter (1 s doubling to 60 s). On
  reconnect, the hello lists running turns and live session keys, and every
  unacknowledged result is sent again. A result journaled before the connector last started
  (perhaps by an older version) goes again with its problem code's title as the detail, its
  `details.reason` alone, and checked agent identity and runtime version; the journal's
  stored shape is unchanged.
- **Connector restart:** turns that were accepted but not finished are reported
  `failed`, `turn_interrupted`, `provider_contact: possible`. Their agent processes died
  with the connector; children are started so that they do. Sessions are gone; the
  server makes the next turn `fresh`.
- **A stop is bounded** (E1, 26 Nov: the tray's Quit left `run` and a hung adapter running).
  Once a stop is asked for (the tray's Quit or Pause, the end of its channel, Ctrl+C), `run`
  has 7 s to end its turns, sessions and programs, below the tray's 10 s. It tells the tray
  what it waits for ("Stopping…", with the running turns and programs it started). Past the
  7 s, every program it started (`spawnProcessTree`: adapters, probes, tools, GTA, logins) is
  killed with its tree, the log keeps `connector_stop_overdue` if it can, and the process
  exits. A probe's adapter, which the end does not wait for, is killed once the run ended, and
  from then on no program starts. Open: a tree whose `taskkill` fails is reported in the log
  only; the update's `stop_when_idle` end has no deadline yet.
- **Quit leaves nothing running** (#294, 18 Dec: three connector processes ran on one PC, two
  of them since 14 Dec). Past its 10 s the tray ends the connector with its tree on Windows
  (`process_tree.rs`), not the process alone, and Quit also ends a `pair` under way. Before
  the Windows installer replaces or removes the files, it ends this installation's tray, waits
  for its connector's own end, then ends with their trees whatever of it still runs, a
  connector left over from an earlier tray included (`windows/stop-installed.ps1`, matched by
  full path), so an upgrade never runs beside the old version. A second start of the tray hands
  over to the running one (Tauri's single-instance plugin), and `connector.lock` keeps a second
  `run` for the same server off the PC; a lock whose process ID now runs another program than a
  connector is stale and taken, since a connector ended by force leaves its lock behind.
- **Agent crash** during a turn: `failed`, `agent_failed`, `provider_contact: possible`;
  `session.closed` is sent for the lost session.
- **A session that does not open** (#203): `failed`, `agent_failed`, `provider_contact: none`.
  The problem and the log line `acp_session_open_failed` name the stage (`program_start`,
  `initialize`, `session_new`, or `session_config` for setting its LLM, effort and mode before
  the prompt), the reason, the ACP error's code and the program that ran
  (bundled or the PC owner's own, its version and the tested one). The detail names the next
  action on the PC's page. Beside DMW's words, a Run gets the agent's own words in
  `details.agent_message`, as for a failed prompt (`acp_prompt_failed`), redacted and bounded
  (D-4; Johannes, 2 Dec 17:22: "Redacted and bounded (Recommended)"): the connector redacts keys, tokens, a
  URL's credentials and the user's folder in a home path, and cuts them to the registry's bound;
  the server redacts them again with its secret patterns. The PC's log keeps them whole.
  Each request that opens it is bounded: `initialize` by `agent_initialize_timeout_seconds`,
  `session/new`, `session/resume`, `session/load`, `session/set_config_option` and
  `session/set_mode` by `agent_session_open_timeout_seconds` (default 60), each on its own. At the limit the adapter's process tree is stopped and the reason is
  `timed_out`; a reopening that runs out is `agent_session_unavailable` and says so. A Stop
  or the turn's own time limit while it opens or sets it up ends the wait at once and stops
  the tree, as CN-11 says, with `provider_contact: none`; a continued session ends with it.

### CN-13 · What is logged where

| Where | What | Never |
|---|---|---|
| Connector log (rotating JSON lines in the data folder) | message types, turn and session IDs, durations, sizes, statuses, error codes, agent and LLM names; a failure's own text from the program that failed (an agent's error message, uv's, the system's), which may name a local path: it stays on this PC, and a Run is told DMW's words instead (agreed 15 Nov) | keys, tokens, the keychain secret, a URL's credentials, prompts, agent answers, tool arguments, file contents |
| Protocol trace (off by default; `run --trace-protocol`, with a warning) | ACP and hub frames, local only, for debugging | uploaded anywhere |
| Server log | connections, authentication results, message types, IDs, sizes, durations, error codes | payloads, tokens, signatures, keychain data |
| Thread log | the turn result (CN-5) | keys, tokens, local paths outside the workspace |

Redaction runs on every log line: values shaped like keys, DMW tokens, bearer tokens of any
length and a URL's user and password (a password holding "@" included) are replaced before
writing, as a second line of defence.

### CN-14 · Agent process slots: an idle session gives way (X-2, 29 Oct)

Status: accepted by Johannes, 30 Oct, with the limit as a connector setting (PK-2); it amends
[ADR-0007](../adr/0007-thread-log-and-agent-sessions.md#amendment-2026-10-29-idle-sessions-give-way-x-2).
Before it, a live Thread kept its agent session, and so its adapter process, until the Thread
was saved, closed or handed off. With four idle sessions held, a fifth live Thread's agent
turns were refused as busy for as long as the others stayed live, and the app said the agent
was working (X-2, the workflow walks of 29 Oct).

- **The setting.** `[limits] agents_at_once` is a number of slots, 5 by default, or
  `"unlimited"` ("limited or unlimited and have a medium default limited like 5", Johannes,
  30 Oct). The PC owner changes it on the PC's own page. It replaces the two limits before it,
  `maximum_concurrent_turns` (2) and `maximum_agent_processes` (4); tool runs keep their own
  limit, `maximum_concurrent_tool_runs`.
- **Slots.** Every live agent session holds one slot, and so does a session being opened
  from the moment its turn is accepted, and an API-key turn while it runs. At most
  `agents_at_once` are held: a new adapter starts only once the one giving way to it has
  ended. Unlimited, every turn gets a slot and no session gives way. Lowered, it applies to the
  sessions already open: before a turn continues one, idle sessions beyond the limit give way,
  the least recently used first, and a turn that needs a slot waits for as many as it takes; a
  busy session keeps its slot until its turn has ended.
- **Who gives way.** When a turn needs a new session (`fresh`, `isolated`, `resume`) and no
  slot is free, the idle session used least recently gives way: the one whose last turn
  ended longest ago. Admission decides it in the same step as accepting the turn, so the slot
  it saw free is the one the turn takes. A session a turn runs in, or has been accepted for,
  never gives way. With every session busy, the turn is refused `connector_busy`, retriable,
  as before.
- **Closing it.** `session/close`, answered or not within `cancel_grace_seconds`, then the
  adapter's process tree; its working folder is released. The server is told at once with
  `agent_session.closed`, reason `evicted`. A `continue` turn that arrives for it afterwards
  is refused `agent_session_unavailable` before any provider contact, so the server asks again
  as `fresh` ([threads.md T-5](threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth)).
  A new session of a Thread and agent whose earlier one is still closing, as after the
  server's `agent_session.close`, waits for that end, which the steps above bound, and is
  not refused: one Thread and agent hold one working folder at a time.
- **Only where agreed.** The connector lists `agent_session_eviction/1` and evicts only where
  the server's welcome agreed to it. Against an older server it keeps every idle session, as
  before.
- **The cost (F106).** A Thread keeps its agent's cached context only while it keeps its
  slot. An evicted Thread continues from its log; its next turn starts a new session with its
  preamble. The Thread used last keeps its session longest, so the steps of one Workflow
  running one after another keep theirs. A PC owner who runs more Threads at once raises
  `agents_at_once`.
- **Reported.** The capability report's `maximum_concurrent_turns` is the setting: a number,
  or `null` for unlimited. A Thread whose turn waits says on which PC, how many agents run
  there at once, and links to that PC's own page.
- **An older configuration** keeps working, and the PC owner's file stays as it is. A
  `[limits]` table with the old keys and no `agents_at_once` is read into it: if neither old
  key differs from its old default, the new default applies; otherwise `agents_at_once` takes
  `maximum_agent_processes` if the owner changed it, else `maximum_concurrent_turns`. Once
  `agents_at_once` is written, the old keys are ignored; the PC's own page comments them out
  when it writes the setting.
- **Installed connectors 0.1.2 to 0.1.4** never evict and never send `evicted`. A turn they
  refuse as busy waits in the server's queue and is offered again every few seconds; the Thread
  says it waits for a free slot on that PC, and it starts by itself once one is free, for
  example when another Thread is saved or closed. Connectors before PK-2 report their turn
  limit, 2 by default.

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
file), `--trace-protocol`. Without `--server`, a command serves the only server in the file, or of several the one
this PC paired with last, or whose install command ran last (Johannes, 26 Nov 13:31, F118 updated), which pairing records (`active-server.json` in the data folder; pairings from
before that record go by their pairing times), so the tray's `run` after pairing serves the server just
paired (F118). Commands a running connector advertises name its server with `--server`. `forget` removes
what pairing added: the key, the pairing record and the server's `[[servers]]` entry. Values the server announces (heartbeat interval, frame limit)
override nothing local; the connector takes the smaller frame limit of the two.

## Quality

- **NFR-6:** keys only in the OS keychain or decrypted in memory for one request; the
  account keychain decrypts only on the PC; logs redact.
- **NFR-5:** every failure becomes a `turn.rejected` or `turn.finished` with a problem
  using the shared codes; nothing is dropped, an unknown provider outcome is reported as
  `provider_contact: possible`.
- **Memory:** one adapter process per active session, at most `agents_at_once` unless the
  PC owner set it unlimited; an idle session gives way to a new one (CN-14); turns while every
  slot is busy are rejected as busy and re-sent by the server.

## Testing

Offline: protocol messages validate against the exported schema and the shared examples;
the hub client against a scripted fake server (auth, heartbeat loss, reconnect, re-sent
`turn.start`, unacknowledged results); the ACP route against a scripted fake agent built
with the ACP SDK (updates, permission requests per profile, cancel, crash); agent process
slots through the turn runner and the real ACP route (CN-14: an idle session gives way, the
least recently used first, a busy one never, none against a server that did not agree); the API-key
route through the real pinned GTA against a local fake OpenAI-compatible server (probe,
tool loop, cached tokens, exhausted quota, output limit, refused key); GTA's contract
against the pinned GTA's export; journal
recovery after a kill; keychain round trip, rewrap and rotation with fixed test vectors;
redaction. Manual, before each release: a real Claude Code and Codex session against a
local server with fictional data (architecture §10: recorded sessions keep the agent
layer honest).

## Open points

Q-46 (agent isolation defaults, `ask`, sandbox), Q-48 (no OS keychain), Q-93 to Q-95 (from
the provider work below). CN-4's manifest is replaced by discovered facts
([capabilities.md](capabilities.md#as-built)); the connector gains a tool runtime, skill delivery,
caches and session resume ([processes.md P-4 to P-6, P-10, P-15](processes.md#p-4--where-tools-run)). Signed installers and running as a background service come after the MVP.

## Carry-over

None. v1 Connect (`legacy/dmw/datamodel-workflow-refactor/connect/`) is evidence for
pairing with a short-lived code, failing closed without a keychain, dedicated agent
profiles and never replaying a call; it is Python and is not carried.

## As built: device identity per data folder (2026-10-25, M3-9-C2)

CN-2's device credentials use the OS-keychain service `dmw-connector-device`. Each
account name combines `installation:`, the SHA-256 of the canonical data-folder path,
and the paired server origin. Filesystem aliases resolve to the same folder; Windows
paths are case folded. Different data folders on one OS account can pair with the same
server independently. Pairing, startup and `forget` use this scope through
`identity/installationDeviceKeyStore.ts`, wired in `cli/commandContext.ts`. API keys
retain CN-9's account-wide storage.

On first load, an installation without a scoped key can migrate the old origin-only
entry. Its local `pairing.json` must name that origin and the old key's public key.
The connector writes the scoped entry before deleting the old one; no re-pairing is
needed. An unpaired folder or a folder with a different public key cannot adopt or
delete that entry. `forget` removes only its scoped key and any matching legacy entry.
A data folder moved to another canonical path needs to pair again. This fix cannot
recover a private key already overwritten before the upgrade.

`test/identity/installationDeviceKeyStore.test.ts` uses a fake keychain to cover two
data folders on one origin, restart and deletion isolation, independent origins,
filesystem aliases, and guarded legacy migration. No real keychain is used by these
tests.

## As built: ACP working folders (2026-10-25)

`workspaces/workingFolders.ts` creates each temporary ACP session folder empty at a
deterministic path under `session-folders/`, keyed by Thread and agent. Before opening
the session it removes leftovers at that path; if removal fails, opening fails. Session
release deletes the folder, and startup removes leftovers. This preserves CN-8's new,
empty folder per session while reusing its path, so harness profile entries accumulate
per Thread and agent rather than per session. Named workspaces are unchanged.

Folder names use `config/paths.ts`'s character allow-list, bounded readable prefixes,
and a digest of both opaque IDs to separate sanitized and case aliases. Admission
protects a live session key, not every session of a Thread. The working-folder owner
therefore reserves the path through opening, the live session, and asynchronous
deletion. A second session for that Thread and agent is refused with
`agent_session_unavailable` and a message asking to close the existing session first.
Startup cleanup skips reserved paths. Continued turns keep their existing session.

Each opened session, temporary or in a named workspace, also gets a memory folder of its
own beside the session folders: `session-folders/<session name>.<12 hex>.memory`. Claude
Code's auto memory points there while a turn keeps memory off (agent-profiles.md AP-4).
The name is per session, not per Thread and agent, because two live sessions of one
Thread and agent can share a named workspace. Release deletes it, and startup removes
leftovers with the session folders while keeping live sessions' folders.

No harness profile state is deleted, including from the user's own home (`extend`).
Dedicated DMW-profile transcript cleanup is not built. Fictional-home tests cover
empty starts despite leftovers, path reuse, Thread and agent isolation, concurrent
session refusal, deletion races, and preserving user-home transcripts. No live turns
were run for this change. CN-8's wording is unchanged.

## As built: providers and capability facts

Agents receive an allow-listed environment. Each `[agents.<name>]` entry can add
non-secret `env = { NAME = "value" }` values or `env_passthrough = ["NAME"]` from the
connector's own environment. Missing passthrough names are omitted; explicit values
win. Dedicated profiles still use their isolated configuration folder. Credential
names (including API keys, tokens, secrets and `ANTHROPIC_*`) are refused with a
configuration error; the connector never forwards the parent session's API key.

For a Claude Code login in another folder, set
`env = { CLAUDE_CONFIG_DIR = "C:/Users/your-name/.claude-balanced" }` under
`[agents.claude-code]` with `profile = "user"`. This points Claude Code at its own login;
DMW does not read the login files. For local setup, use
`just configure-local native "C:/Users/your-name/.claude-balanced"`, or
`uv run --no-project --python 3.13 scripts/local_setup.py configure-local --claude-config-dir "C:/Users/your-name/.claude-balanced"`.
This option has no shared default and is preserved when local setup runs again.
The folder must hold a stored login: a session that signs in through environment variables
(a harness's `ANTHROPIC_*` values) leaves none, and the connector does not forward those,
so every turn fails with "Authentication required" (2026-10-20). Prefer
`profile = "dedicated"` and sign in once into `agent-profiles/claude-code` with
`claude auth login`; it works without a local browser, since the sign-in page shows a code
to paste back.

Every provider of [ADR-0019's scope](../adr/0019-agent-runtime-port.md#acceptance-and-provider-scope-2026-10-20)
is configured by `just configure-local` (`scripts/templates/connector.local.toml`); none is
commented out. Capability discovery is in [capabilities.md, As built](capabilities.md#as-built).

| Provider or agent | Route | Discovery | Verified |
|---|---|---|---|
| Claude Code | ACP, `@agentclientprotocol/claude-agent-acp` | `initialize`; session options (`thought_level`); context window from `usage_update` after each completed turn | live: one turn with a fictional MCP tool, called and answered |
| Codex | ACP, `@agentclientprotocol/codex-acp` | `initialize`; session options; its LLM catalogue (`codex debug models`: context windows); `usage_update`; `capabilities probe codex` lists its LLMs and catalogue | live: one turn in `read-only` mode, its MCP tool approval answered; the catalogue read against the installed Codex (2026-10-26) |
| Gemini CLI | ACP, `gemini --experimental-acp` | `initialize`; session options | not installed on the build PC; `status` says `not installed` with the next step |
| OpenAI | API key through GTA, Responses API | GTA's listing (IDs only), GTA's probe | GTA's own offline tests |
| Anthropic | API key through GTA, Messages API | GTA's listing (limits, thinking), GTA's probe | GTA's own offline tests |
| Gemini | API key through GTA, `generateContent` | GTA's listing (limits, thinking), GTA's probe | GTA's own offline tests |
| KISSKI (GWDG) | API key through GTA, chat completions | GTA's listing (IDs only), GTA's probe | the real pinned GTA against a local fake: a streamed turn with a tool call and cached tokens, an exhausted daily quota, an output limit, a refused key |

**Context windows of agents** (D17, 2026-10-26; [capabilities.md](capabilities.md#context-windows-and-unknown-facts-d17-2026-10-26)).
ACP names no context window, so the connector reads two places, each a fact with its source:

- `src/capabilities/catalogues/`: the agent's own installed LLM catalogue, `reported`.
  For codex-acp it runs `codex debug models` with the program and `CODEX_HOME` its sessions
  use (`CODEX_PATH`, else the `@openai/codex` it depends on) and reads `context_window` per
  LLM `slug`. `[agents.<name>] model_catalogue = { command, format }` names another.
  Evidence names the format and the program's name, never an argument. The report's facts
  share one budget (`capabilities/reportFacts.ts`): invalid ones are left out first, the
  catalogues share what the other facts leave, one claim per identity (stated over
  estimate, then the newer), and `AgentReport.model_catalogue` counts what was left out;
  a route whose host overrides exceed the limit is reported failed with
  `configuration_invalid`, naming the entries; optional facts left out are counted in
  `omitted_facts` and never block. The fact store keeps each route's newest 1,000
  observations.
  Every fact carries `provenance`. `capability-facts.json` is format `/2`; loading `/1`
  drops its route-wide observed windows, and a file of an unknown format is kept unread
  and unwritten. `AcpAgentConnection` keeps each session's config options for its life.
  `childProcess/boundedOutput.ts` runs it read only: input closed, the agent's start time
  limit, 8 MiB of output, the process tree ended on overrun. It runs when the agents are
  discovered (start), on `capabilities.refresh`, and again when a turn's `initialize` shows
  a newer agent version.
- `routes/acp/contextWindows.ts` and `capabilities/facts/observedWindows.ts`: the last
  `usage_update.size` of a completed turn, `observed` with provenance `estimate` (a hint
  the server never decides with), filed under the LLM the session confirmed then (the
  `setConfigOption` answer, then `config_option_update`); none without a confirmed LLM.
  An estimate never replaces a size an adapter marked as the provider's.
  `FactStore.observed` keeps it in `capability-facts.json`; a repeated value does not
  rewrite the file or send a report.

`capabilities.refresh` now has a sender: **Look again on this PC** in **Go live…** calls
`POST /api/connectors/{id}/capabilities/refresh` (the owner only; `connector_offline` when
not connected), and the web app reads the route options again until the new report arrives.

**The GTA sidecar** (`src/gta/`, ADR-0020). `[gta] requirement` pins GTA by Git commit with
the extras the four providers need; it is the one place the commit is named
(`scripts/local_setup.py` reads it from the configuration schema's default). The connector
installs it with the Python tool runtime's `PythonEnvironments`: a locked environment under
`gta-environments/`, every distribution hash-checked and GTA identified by its commit, so
the environment digest names exactly what ran. `GtaSidecar` is an explicit state machine
(`stopped → starting → ready → restarting | failed → stopping → stopped`): it starts on
the first use of an API route (about 3 s, plus the install the first time), passes the
routes with their keys from the keychain in `initialize` (again when a key changes; never
logged), keeps GTA's capability cache in `gta-cache/`, restarts after a crash with the
hub's back-off, and stops with the connector (`shutdown`, then a kill after 5 s). The
contract types in `src/gta/generated/` are generated from `schema/gta/`, which
`npm run gta:generate` exports from the pinned GTA; a test fails when they differ.

**The boundary is checked.** `connector/scripts/check-provider-boundary.mjs`, part of `npm run check` and so of `just check`, fails when a provider SDK (`openai`, `@anthropic-ai/sdk`, `@google/genai`, …) is a direct dependency, or when a file in `src/` outside `src/gta/` and the generated folders names a provider host or a provider's request field (`cache_control`, `prompt_cache_key`, `thought_signature`, `generationConfig`). The lists are in `scripts/provider-boundary.mjs`; ACP adapters are allowed. The request with its prompt cache key is built in `src/gta/gtaRequests.ts` for that reason.

**OpenAI Responses and strict tool schemas.** Without `strict`, the Responses API
normalizes a function schema into strict mode when it can, which makes every optional
property required ([function calling](https://developers.openai.com/api/docs/guides/function-calling)).
16 of DMW's 18 MCP tools have optional properties. GTA's contract 1.1.0 has an optional
`strict` on `ToolDefinition` (Q-96), and `src/gta/gtaRequests.ts` sends every tool with
`strict: false`: OpenAI Responses and KISSKI pass it on, Anthropic and Gemini ignore it.
GTA's OpenAI adapter is `openai-responses/3` from that commit on, so a cached OpenAI tool
probe runs once more.

**Codex and MCP tool approval (Q-54).** codex-acp 2.2.2 does not use elicitation for an MCP
tool call: it sends `session/request_permission` with the call's ID only, `kind: "execute"`
and `_meta.is_mcp_tool_approval: true` (options `allow_once`, `allow_session`,
`allow_always`, `cancel`); the call itself was titled `mcp.<server>.<tool>`. The profile's
rule for `execute` would have denied DMW's tools. The connector now decides a request the
adapter marks as an MCP tool approval by its server, from the earlier title or the
request's `rawInput.server`/`serverName`: allowed for `dmw` and the turn's skill servers,
denied otherwise, always with `allow_once`. Without the adapter's mark, an `execute` stays
a shell command. Observed live with fictional data on 2026-10-19 (Codex 0.160.1 in the
adapter, `read-only` mode).

**Codex's own tools and the profile** (RG campaign, 2026-10-20, finding RGC-1). Codex asks
`session/request_permission` only for what its own sandbox does not allow. In `read-only`
mode it read the user's repository with PowerShell and ran Python while the profile said
`read` and `execute` = deny, and with `profile = "user"` it also brought the user's ChatGPT
apps, plugins (computer and browser use), sub-agents and own MCP servers into the Thread.
The connector now sets `CODEX_CONFIG` for every Codex session from the turn's profile
(`src/routes/acp/codexSessionConfig.ts`; codex-acp merges it into the session's
configuration, nested tables only, dotted keys are ignored): `apps`, `plugins`,
`computer_use`, `browser_use`, `in_app_browser`, `multi_agent`, `goals`,
`image_generation` and `memories` always off, with `memories = { generate_memories = false,
use_memories = false }` (since 7 Nov 2026: neither alone stopped Codex from using or writing its
memories in a DMW turn, agent-profiles.md AP-4); `shell_tool`, `unified_exec` and `code_mode_host` off when
`execute` is denied; `web_search = "disabled"` when `fetch` is denied. Checked live: the
shell, apps and plugins are gone. **Not closed:** the user's own `[mcp_servers]` stay,
because codex-acp replaces the session's `mcp_servers` key with DMW's server and Codex
merges that with the user's file, and Codex runs them without asking. Only `profile =
"dedicated"` (its own `CODEX_HOME`, logged in once with `dmw-connector agents login codex`)
keeps them out; the local template should default to it ([roadmap inputs](../roadmap-inputs.md)).

**Agent commands** are found on `PATH`. Claude Code's and Codex's own installs are also found in the folders their
installers document and their apps keep them in (`AgentProgram.installPlaces`: Claude Code's native `~/.local/bin`,
npm's global folder on Windows, Homebrew; the Claude Code the Claude app downloads for its Code tab, and the `codex`
the ChatGPT app carries, newest version first), which a connector started outside a shell may not have on `PATH`
(F117, 4 Nov). Where none is found, the PC owner points at the program once on the PC's page ("Choose the program…"),
which is written as the agent's `env` path its adapter reads (`CLAUDE_CODE_EXECUTABLE`, `CODEX_PATH`) and wins over
every other place. npm's `claude.cmd` only forwards to the native `bin/claude.exe` its package names, which the
connector runs instead, since the Claude adapter starts its program without a shell (`AgentProgram.npmPackage`); npm's
`codex.cmd` runs as it is, through its Node script. On Windows, "Check again" on the PC's page first takes in the
folders of the PATH Windows now gives a new program (the machine's, then the user's, from the registry) that the
connector's own lacks, appended, so a program, or the Node it needs, installed while the connector ran is found
(`childProcess/systemPath.ts`). On Windows an npm
`.cmd` program is started through `cmd.exe /d /s /c` with each argument quoted, and arguments `cmd.exe` would expand are
refused. `install_hint` and `login_hint` are what `status` says next.

**Agents' LLMs before the first turn.** At start, `run` opens one session without a
prompt for each ready agent whose LLMs it does not know yet, and reports the LLMs and
what the session's config options say, as `capabilities.refresh` would. Those options come
from `session/new`, before an LLM is chosen, so a `thought_level` option counts as
`reasoning` for the LLM the session starts with and for the agent's default (the route
with no LLM). Without this, a step that requires `reasoning` could not start on an agent
until a turn's session had reported it (found rehearsing MVP 2 on a fresh PC, 2026-10-19).
ACP agents report no context size; a step that requires `context_tokens` needs a project
override, which **Go live…** offers.

**`status`** shows each agent (ACP `initialize`, then the probe session "Check again" opens
and closes without a prompt, since an expired login still answers `initialize`; CW-2) and API route (GTA's LLM listing
and route status, no LLM request) as ready, not installed, not logged in, missing key or
key refused, with the next step, and the GTA version that runs. **`keys set`** checks a
key on every route that uses it through GTA's listing and route status, both free, and
stores it only if the provider accepts it (`ok`, `rate_limited` or `insufficient_credits`).

## As built: the Python tool runtime, workspace files and uploads

The second tool runtime (processes.md P-6) plugs into the same `ToolRuntime` interface as
Node. A runtime now has a `prepare` step before the tool's time starts; Node's does nothing.

| | Node | Python |
|---|---|---|
| Program | the connector's Node, `--permission` | the tool's environment, `python -I -B -X utf8 dmw_tool_launcher.py <tool>` |
| Environment of the process | empty except `DMW_RUN_FOLDER` | the same, plus the run's memory limit and granted paths (no secrets) |
| Reads | run folder, opted-in workspace | the same, plus Python's own folders; by audit hook |
| Writes | `out/`, a `read_write` workspace | the same; by audit hook |
| Child processes | refused by the permission model | refused by the audit hook; on Windows also by a job object (one process), on macOS by `RLIMIT_NPROC` 0 |
| Network | not governed (review is the boundary) | sockets and DNS lookups refused by the audit hook |
| Memory | `--max-old-space-size` | the memory it really holds, never its address space (#208): a Windows job object (committed memory); elsewhere the launcher, as its supervising parent, ends it once its resident memory passes the limit |
| Threads | not set | the numeric libraries' thread pools (`OMP_NUM_THREADS`, MKL, OpenBLAS, Accelerate, numexpr, rayon) get the step's share of this PC's cores: the cores the system offers the connector, divided by `limits.maximum_concurrent_tool_runs`, at least one (#207; [ADR-0046](../adr/0046-connector-sets-up-the-pc.md) D-3) |
| Time, output size, process-tree kill, stderr cap | the `ToolRunner`'s, the same for both | |

**Honest limits.** Python has no permission model. The launcher's audit hook (PEP 578) is
defence in depth for reviewed code, not a sandbox. After the security review of 2026-10-20
(H-1) it keeps nothing a tool can change: it is a method bound to an exact tuple of frozen
rules and captured C functions, and reads no module global, builtin or closure cell, so
patching `builtins` or `os.path`, or reaching the hook through a traceback, changes nothing
it checks. It also refuses DNS lookups, SQLite files outside the granted writes, SQLite
extensions, `gc` walks, tracing and profiling hooks, other threads' frames, and swapping a
function's `__code__` (test: `pythonToolGuard.test.ts`). What still goes around it: native
code (extension modules and `ctypes`, which wheels such as pypdfium2 and torch need, so it
stays allowed), crafted bytecode (`marshal`), links (not resolved), and checking whether a
path exists (no audit event). At OS level, Windows allows one process per job, macOS none
(`RLIMIT_NPROC` 0); Linux counts threads against `RLIMIT_NPROC`, so it is not set there and
only the hook refuses child processes (seccomp, Landlock or the WASM runtime of Q-82 would
add an OS boundary). On Linux and macOS the launcher first runs as the tool's supervising
parent: it starts the tool in a child interpreter, reads the child's resident memory from
outside it every 50 ms (`VmHWM` in /proc; `proc_pid_rusage` on macOS) and its peak from
`wait4` once it ended, and kills it past the limit with a `MemoryError` line, so the step
reports `memory_exhausted` and names the limit. Neither the tool nor a native call holding
the child's GIL can hold that check up. A burst faster than 50 ms past the PC's own memory
still meets the kernel's OOM killer (a plain failure). Where the PC cannot report a
process's memory, the tool does not run. An address-space
limit (`RLIMIT_AS`, until 0.1.10) refused PyTorch's reservations long before its memory was
in use (#208). Review stays the boundary
(ADR-0015).

**Environments.** `PythonEnvironments` keys an environment by the script block and the
installer settings (platform, `python_preference`, the wheels in `find_links`, the PyTorch
backend), under `<data folder>/tool-environments/<key>/`. It runs `uv venv`, `uv pip compile
--generate-hashes --exclude-newer`, `uv pip sync --require-hashes --compile-bytecode`, and
writes `ready.json` last, so a half install is never used. uv gets the connector's paths and
proxy variables only, never a key. `[tool_runtimes.python]`: `enabled`,
`python_preference`, `find_links` (folders of first-party wheels such as the annual-report
converter), `install_timeout_seconds`, `uv_cache_directory`, `torch_backend` (3 Nov, GPU-1;
[ADR-0046](../adr/0046-connector-sets-up-the-pc.md) D-3): uv's `--torch-backend` for both steps, default `auto`, so a tool that
needs PyTorch gets the build for this PC's graphics card from PyTorch's own index, and `cpu`
opts out; any other value is refused when the file is read. Only PyTorch's own packages come from that index; wheels only and every hash checked
stay. The CUDA build is a far larger first download, which `install_timeout_seconds` has to
cover. A connector from before the setting installs each tool environment once more. The
connector always runs its own uv, never the PC's (Johannes, 17 Nov 09:07): the one
`versions.toml` pins for this system, downloaded when GTA or the first tool needs it and checked
against its sha256 (`tools/python/uvProgram.ts`; plan CI-4.6, BA12-04). So the uv that builds an
environment is the one DMW pins and tests. A `uv` key a connector.toml from before still holds is
read and ignored; environments another uv finished are kept, and one it left unfinished is built
again. A packaged connector also carries the reviewed first-party wheels, each pinned to the
carried bytes' digest. Where DMW pins no uv for the system, the PC offers no Python, and its turns
are refused with `tool_runtime_unavailable`.

**Wheels only, no credentials (security review H-2).** Building a source distribution runs
its `setup.py` or build backend as the user, outside the launcher. So tool environments
resolve and install with `--only-binary :all:`, and uv gets no SSH agent or Git variables
(`SSH_AUTH_SOCK`, `GIT_SSH`, `GIT_SSH_COMMAND`). A first-party package from a private Git
repository, such as `embedding`, comes carried by a release (from 0.1.8), as the reviewed
wheel whose sha256 the manifest pins (connector-release.md RE-2). A connector run from source
finds it in `find_links`: `just tool-wheels` builds every package in `scripts/tool_wheels.toml`
once, from its pinned commit, with the user's own SSH and outside every sandbox, into
`.local/dmw/wheels`, and checks that the wheel has the version tools pin. For a version the
release carries, the carried wheel wins over a `find_links` file of that version (another build
has other bytes); two different `find_links` files of a version nothing carries still count as
ambiguous, and the tool is refused. A tool whose environment can't be set up fails before it
runs, with `tool_environment_failed`, whose message says the cause in DMW's words, never uv's
or another program's (their text stays in the PC's log). A uv step whose message names no
known cause is named by its step (making the Python environment, resolving or installing the
packages) or by this PC's `install_timeout_seconds` it ran past; a pinned uv that could not be
downloaded says whether the network did not answer, its host answered an error status (named) or
the bytes were not the pinned ones. Its
`details.reason` names the kind the Run has its own text for (#206, #207, #214): `tool_pin` (a
pinned package has no wheel, or is on no index), `package_not_carried` (a first-party package
this connector carries no wheel of, named with the version the tool pins) and `network` (uv, or
the download of the pinned uv, could not reach its source), the only one told to check the
internet. Any other cause has no reason. The environment's Python version
comes from `pyvenv.cfg` (`version` or `version_info`, two components or three). The connector's own GTA environment (`gta-environments/`)
is different: the connector installs it, not a tool, from `git+ssh` with the SSH variables,
and it may build; the GTA process itself runs without them.

**Workspace files.** A `workspace_file` input needs the profile's `item_tools_workspace`
(else `workspace_access_denied`). The file is resolved inside the workspace (links
included), copied into `inputs/<name>/` and hashed while copied, so the tool reads exactly
the bytes whose SHA-256 `turn.finished` reports in `input_files`. Limit:
`limits.maximum_workspace_input_megabytes` (1024).

**Uploads.** An output declared with `upload` names a file under `out/`; before reporting
the turn the connector PUTs it to `output_upload.url/<output>` with the turn's token,
checks that the server stored the same SHA-256, and puts `{sha256, size_bytes}` into the
value. A failure fails the turn with `tool_output_upload_failed`. The file must be a regular
file really inside `out/`: a symbolic link, a file reached through a linked folder or one
with a second hard link is refused, so a tool cannot make the connector upload a file of
the user's (security review L-6).

## As built: statement units (2026-10-28)

Superseded on 3 Nov by the tool-agnostic connector (below): the connector knows no unit
kind, and the server sends a scope's units as a file set. Kept as the record of the slice.

Built provisionally, awaiting acceptance of the slice; the protocol change is the
orchestrator's, as the connector protocol's contract authority (batch15-fixes-pages, the
demo's D3 F1). A frozen source scope's units may be of kind `statement` beside `document`,
`segment`, `item` and `term`: one statement of module D's accepted instance data (K-9), its
annotation, targets and reified triples as canonical N-Triples, named
`<result>/statements/<number>`. The server sends `accepted_instance_data@1` and `@2` this way
whatever their size, so a document's accepted data never meets the inline bound; the
connector stages the units as any scope's (`tools/sourceInputs/stage.ts`): it pages the
manifest, checks its digest, fetches the bodies in bounded pages and checks each one's
SHA-256, and a tool reads them as `text_units` through the SDK. The descriptor's format stays
`dmw-source-scope/1`; the new kind is versioned by the feature `statement_units/1`, which a
connector names in `auth.response` (`hubClient.ts`). An older connector, which refuses an
unknown unit kind, is not sent one: the server fails the turn with
`tool_runtime_unavailable`, asking for an update (`connector_hub/dispatch.py`). Every such
refusal, for any feature a tool run needs and its connector lacks, carries `details.reason`
`connector_outdated`, the `feature` and the `connector_id`, so the web shows the one remedy,
an update on that PC, instead of naming every possible cause (PK2-T1, 31 Oct).

## As built: derived data and embedding models on the PC

Two folders under the connector's data folder outlive a tool run, the same for every tool
and runtime (processes.md P-7, ADR-0018, `src/tools/localData.ts`):

- `derived-data/`, read and write: `entries/<sha256 hex>/` holds data a tool derived, named
  by the digest its `derived` value records, so a later run (another turn or Thread) finds
  it again; `work/<name>/` holds a tool's own state between runs, such as the base of an
  incremental index.
- `models/`, read only for tools: a local model a tool's reviewed header names, fetched once
  per PC on first use, after consent: the first run that needs it fetches it after the PC
  owner consented to that tool version, before the tool's time starts, at exactly that
  revision, with the Embedding component's own fetch run from the tool's environment outside
  its confinement (`tools/modelProvisioning.ts`, PK-2). A finished fetch is recorded in
  `models/.dmw-fetched/`: a snapshot folder alone may be a fetch cut short, which the next run
  resumes. Runs that need the same model wait for one fetch, each with its own progress and
  cancel. Its bytes show on the step until the tool starts; a failed fetch fails the run
  `tool_model_unavailable`, saying why. Those bytes, and the 8 GiB a fetch may download, are
  what all of `models/` gains from the fetch's start: huggingface_hub keeps large files in a
  shared `models/blobs/` beside the model's own folder, and files already there count for
  nothing. The tool run itself needs no network.

`request.json` names both (`derived_data_folder`, `model_folder`, in place of the reserved
`model_endpoint`); the SDKs offer `derived_data(digest)`, `derived_work_folder(name)` and
`model_folder()` (Node: `derivedData`, `derivedWorkFolder`, `modelFolder`). An embedding
tool's run also names its embedding model (`model`: location, ID, revision, dimension; SDK `model()`),
which admission accepts only as `local`; the run's runtime identity reports it and
provider contact stays `none` ([processes.md, As built: local embedding
tools](processes.md#as-built-local-embedding-tools-2026-10-20)). Every run is
granted both: Node through `--allow-fs-read`/`--allow-fs-write`, Python through the
launcher's paths, each as configured and, when the PC owner linked the folder elsewhere,
where the link points (campaign RGC-29). Every run folder also has its own writable `tmp/`,
deleted with it; the Python runtime names it in `TMP`, `TEMP` and `TMPDIR`, since the empty
environment names no temporary folder and libraries need one (RGC-28). Not built yet: a size bound with eviction (W2-2), and a store shared
across PCs (Q-83).

## As built: agents connected from the PC's own page (2026-10-27, F49)

Johannes (F49, F47): one card per provider, as T3 Code shows them, and no console for the
user: an agent is connected on its card, never by editing `connector.toml`.

- **Built-in agents.** Claude Code, Codex and OpenCode are on without any configuration
  (`src/config/agentCatalogue.ts`, the one list of agents DMW knows). Each uses the dedicated
  profile, so no DMW turn runs on the person's own login until they sign the agent in for
  DMW. A table in `connector.toml` changes only the keys it sets; one with its own `adapter`
  or `command` replaces the built-in agent; `enabled = false` turns an agent off, and the
  loader drops it, so nothing else in the connector sees it. This replaces CN-3's "agents are
  what connector.toml lists".
- **The program: bundled or the person's own** (Johannes, 27 Oct: "We should give the option
  for choice"). For Claude Code and Codex, `[agents.<id>] program` is `bundled` or `own`,
  chosen at the connector's setup or on the PC's own page, which shows both side by side when
  the connector finds the person's install; unset runs the bundled one. Bundled is the version
  the carried adapter's lockfile pins. The setup offers it to download with the connector as
  an opt-out (Johannes, 27 Oct): when the tray connects the PC, it asks per agent, Download
  first, from `dmw-connector agents offer`; an agent whose own install is found gets `own`
  without a question; `pair --program` writes the answers once paired. In a terminal,
  `agents setup` asks the same questions, in the same words but naming the PC's page as the
  place to change them later, and writes the answers; without a terminal it writes only those
  that need no question. The Linux and macOS install script runs it after `pair`. A packaged connector
  downloads a chosen bundled program by itself, and one nobody chose on **Download**; it
  checks it against the lockfile's sha512 and keeps it in `agent-programs/`. Own is the
  install on `PATH` or where `env` names it, with its version. Capabilities are discovered at
  run time either way; no version table (plan CI-13, "Agent program choice").
- **OpenCode** runs through its own ACP mode (`opencode acp`), installed by the user.
  Checked on 27 Oct with OpenCode 1.19.4: `initialize`, a session and one turn on its free
  default LLM, without an account. Its dedicated profile points `XDG_DATA_HOME` (login and
  sessions) at DMW's folder and switches off its Claude Code compatibility, external skills,
  project configuration and self-update; without those switches it loaded the person's own
  skills from their home folder. **Open point:** its global configuration
  (`~/.config/opencode`) still loads.
- **One writer** (`src/config/configurationWriter.ts`) changes `connector.toml`: pairing
  adds its own `[[servers]]` (F57: no "add this by hand"), turning an agent on or off sets
  `enabled`, and choosing its program sets `program`. It edits only those lines, keeps the owner's comments and line ends, and writes
  nothing that would not load: it checks that the edited file says what was asked, and leaves
  a table it cannot change safely (a matching line inside a multi-line string, an inline
  table) to the owner.
- **Signing in** (`src/routes/acp/agentSignIn.ts`) uses what the agent announces in
  `initialize` when the connector offers terminal login (ACP `auth.terminal`): the agent's own
  login program (Claude Code's `auth login`, which signs in through the browser) or a login the
  agent runs on `authenticate` (Codex's ChatGPT login). A method that takes a key is never
  chosen (CN-9). A login ends when it is done, after 10 minutes, when the agent is turned
  off or when the connector stops; its processes end with it. **Open (process-tree owner):** a
  login in a terminal (`agents login`) on Linux or macOS stays in the terminal's process group
  so it can read the keyboard, so ending it ends that program only, not helpers it started; the
  page's background login and Windows end the whole tree. Before this, the connector did not offer terminal login, so `agents login`
  found no method for either agent (inherited defect, fixed). The connector still never logs
  in by itself: only the PC owner's click or command starts a login.
- **The PC's own page** (TA-1's page, now "DMW on this PC") lists the agents with their
  status, **Sign in** (in the background, no window; the status is checked again when the
  login ends) and **Turn on** / **Turn off**. Like tool approvals, only the PC owner signed in
  to the page can do this. The one exception is starting a sign-in: the server may ask for
  that when the person asks in the web app (TA-5, F122), and only the person at the PC
  completes it, in the agent's own login; no credential reaches the server. Turning an agent on
  or off writes `connector.toml` and applies at once: the running connector's configuration
  takes the agent as the file now says, and the report follows. A session already open with
  an agent turned off ends with its Thread. `dmw-connector agents list | enable | disable |
  login` do the same in a terminal; a running connector applies those when it starts again.
- **The web app** shows one card per agent and API route across the person's PCs, with its
  best state as a summary. The repair belongs to each PC that needs it (OW-05): the card names
  every online PC where it needs a sign-in, a set-up or a key, also when another PC has it
  ready, and offers **Sign in on ‹PC›** or **Set up on ‹PC›** for each of them. The server
  asks that PC's connector to open its own page there (`page.open`, TA-5), so the browser
  never has to know which PC it runs on; the connector's answer shows on the card, and the
  command is the backup. Agents turned off are not in the capability report, so the web shows
  no card for them; the PC's own page lists them, and turns them on.

## As built: consent to each tool version

Security review H-1 (2026-10-20): a project's curators reviewed a tool, but the person
whose PC runs it never saw it, and a self-reviewed tool could run on another member's PC.
So before a tool **version** runs on a PC for the first time, the PC's owner is asked once
(Q-81 c, per version instead of once at pairing).

- **What the owner sees:** the tool's name and version (`VersionRef`), its author and
  reviewers (display names the server sends as `turn.start` `provenance`: who opened the
  change set that merged the version, and who approved its merged head; "its author only"
  is shown when that is all), the runtime, the Python tool's `requires-python` and pinned
  dependencies (Node tools use built-in modules only), the project and the Thread.
- **Where:** the connector is a command-line program with no window, so the question is
  asked in the terminal, not inside `run`, whose turn cannot wait for a person.
  `run` refuses the turn at once, writes the request to `tool-consent-requests.json` in
  the server's data folder, and prints a line saying which tool waits. The owner then runs
  `dmw-connector tools approve` (or `just connector-approve-tool`), which shows each open
  request and takes `y` (approve), `n` (decline, not asked again) or Enter (later). The
  answer is kept per version in `tool-consent.json`; `tools list` shows requests and
  answers, `tools forget <version>` asks again next time.
- **The turn:** a version with no answer is `turn.rejected`, retriable, with
  `tool_consent_required` ("Approve this tool on the host's PC"), whose detail names the
  command (TR-B1-01, 29 Oct). The server keeps the turn queued, marks it
  `awaiting_approval` and sends it again every few seconds, so the step runs once
  approved; the owner is told once per version. The web app shows the step as waiting
  for approval, not failed. A permission mode that never asks denies instead. A declined version
  is rejected with `item_tools_denied`. Consent is checked last, after the profile, runtime
  and busy checks, so only a turn that could otherwise run asks.
- **Whether it is asked** follows the agent's permission mode (TA-3); the settings
  `[tool_consent] mode` and `trusted_projects` it replaces are gone (28 Oct). An answer
  the owner gave wins at every level.
- **Tools switched off on a PC** (14 Dec). The PC's owner switches a tool off there ahead of
  any Run, on the tool's page ("Runs on your PCs"), and back on there or on the PC's card
  ("Tools switched off on this PC"). Every version of the tool is then refused on that PC
  before anything is sent: the server reads the list it keeps with the PC's other settings and
  fails the turn with `item_tools_denied` (`reason: switched_off_on_pc`), so no connector
  release is needed. It is a preference set once, never a prompt (Johannes, 14 Dec 13:20, verbatim: "So no we do not
  want the extra approve step, i think i said that now so many times that i am sick and tireed
  of having to repeat it over and over we want frictionless working environments, people can
  aleady set usage of their PC and select that they opt in and out of tools under their
  preferences i assume"). The stored list on the PC's record, his answer of 14 Dec 13:35 to the
  orchestrator's question, verbatim: Q "Yes to that field? [the list of tools that person has
  switched off; an existing record without the field reads as nothing switched off, so nothing
  migrates]" A "ok". Default: nothing switched off, and New tool versions Automatic. A
  project's merge rules (accounts.md ST-2) never decide what runs on a PC: that stays the PC
  owner's.

Review on the server and this consent are the boundary; the runtimes' limits are defence
in depth (Honest limits above). Not built: a reviewer signature pinned at pairing, so that
a compromised server cannot claim a review that did not happen (H-1 fix 4).

Since 3 Nov the owner is asked about the tool SDK the server sends with a run, too, once per
SDK version ("As built: the tool-agnostic connector", below).

## Tool approval

Status: built provisionally, awaiting acceptance (2026-10-21). Johannes
([verbatim](../sources/johannes-intent-2026-10-21.md#tool-approval-same-morning-verbatim)):
"Tools built should be approvable easily, maybe even autoapprovable". The terminal question
above stays; this section adds an easier way to give the same answer, and the agent's
permission mode that decides whether it is asked (TA-3).

**The lock stays on the PC.** Only the PC owner approves, and only the PC owner chooses
the permission mode. The connector never takes a mode from the DMW server, the web app or a
web session, and takes an approval from there only as TA-6 bounds it: the owner's own
answer, relayed for the request a turn waits on now, unless the owner turned that off. Every
way below writes the same per-version answer to `tool-consent.json`, with how it was given
(`via`: `terminal`, `page`, `web_app` or `library`).

### TA-1 · A local approval page

- **Where:** `run` serves the page itself on `127.0.0.1`, on a random port
  (`[tool_consent.page] port` fixes one). It is never proxied through the server. `run`
  prints the address at start and writes it, without any secret, to
  `approval-page.json` in the server's data folder.
- **Signing in:** the page needs a session. The connector makes a one-time link
  (`#unlock=<token>`, valid 10 minutes, used once) and prints it, opens it in the default
  browser itself when a tool first waits (`open_browser = "on_request"`, at most every 10
  minutes), and on **Sign in from this PC** on the locked page or `dmw-connector tools
  page` from another terminal. With `open_browser = "never"` no browser opens in any of
  these cases; the link is only printed (2026-10-26). The token is in the fragment, so it reaches neither the
  server's logs nor a `Referer`. The page trades it for a session secret, kept in the
  page's own `localStorage` (its origin includes the port, so no other local site reads
  it) and sent as a bearer header. Sessions end with `run` or after 12 hours.
- **Against other web pages on the PC:** requests must name `Host: 127.0.0.1:<port>` (no
  DNS rebinding), a present `Origin` must be the page's own, and `Sec-Fetch-Site` must be
  `same-origin` or `none`, except for the web app's link (TA-4). There are no cookies, so a foreign page has no ambient credential to abuse
  (the bearer header is the CSRF token), and no CORS headers, so a foreign page cannot
  send that header or read an answer. Writes take JSON only. The page sends a strict
  Content-Security-Policy (no inline script, no framing) and `Referrer-Policy: no-referrer`.
  Asking for a sign-in link needs no session: its only effect is that the connector prints
  the link in its window and, unless `open_browser = "never"`, opens the owner's browser,
  so the asker never sees the token. The answer says which (`browser_opened`), and the
  page, `tools page` and the refusal page word it that way. It is limited to once every 10
  seconds.
- **What it shows:** each waiting tool version with what the terminal shows (tool,
  version, author, reviewers, runtime, dependencies) plus its limits, embedding model use and what
  it reads (its inputs' kinds, workspace files, project sources through the server), and
  **Approve**, **Decline** and **Later** (Later leaves it waiting). It also lists the
  answers given, with **Revoke** for an approval and **Ask again** for a decline.

### TA-2 · A reviewed library version in one go

A tool that comes from a library the project pins arrives with that library version
(`turn.start` `library`: the library's project ID, name and version, and every tool file it
holds with each one's provenance). The connector checks each file against its blob ID and
reads each one's details from the file itself, as for the tool that runs. The page then
offers **Approve all N tool versions of <library> <version>**, listing each with the same
details. One decision records one answer per version (`via: library`), as before. A
version the owner declined stays declined. A later library version is a new decision. A
library whose tool files exceed 512 KiB or 200 files is not offered; its tools are asked
one by one.

### TA-3 · Tool approval follows the Run's permission mode (28 Oct; per Run since 3 Dec)

Status: built provisionally, awaiting acceptance (a default for who may run what). Johannes,
28 Oct ([verbatim](../sources/johannes-intent-2026-10-26.md), "Review of the overnight
decisions", MA-B1): "simply same as the permission levels for claude code and codex and
propagate from these settings to the providers, the simpler the better". This replaces
J-4's "ask only for risky actions" and the opt-in rule of 21 Oct that stood here, which never
applied. Johannes, 2 Dec 17:22
([verbatim](../sources/johannes-intent-2026-10-27-frontend.md), on the consolidation audit's
C-3): "well the DMW controls how much the user can do on the PC that is already a must we
can'T restrictit artificially, run picks that ceiling but auto is standard". So the choice
moved from the PC to the Run; the PC owner's own mode is no longer a second decider.

- **The levels are the agents' own kinds.** Claude Code and Codex offer their permission modes
  as the ACP session config option of category `mode`, and their adapters give each mode a
  kind: `standard`, `plan`, `auto_review` or `full_access`. A Run chooses one of three:
  **Ask first** (`standard`, the mode that asks most: Claude Code Manual, Codex Read-only),
  **Auto** (`auto_review`: Claude Code Auto, Codex Auto review), the default, and **Full
  access** (`full_access`: Claude Code Bypass permissions, Codex Full access). The chosen one
  says in one sentence what it lets the agent do, in DMW's words and the person's language;
  Full access's sentence is its warning. The others say theirs on hover. The agents' own names
  and descriptions stay in the report: they are English only (image check, 14 Dec).
  A choice the agent doesn't offer is withheld: it can't be chosen, and a line says that the
  agent on that PC doesn't offer it and what to do instead (another LLM, or whoever manages the
  PC allows it in the agent's settings). A Run whose saved choice is withheld shows none chosen.
- **One choice per Run.** It is the Run's setting `permission_mode` (module C's start settings,
  `ThreadSettings`), chosen in Run preparation beside the Run's LLM and changed by the host
  under **Runs with**. A hand-off says it, and the new host may change it. Settings stored
  before it read as Auto, and Auto is not written, so they stay as they were. Each turn
  request records the mode it was asked with (`TurnRequestedPayload.permission_mode`) under
  the same rule, so a turn stored before it reads as Auto too. This optional
  field in the stored Run settings is Johannes's store-format word of 14 Dec 13:07, given in
  chat to the orchestrator's recommendation "Say yes to the field. It is optional, so existing
  Runs are untouched and nothing migrates": "Yes! Can we jsut get it all done pls".
- **The ceiling is what DMW already lets the host do on the PC.** No list of DMW's caps it.
  The connector reports, per agent, the kinds its latest session offered
  (`AgentReport.permission_modes`), in the agent's own words. The server refuses a kind the
  report doesn't list (`agent_unavailable`, `permission_mode_unavailable`, naming the offered
  kinds) when the host chooses it, and on each PC the Run newly runs on: an attach, a
  hand-off, a batch. One it can't judge goes to the PC. What the agent offers already follows
  the host's own setup: with `extend` their own settings apply, so a setting that switches
  Bypass off withholds Full access. The connector records a user-profile agent's modes only
  from sessions in that setup, so a DMW-only Run's are unknown and its PC decides. Whatever the agent asks,
  the permission profile answers (CN-8), and below Full access the agent's own sandbox holds.
- **The PC owner's ceiling is the agents' managed policy.** DMW adds no setting of its own
  (orchestrator, 14 Dec, on the 2 Dec word above). Claude Code's managed settings
  (`permissions.disableBypassPermissionsMode`) switch Bypass off, so its sessions offer no Full
  access. Codex's managed requirements (`requirements.toml`: the allowed approval policies,
  approvals reviewers and sandbox modes) withhold every mode they forbid: codex-acp 2.14 leaves
  it out of the session's modes (2.12 offered it and Codex refused the turn). Either way the
  report lacks the kind, so the server refuses it and Run preparation shows it withheld.
- **Passed to the agent.** Every turn carries the Run's choice (`turn.start`
  `permission_mode`, feature `run_permission_modes/1`), and CN-5 step 4 selects the agent's mode
  of that kind. A mode the session doesn't offer, or that the agent doesn't state after
  taking it (Claude Code may fall back from Auto), fails the turn before any prompt (CN-8). An
  agent whose modes DMW can't tell apart (one without a carried adapter) runs Auto in its own
  mode and no other choice, and is reported so. A connector without the feature (0.1.14, 0.1.15) gets no
  `permission_mode` and runs the PC owner's own mode, as before; Run preparation then shows
  the choice greyed, with an update notice. The server is updated before connector 0.1.16 is
  offered (RE-3), so 0.1.16 never meets a server that sends no choice; if it did, it would run
  Auto.
- **DMW's tool runs follow it.** A `run_tool` run (`called_in`) follows the mode its agent
  turn's session is in at that moment, as the agent states it. In the agent's mode that never
  asks (Claude Code `bypassPermissions`, Codex `agent-full-access`), the version runs without
  asking; in any other mode it is asked once per version, as above. A tool step no agent
  called is asked once per version. A declined version stays declined at every level.
- **The one constant.** ACP does not tell DMW which mode has which kind: the adapters report
  the kind to one client only. So `modesByKind` (`routes/acp/permissionModes.ts`) names each
  carried adapter's mode of each kind, from the adapters' own code. It replaced the 28 Oct
  table of never-asking modes, the same accepted exception to discovering provider facts
  (orchestrator, 28 Oct, on Johannes's "Just follow industry leading standards"), until the
  pull requests to `claude-agent-acp` and `codex-acp` land that have each mode report its kind
  to every client; then the connector reads the kind from the session and the table goes.
- **Older files** still load: `[agents.<id>] permission_mode` and its older name
  `restrictive_mode` are dropped, and `[tool_consent] mode`, `trusted_projects` and
  `auto_approve` are dropped.

**Honest limits.** In a mode that never asks, a tool version runs on the server's account of
its review, and a compromised server could name a running agent turn as `called_in`; the
same agent in that mode already acts on whatever the server's prompt says. **Decided**
(orchestrator, 28 Oct, on Johannes's "Just follow industry leading standards"): the person's
explicit choice of such a mode governs, as in Claude Code and Codex themselves, with the
agent's own warning shown beside it; it sets aside the 21 Oct condition "signed reviews
before automatic approval" for those runs. That condition came in with Johannes's "Yes to all
the recommendations / We move forward" of 21 Oct, a yes to that day's recommendations given
to keep a run moving
([verbatim](../sources/johannes-intent-2026-10-21.md#signed-reviews-before-automatic-approval-same-day-verbatim));
his later words ask for the agents' own rules: "why are not tools jsut there, approved by
default" ([26 Oct](../sources/johannes-intent-2026-10-26.md#verbatim)), "basically same ruels
as tfor the claude code approvals"
([26 Oct, D38](../sources/johannes-intent-2026-10-26.md#tool-and-agent-approval-and-viewing-a-tools-code-evening))
and "Can i set tools zo autoapprove for further development please"
([27 Oct](../sources/johannes-intent-2026-10-26.md#tool-auto-approval-for-development-and-the-demo-defects-27-oct-morning)).
What makes it safe is an operating-system sandbox (research task R6,
[sandboxing](../research/tasks/2026-10-21-R6-sandboxing-local-tool-execution.md)); until
then the runtimes' limits above are defence in depth, not a boundary.

### TA-4 · The web app's link

The capability report carries the page's address (`approval_page.url`, a
`http://127.0.0.1:<port>/` address, never a token). Where a step waits with
`tool_consent_required`, the host answers in the Thread (TA-6), and the web app offers
**Open the approvals on ‹PC›** (TA-5) as the second place; the step runs by itself once
approved, so there is no retry (TR-B1-01).

### TA-5 · Opening the page from the web app, through the server (F85, 28 Oct)

Once a PC is paired and online, every "on ‹PC›" action in the web app (**Sign in on ‹PC›**,
**Set up on ‹PC›**, **Open the approvals on ‹PC›**) is a request through the hub to that
named PC, not a `dmw-connector://` link only an installed tray answers. The web app calls
`POST /connectors/{id}/page/open` with a `section` (`agents`, `approvals`); the hub sends
`page.open` to that connector (feature `pages/1`) and waits up to ten seconds for
`page.opened`.

- The connector opens its page in its PC's browser with a fresh one-time sign-in link that
  only it makes, at most every few seconds; the server never sees the link.
- It answers `opened`, `too_soon`, `browser_never` (`open_browser = "never"`), `no_browser`
  (no browser started: no desktop, such as a server or SSH session, or its program is missing)
  or `no_page`. The link is printed in the
  connector's window as well; `too_soon` comes only where a browser was asked a moment ago. The web app shows the answer beside the button, with
  the command where nothing opened; `no_answer` and `update_needed` (a connector without
  `pages/1`) come from the server.
- The browser is the system's default, or the one the `BROWSER` variable names, as Vite and
  xdg-open read it (a `.js` script runs with the connector's Node.js).
- The `agents` section holds each agent's sign-in and, for Claude Code and Codex, the choice
  of the bundled program or the person's own install, with its download (C-3, C-5). So
  **Set up on ‹PC›** and **Sign in on ‹PC›** finish an agent's setup from the web app while
  the PC is online; there is no separate setup section, so the choice keeps one place.
- Opening the page approves nothing; an answer given in the Thread is TA-6's.
- **Sign in on ‹PC›** starts the agent's own login there directly (F122, 29 Oct; built
  provisionally, awaiting acceptance): `POST /connectors/{id}/agents/{agent_id}/sign-in`, and
  the hub sends `agent_sign_in.start` (feature `agent_sign_in/1`), which the connector hands
  to the same sign-in as the page's **Sign in** and `agents login`. It answers `started`,
  `already_open` or `not_available`; for `not_available` and `update_needed` (a connector
  without the feature, such as 0.1.1) the web app opens the `agents` section as before. One
  click instead of two: the page in between is gone.
- **Sign out on ‹PC›** and **Sign in with another account on ‹PC›** (the change of account; #274: it
  says what it does, as no report names the account signed in) sit on a signed-in agent's card
  (IM-CONNECTORS, 30 Nov: "i need to be able to logout of my account and login to another";
  built provisionally, awaiting acceptance): `POST /connectors/{id}/agents/{agent_id}/sign-out`
  with `action` and `own_login`, and the hub sends `agent_sign_out.start` (feature
  `agent_sign_out/1`). The connector starts the agent's adapter in the folder its turns use,
  as for the sign-in, and has the agent sign itself out (ACP `logout`; both carried adapters
  announce it). The agent clears its login wherever its program keeps it, a file or the
  macOS keychain; the connector never reads or removes a credential, and an agent without its
  own sign-out is left as it is. Then it checks the agent again, and the card follows the
  report. **Change account** starts the agent's own login once it signed out; its text says
  to switch the account in that PC's browser first, as the login reuses the browser's session.
  An agent on the person's own login (profile `user`) shares it with everything else on the
  PC: the connector answers `own_login` and changes nothing, the web app says so, and only
  **Sign out anyway** sends `own_login: true`. A connector without the feature (0.1.12 and
  older) answers `update_needed` with no frame sent, and the web app asks to update it; its
  own page has no sign-out either.
- A sign-in or sign-out that fails is never silent (orchestrator, 30 Nov, after Sol round 1
  S3; built provisionally): each agent in the capability report carries
  `account_change_failed`, a cause and never the agent's own text (`sign_out_unsupported`,
  `sign_out_failed`, `sign_in_unsupported`, `sign_in_timed_out`, `sign_in_failed`), while the
  agent's account state is that failed operation (TA-5b). The card says it in its own words.
- Which account an agent is signed in to is shown only on the PC's own page, never sent to the
  server (orchestrator, 30 Nov, provisional; not built yet).
- Before pairing there is no connection to ask through, so **Connect this PC** beside a
  download keeps the `dmw-connector://pair` link. If the page keeps the focus for two
  seconds, it adds "Nothing opened? Install the DMW Connector above, or pair with a code";
  it never claims the app is there.

### TA-5b · Agent account state (30 Nov; per login and with its operations, 2 Dec)

Status: built provisionally, awaiting acceptance. The orchestrator, 30 Nov 16:30, on
Johannes's words (16:26, 16:27): "don'T create a flickenteppich of fixes"; the account state
is no longer guessed from side effects. 2 Dec (orchestrator, M5 of the 30 Nov plan, on
Johannes's 16:52 "make the strucutral changes on the right level"): one state per login, and
the state machine runs the operations too.

One owner holds the account state of each agent login: `AgentAccounts`
(`connector/src/agentAccounts/agentAccounts.ts`). A login is the agent's `own` (the person's
profile folder, a session with setup `extend`) or `dmw` (the connector's folder, `dmw_only`,
agent-profiles.md AP-1); an agent on the person's profile has both, one on DMW's own profile
only `dmw`. Sign-in and sign-out act on the agent's default login, the one its probe uses and
the report shows. The owner runs every sign-in and sign-out (`start`): it holds the running
operation in its state, answers `busy` while one runs, and ends it when the agent is turned
off (`cancel`) or the connector stops (`close`). Checks that ask the agent itself move the
login their session used. The capability report's login (`not_logged_in` or `ready`) and
`account_change_failed` read the default login, and the web app's card shows what the report
says. T3 Code does the same: its providers report `auth.status` from the agent's own answers
(`pingdotgg/t3code` `packages/contracts/src/providerRuntime.ts`, `auth.status`; its server
keeps `authenticated`, `unauthenticated` or `unknown`).

```mermaid
stateDiagram-v2
  state "settled: unknown, signed_in, needs_sign_in, operation_failed" as settled
  [*] --> settled: unknown, or operation_failed kept across a restart
  settled --> settled: a check shows a login (a failure ends only on the login it meant)
  settled --> signing_in: sign-in starts
  settled --> signing_out: sign-out starts
  signing_in --> settled: signed_in, operation_failed with its cause, or unknown when ended on purpose
  signing_out --> settled: needs_sign_in, operation_failed with its cause, or unknown when ended on purpose
  signing_out --> signing_in: change account, once signed out
  settled --> closed: the connector stops
  signing_in --> closed: the connector stops; the operation ends
  signing_out --> closed: the connector stops; the operation ends
```

**Change account** is one operation: its sign-in follows the sign-out in one move once the
agent signed itself out, so nothing else starts between them; after a failed sign-out none
starts. When an operation ends, other than on purpose, the agent is checked again.

The reporter's probe session (CN-4) and the turn route hand over only raw evidence
(`AccountEvidence`): which ACP call, whether it was answered, ended at a Stop, refused with
ACP `auth_required` or failed otherwise, and the agent's own `authStatus` where it announces
one. One rule in `AgentAccounts` decides what that proves (Sol round 6):

| The call and its outcome | Shows |
| --- | --- |
| `initialize`, answered or refused | nothing |
| `session/new` answered, the agent reporting its login | signed in |
| `session/new` answered, the agent reporting `none` | signed out |
| `session/new` answered, the agent reporting nothing | nothing |
| `session/new`, `session/load`, `session/resume` or `session/prompt` refused with `auth_required` | signed out |
| `session/prompt` answered | signed in |
| `session/prompt` ended at a Stop, or failed, whatever its words say (a "401") | nothing |
| ACP `authenticate` finished (the sign-in's own end) | signed in |
| ACP `logout` answered (the sign-out's own end) | signed out |

A reason read from an error's words stays the turn's diagnostic; it is never evidence of
the account. A turn's session opener names the call a login request came from
(`LoginRefusedError`), so a turn whose `initialize` is refused proves nothing either.

- A check begins before its call is made, and per login checks count in the order they
  began: evidence from a check begun before the last one that counted is void, and a sign-in
  or sign-out that begins or ends voids every check begun before it. No check counts while one
  runs. A late answer from before a failure ends nothing.
- `operation_failed` ends only on a check that shows the login the operation meant to reach
  (signed out after a sign-out, signed in after a sign-in), also when the person reached it
  some other way, such as a login in a terminal, or when the next operation starts. A check
  that shows the other login is what the failure already says.
- Only `operation_failed` is kept across restarts, per login, in `account-changes.json`
  (`dmw-account-changes/2`) in the connector's folder for that server; a failure 0.1.14 and
  0.1.15 kept (`/1`, one per agent) is not read, and its login is checked again. Every other
  state starts `unknown` and is observed again. Connectors for two servers on one PC keep their own; each
  checks the agent itself.
- A refusal of a `dmw_only` session moves only the `dmw` login: the card of an agent on the
  person's profile keeps its own login's state, and that turn fails with its own
  `not_logged_in` problem. Signing in DMW's own folder of such an agent is not offered
  (known limit). A check names the setup its session opened with, so a profile changed
  meanwhile does not move the other login; turning the agent off ends its operation on
  either login.
- The report carries the status a turn meets for each setup it may ask for
  (`status_by_setup`, `extend` and `dmw_only`, 3 Dec, connector 0.1.16), and `status` stays
  the default setup's, which the card shows. The connector's admission (`turnAdmission.ts`)
  and the server's route resolution (`route_unavailability`) decide a turn by its own setup,
  so a signed-out own login refuses no DMW-only turn, and the hourly probe checks the default
  login like any probe. A setup reports its login's state only when that login is the
  default one, which checks and sign-ins act on. The other login, DMW's own of an agent on the
  person's profile, is neither probed nor signed in here, and `agents login --dmw-only` runs in
  another process. So a setup that uses it reports the program's status, and its turns meet a
  refusal themselves, as before; a refusal no check could clear never blocks them. The keys are setups, not logins: which login a setup uses stays the
  connector's `effectiveAgentSetup` (AP-1), never a copy on the server. A report from 0.1.15
  or older has no `status_by_setup`, and its `status` decides every setup, as before. The
  server that reads it runs before 0.1.16 is offered (connector-release.md RE-3).
- The report says `not_logged_in` for `needs_sign_in`, `signing_in` and a failed sign-in, and
  `ready` for the rest once `initialize` succeeded. The protocol has no "unknown", so an agent
  no check has asked yet reports `ready`, as before: until a check says more, `ready` says only
  that `initialize` succeeded (known limit).
- Not modelled yet: a reached usage limit (`limit_reached_until`); the web app shows it from
  the turn's problem today (follow-up).

### TA-6 · Answering in the Thread, relayed by the server (29 Oct)

Status: built provisionally, awaiting acceptance (a default for who may approve what runs on
a PC). Johannes, 29 Oct, during the live demo (orchestrator's brief; not yet in `sources/`):
"the tool approval didn't work for me because it opened at home on khaleesi while i am at
kraris gptler :/ … then still fix the underlying problem". A Thread's tool step ran on his
connector at home; **Open the approvals on ‹PC›** opened that PC's page on that desktop, and
in the demo room he could not answer.

Established practice brings an agent's permission prompt to the client the person is using
(Claude Code's remote and IDE permission relays, Copilot's in-chat confirmations). D38 asked
for approval inside the Thread, "like in t3 code", and chose (a), the click going "from the
browser straight to the connector on this PC, never through the server". (a) cannot reach a
PC the browser is not on, so this relay sets aside that part of D38 for answers given away
from the PC; it is the question for Johannes below.

- **Where it shows.** A tool turn's `turn.rejected` with `tool_consent_required` carries the
  request it waits on (`pending_approval`, feature `tool_approvals/1`): the request ID, the
  turn's input digest, when it expires, and the tool's details as the page shows them. The server keeps the newest copy on the turn while it
  waits and lists every waiting turn of the Thread with it (`awaiting_approvals`): the open
  turn, and a tool run its agent asked for (`run_tool`) beside its agent's turn. It holds no
  answer of its own. The host's current step, or the tool run's block, shows "‹tool› wants
  to run on ‹PC›", who wrote and reviewed it, **Approve** and **Decline**, the details on
  demand, and "Runs on ‹PC›, not on this PC" when this browser is known to be elsewhere. Leaving it unanswered is the page's **Later**. A library version's
  **Approve all** stays on the page: it grants more than the request at hand.
- **The answer.** `POST /threads/{id}/turns/{turn_id}/tool-approval` (`request_id`,
  `answer`); only the Thread's host who hosted the turn may answer, and only while the turn
  waits on that request. The hub sends `tool_approval.answer` to the turn's connector and
  waits up to ten seconds for `tool_approval.answered`, whose outcome the step shows:
  `recorded`, `not_pending`, `expired` or `not_owner`; `no_answer` and
  `update_needed` come from the server. Once recorded, the turn is sent again at once.
- **What the connector takes** (`src/tools/consent/webAppAnswers.ts`). It records the answer
  as the owner's (`via: web_app`) only when all of these hold: the answer comes from the account
  the server said the connector is paired with (`connection.welcome` `user_id`); it names an
  open request by its ID, its tool version, and a turn that waits on it with that turn's
  input digest, which covers the tool's code and this run's inputs; and that turn asked
  within the last two minutes, so a turn that stopped waiting takes no answer. A recorded
  answer closes the request, so the same answer again finds nothing; forgetting an answer
  drops its request too, so the next one gets a new ID.
- **The first answer wins.** The PC's page and the terminal still answer. The page's
  waiting card, `tools approve` and a relayed answer record only while the version still
  waits ("answered meanwhile" otherwise), checked and written in one step: every answer is
  read and written under a lock in the server's data folder (`tool-consent-lock.sqlite`),
  shared by `run` and the `tools` command: the operating system's file lock, through
  SQLite's exclusive transaction (`storage/exclusiveLock.ts`), which only its holder
  releases, or the system when the holder ends. A paused holder keeps it, so no age or
  process ID is guessed (C3-11). When the lock stays taken for two seconds, the relayed answer gets no
  reply, so the step says the PC did not answer and the person tries again. The
  page reads its view every few seconds, so its card closes; the Thread's prompt closes
  when the turn runs or fails. Changing a given answer stays possible from the page's list.
- **The PC's setting** (Johannes, 3 Nov 18:47: "i would like that to just be an in app
  setting like with all the things in t3 code or providers where you just autoapprove or have
  approval at least be in app i can't have that always pop upnon some remote PC where i am
  not at when i am using the app"; built provisionally, awaiting acceptance). Each PC's
  **Tool approval** sits in its Details on the Connectors page: **Automatic** (the default,
  also for a PC paired before the setting) or **Ask in the app**. The server keeps it on the
  PC's record (`tool_approval`, set through `PATCH /connectors/{id}`, its owner only) and
  sends it with every run (`ToolRunStart.approval`, outside `run` and its digest). Automatic
  runs a new tool and SDK version as the agent's mode that never asks does (TA-3); Ask in the
  app waits as above, in the Run. Either way the PC prompts nothing: no browser opens, the
  terminal prints no link, and the tray shows no waiting approvals. A version its owner
  declined stays declined under Automatic. Retired with it: `[tool_consent] web_app_answers`
  (an older file still loads; the key is ignored) and the `off` outcome.

**Security reasoning.** Without the relay, approving needs the owner's hands on the PC: a
compromised server or a stolen web login can ask, never approve. With it, the answer passes
the server, so it is exactly as trustworthy as the server and the owner's web session. What
bounds that: an answer applies only to a version a turn on that PC is waiting for right now
(no blanket grant, no library, no change of the permission mode); only from the account the
PC is paired with; once. What it does not bound: a compromised DMW server can send a tool
turn and then answer it, so in every permission mode it gets what TA-3's "Honest limits"
already grant it in the mode that never asks: a reviewed tool version runs within the
runtimes' limits, which are defence in depth, not a sandbox. A stolen web session can approve
a version a turn waits for while it waits.

With the setting in the app (3 Nov), the server's word decides. Under Automatic, the default,
a compromised server runs the code it sends on every PC so set; under Ask in the app it can
forge the answer or change the setting itself. The PC-side guard of design T-1 (a), the
owner's answer on the PC, is gone in both. A release signature checked through `SdkTrust`
(T-1 (b)) brings it back for the SDK; tool code would need its own signature (reviewers'
signatures), which is not built, nor is an answer signed in the browser with a key the PC
linked once (D38 (a)'s "linked with a code shown in the connector's window").

### As built: who may open the page (2026-10-26, app audit)

The audit found that **Approve on this PC** never worked in a real browser. The page took
only `Sec-Fetch-Site: same-origin` or `none`, but a link from the web app at
`127.0.0.1:5173` is `same-site` (ports do not count), and from a deployed server it is
`cross-site`. The browser showed the raw JSON refusal.

**The rule.** A request whose `Sec-Fetch-Site` is `same-site` or `cross-site` reaches the
page only if it is the paired web app's link: a `GET /` with `Sec-Fetch-Mode: navigate`
and `Sec-Fetch-Dest: document`, whose `Referer` has the origin the connector is paired
with. The web app's link sends `referrerpolicy="origin"` and `rel="noopener"` (no
`noreferrer`). Everything else stays as TA-1 says: `same-origin` or `none`, the `Host` and
`Origin` checks, JSON writes and a session from a one-time link for every answer.

**Why this is safe.** The browser sets `Referer` and the `Sec-Fetch-*` headers; a page
cannot set them for its own requests. So another site, including another server on
`127.0.0.1`, can neither open the page nor load its files or call its API, and a frame is
still refused. The paired web app can only open the page; signing in still needs
the one-time link that the connector prints and opens itself, so the link adds no way to
act. Why not the alternatives: accepting `same-site` or `cross-site` as such would let any
page open the approval page and prompt the owner to sign in; a key in the reported address
would put a secret on the server, which TA-4 rules out.

**Limits.** A browser set to send no `Referer` sees the refusal page; so does a web app
opened under another host name than the one the connector paired with (`localhost`
against `127.0.0.1`). The refusal page names both ways that work: the button in DMW at
the paired address, and `dmw-connector tools page` on the PC. Any refused navigation
(403, 404, 500) now gets that readable page. The page's script still gets JSON. Tool
consent's design may change with decision D7; this fixes the link as built.

## As built: the tool-agnostic connector (`tool_runs/2`, 3 Nov 2026)

Johannes, 3 Nov 09:02: "The connector needs to be agnostic for any tooling while mainly
providing the llm support, the sandbox and so on should just work as if the model are running
tools on your computer in the sandbox area" ([source](../sources/johannes-intent-2026-11-03-connector.md)).
Shape A ("files in, files out") and T-1 (a) accepted by Johannes, 3 Nov 12:14.

**Owners.** The connector provides the LLM and agent routes, pairing and a generic sandbox. The
server owns the tool SDK, versioned with the server (`server/src/dmw/threads/tool_runs/sdk/`,
pinned by `tool-sdk.lock.toml`; `just check-tool-sdk` fails when an SDK file changes without a
new version), the request format the SDK reads, and the inputs, sent as files. A new tool, SDK
helper or content kind needs no connector release. The launchers stay the connector's
(`connector/tool-launchers/`): they are the sandbox.

**The run folder** is the same for every runtime: the launcher, the SDK files, the tool file,
the server's `request.json` (`dmw-tool-request/2`), the connector's `run.json` (`dmw-run/1`:
this PC's folders and what it staged), `inputs/<input>/` (file sets and workspace copies),
`listings/<input>.jsonl` (one checked entry per staged file), `out/` and `tmp/`. A tool reads
them only through the SDK.

**What the connector checks before anything runs:**

1. `input_digest` over `run`.
2. The tool file against its Git blob ID, which its reference (`<item>@<blob ID>`) must end in,
   and the PC owner's answer for that tool version: an answer is kept by reference, so it covers
   only those bytes.
3. The SDK: its file names (`dmw_…` or `dmw-…`, never a name the run folder uses), its identity
   (`sdk_digest`, the SHA-256 of `{file name: "sha256:<bytes>"}`, computed here), and the PC
   owner's answer for that digest.
4. The staging budget against the declared totals of every file set; then each listing page
   against the set's digest, each file against its entry's digest, and the bytes against the
   budget as they arrive.

**Staging budget** (built provisionally, awaiting measurement on RG): `[limits]
maximum_staged_input_megabytes` (default 4096) and `maximum_staged_input_files` (default
200000), for all inputs of one run together. Each file is charged its listing line, one 4 KiB
allocation unit for itself and one for each new folder, and its size, so a million empty files
or deep folders are refused before content is read. Files are cached on the PC by digest and
a file the run needs twice is fetched once.

**Consent to the SDK (T-1 (a)).** The owner approves each SDK version once, as a tool version.
A request asks about a fixed target, the keys unanswered when it was made (tool version, SDK
digest or both); every answer names its request and sets only that target's unanswered keys,
under the store's lock, so the first answer to a key wins. A declined key closes every request
that holds it. `tools forget <sha256-jcs:…>` forgets an SDK answer. Who stands behind an SDK is
one check (`SdkTrust`, `tools/consent/toolConsent.ts`), which a release signature replaces once
DMW's release key exists (T-1 (b); Johannes, 3 Nov 12:43, RE-1). Stored on the PC:
`tool-consent.json` gains `sdk_answers`, each request gains `target`; files written before read
as before, a stored request asking about its tool version.

**Compatibility** (decisions O-1 and O-2): this connector lists only `tool_runs/2`. A server of
this release sends tool turns only to such a connector; to an older one it sends the existing
"update the connector" refusal, and agent turns keep working. So after this release's deploy, a
PC still on 0.1.6 gets no tool turns until it installs 0.1.7.

Removed: the source input stager (`tools/sourceInputs/`), the connector's copy of both SDKs,
the per-kind input formats, and the features `source_inputs/1`, `source_versions/1`,
`statement_units/1` and `record_units/1`.
