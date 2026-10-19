# DMW connector

A small command-line program on the user's PC. It runs the DMW turns the server hands it,
through the agents the user is logged into (Claude Code, Codex, Gemini CLI, over the Agent
Client Protocol) or with the user's own API keys (OpenAI, Anthropic, Gemini, KISSKI and any
OpenAI-compatible provider) through GTA, HisQu's provider layer, which it runs as a pinned
sidecar (ADR-0020), and reports exactly what happened. All model traffic leaves from this
PC. Spec: [connector.md](../docs/components/connector.md),
contract: [connector-protocol.md](../docs/components/connector-protocol.md), ADR-0005,
ADR-0009, ADR-0011.

## Commands

```text
dmw-connector pair <server-url> [--label <name>]   pair this PC (device approval in the browser; prints the code and the key fingerprint)
dmw-connector run [--server <url>]                  serve turns until Ctrl+C
dmw-connector status                                pairings; each agent and route: ready, not installed, not logged in, missing key
dmw-connector keys set <name> | list | remove <name>  set: checked with the provider first (free), stored only if accepted
dmw-connector agents login <agent>                  the agent's own login, with the dedicated profile
dmw-connector capabilities [list]                   every capability fact the connector would report, with its source
dmw-connector capabilities probe <agent>            one session without a prompt: the agent's models and options
dmw-connector capabilities probe <route> [model]    an API route's listing again, or one model's tool-use probe (may be billed)
dmw-connector forget [--server <url>]               delete this PC's key for a server
```

`<server-url>` is the origin the web app shows in its pairing command, the one origin of
app and API (Q-35): `http://127.0.0.1:5173` in development, `http://127.0.0.1:8080` with
Docker, the `https` host on a server. The connector adds the API's fixed path itself
(`/api/connectors/device-authorizations`, `/api/connectors/live`); it signs the origin only.

`--config <file>` reads another `connector.toml`. `DMW_CONNECTOR_DATA_DIRECTORY` moves the
data folder (journal, logs, dedicated agent profiles), for example to try things out.

## Configuration

`connector.toml` in `%APPDATA%\DMW\connector\`, `~/Library/Application Support/DMW/connector/`
or `$XDG_CONFIG_HOME/dmw/connector/`, checked against
[schema/connector-config.schema.json](schema/connector-config.schema.json), which also holds
every default. Nothing in it is secret: keys are named, never written. Without a file, the
connector runs with defaults and the built-in profile `dmw_tools_only` (DMW's tools only, an
empty folder per session, every local permission denied; reviewed item tools run, each in
its own empty run folder).

`just configure-local` writes every provider in scope from
[scripts/templates/connector.local.toml](../scripts/templates/connector.local.toml). An API
route names its provider as `api`: `openai`, `anthropic`, `gemini` or `openai_compatible`
(KISSKI and other OpenAI-compatible servers, which also need `base_url`), and its `key`.
GTA calls the provider's newest native API. `models` narrows what is offered;
`max_output_tokens` caps every request. The PC owner can assert facts about their models
without code:

```toml
[[api_routes.kisski.capability_overrides]]
model = "fictional-open-*"   # glob; "*" speaks for the whole route
key = "tools"                 # a key of the server's capability vocabulary
value = true
note = "Checked by hand."
```

They are reported with the source `override_host`; a project's reviewed overrides come before
them on the server ([capabilities.md](../docs/components/capabilities.md)).

`[gta]` pins GTA: `requirement` names its Git commit and extras, `exclude_newer` the time
its dependencies are resolved at. The connector installs it with the Python tool runtime's
uv settings into a locked environment under the data folder's `gta-environments/`, starts
`gta serve --stdio` on the first use of an API route, keeps its capability cache in
`gta-cache/`, restarts it with a back-off after a crash and stops it with the connector.
Installing needs SSH access to the private `HisQu/GTA`. After changing the pin, run
`npm run gta:generate`: it exports GTA's contract into `schema/gta/` and generates
`src/gta/generated/`; a test fails while they differ from the pinned GTA's export.

An agent's `command` (an adapter you installed, instead of a pinned `adapter`) starts in an
empty working folder: a new folder per session, or a probe folder when the connector checks
the agent. Relative paths in it do not resolve against where you ran the connector, so name
programs and scripts by absolute path, for example
`command = ["node", "C:/tools/my-adapter/index.mjs"]`. A program on `PATH`, such as `node`,
is found as usual; on Windows an npm-installed `.cmd` program such as `gemini` is started
through `cmd.exe`. `install_hint` and `login_hint` are what `status` says as the next step.

## Layout

| Folder (`src/`) | Concern |
|---|---|
| `cli/` | commands; the only place that writes to the terminal |
| `config/` | `connector.toml`, paths, server origins; generated configuration types |
| `protocol/` | generated message types and schemas, validation, envelopes, problems, input digest |
| `hub/` | the WebSocket to the server: authentication, hello, heartbeat, reconnect |
| `turns/` | admission, the turn runner, result building, progress coalescing |
| `journal/` | durable turn states and undelivered results |
| `routes/acp/` | adapter processes, ACP sessions, permission answers, update mapping |
| `routes/api/` | the API-key route: session history, DMW's tools over MCP, the tool loop; GTA calls the provider |
| `gta/` | the GTA sidecar: installation, `gta serve --stdio` lifecycle, JSON-RPC, routes and keys; generated contract types |
| `mcp/` | MCP client for the API-key route; the stdio bridge for agents |
| `secrets/`, `identity/`, `pairing/` | OS keychain, device key and challenge signing, device authorization |
| `tools/` | tool runs: the runtime-independent runner (run folder, `dmw-tool-io/1`, empty environment, limits, process-tree kill) and one folder per runtime (`node/`) |
| `capabilities/` | agent probes (`initialize` only), GTA's API facts and route status, facts and their store (`facts/`), the capability report |
| `workspaces/`, `process/`, `logging/`, `storage/`, `stateMachine/`, `validation/`, `runtime/` | supporting concerns |

`npm run check` also runs `scripts/check-provider-boundary.mjs` (lists in `scripts/provider-boundary.mjs`): it fails on a provider SDK among the direct dependencies, or a provider host or wire-format field in `src/` outside `src/gta/` and generated types, so only GTA calls provider APIs (ADR-0020).

Every external library sits behind one file in its folder (NFR-12). `tool-sdk/<runtime>/` holds
each runtime's SDK; it is not compiled, the connector copies it into each run folder as it is.

## Tool runs

A tool turn (feature `tool_runs/1`, [processes.md P-5, P-6](../docs/components/processes.md#p-6--the-tool-run))
runs one reviewed tool version on the inputs the server froze. The connector checks the
turn's digest, the tool file's Git blob ID and every input's digest, then the profile's
`item_tools`. It journals the turn like an agent turn (accepted at most once; `running`
before the process starts; `turn_interrupted` after a restart, never run again) and runs the
tool in a new folder under the data folder's `tool-runs/`: `request.json`, the tool file
and the runtime's SDK, with an empty `out/`. The tool writes `out/result.json`; the folder
is deleted afterwards.

| Limit | From | Failure |
|---|---|---|
| wall time | the tool's `timeout_seconds` | process tree killed, `tool_timed_out` |
| memory | `memory_megabytes` (`--max-old-space-size` for Node) | `tool_failed`, reason `memory_exhausted` |
| `out/` size | `output_megabytes`, measured while it runs | process killed, `tool_output_too_large` |
| `result.json` size | one frame (`limits.maximum_frame_bytes`), since outputs travel inline | `tool_output_too_large` |
| files | read: the run folder; write: `out/` | `tool_failed`, reason `access_denied` |

The environment is empty except `DMW_RUN_FOLDER` (on Windows also `SYSTEMROOT`, which Node
needs to start; the other variables libuv would copy are set blank). No key or token reaches
a tool. Tools that call a model are refused until the loopback endpoint exists (W2-1).

Permission profile settings (Q-81):

```toml
[permission_profiles.notes-tools]
workspace = "rg-notes"
item_tools = "allow"                 # default: reviewed tools run, each in its own run folder
item_tools_workspace = "read"        # opt-in, default "none"; or "read_write"
```

With `item_tools_workspace` the tool may also read (or write) the profile's workspace, and
`request.json` names it as `workspace: {path, access}`. Without it `workspace` is `null` and
a tool works from its inputs alone: that is the fallback every tool must support.

A new runtime (Python next) implements `ToolRuntime` in `src/tools/<runtime>/`: how its
process starts and is confined, its SDK, its identity and how it reports running out of
memory or a denied file. The run folder, the request and result files, the limits, the
kill, the journal and the turn messages stay as they are.

## Dependencies

| Package | Why |
|---|---|
| `@agentclientprotocol/sdk` (Apache-2.0) | the ACP reference SDK, protocol v1 |
| `@agentclientprotocol/claude-agent-acp`, `@agentclientprotocol/codex-acp` (Apache-2.0) | pinned adapters, run with the connector's own Node. They bring the agents' own binaries (several hundred MB on disk); memory use is per running session only |
| `@modelcontextprotocol/sdk` (MIT) | MCP client for DMW's tools on the API-key route |
| GTA (`HisQu/GTA`, MIT, Python; pinned commit, installed with uv) | every LLM provider API call: translation, prompt caching, streaming, retries, usage, capability discovery and route status (ADR-0020) |
| `@napi-rs/keyring` (MIT) | OS keychain (Windows Credential Manager, macOS Keychain, Secret Service). Maintained, prebuilt N-API binaries, no build toolchain on the user's PC; `keytar` is archived |
| `ajv`, `ajv-formats` (MIT) | JSON Schema 2020-12 validation of configuration and every protocol message |
| `smol-toml` (BSD-3-Clause) | TOML parsing, no dependencies |
| `uuid` (MIT) | UUIDv7 message IDs (Node has v4 only) |

WebSocket, Ed25519, hashing and argument parsing come from Node 24 itself. `ws` is a test
dependency only (the fake server). The account keychain (`age-encryption`, M4) has a seam
in `secrets/apiKeyResolver.ts`.

## Development

```text
npm run check              typecheck, lint, tests, file sizes, build
npm run protocol:generate  export the schema from the server, regenerate src/protocol/generated
npm run protocol:types     regenerate from schema/connector-protocol only
npm run config:types       regenerate src/config/generated from the configuration schema
```

Tests never contact a provider and use fictional values only: a scripted ACP agent
(`test/fakes/fakeAcpAgent.mjs`), a scripted tool (`test/fakes/fakeTool.mjs`), a fake
OpenAI-compatible server, a fake provider serving the documented OpenAI, Anthropic,
Gemini and KISSKI listing and streaming shapes (`test/fakes/providerListings.ts`), and a
fake hub.

## Honest limits

Permission answers and an empty folder narrow what an agent does; they are not an
operating-system sandbox (CN-8, Q-46). The connector keeps keys only in the OS keychain
and stops without one (Q-48).

A tool process is not an operating-system sandbox either (ADR-0015). Node's permission model
confines files, child processes and workers, but not sockets; curator review is that
boundary. On Windows a tool process dies with the connector (libuv puts children in a job
object); elsewhere the SDK ends the tool when the connector's end of its stdin closes, which
a tool busy in a tight loop does not notice until it yields.
