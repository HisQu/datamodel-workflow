# DMW connector

A small command-line program on the user's PC. It runs the DMW turns the server hands it,
through the agents the user is logged into (Claude Code, Codex, over the Agent Client
Protocol) or with the user's own API keys, and reports exactly what happened. All model
traffic leaves from this PC. Spec: [connector.md](../docs/components/connector.md),
contract: [connector-protocol.md](../docs/components/connector-protocol.md), ADR-0005,
ADR-0009, ADR-0011.

## Commands

```text
dmw-connector pair <server-url> [--label <name>]   pair this PC (device approval in the browser; prints the code and the key fingerprint)
dmw-connector run [--server <url>]                  serve turns until Ctrl+C
dmw-connector status                                pairings, agents, routes, journal
dmw-connector keys set <name> | list | remove <name>
dmw-connector agents login <agent>                  the agent's own login, with the dedicated profile
dmw-connector forget [--server <url>]               delete this PC's key for a server
```

`--config <file>` reads another `connector.toml`. `DMW_CONNECTOR_DATA_DIRECTORY` moves the
data folder (journal, logs, dedicated agent profiles), for example to try things out.

## Configuration

`connector.toml` in `%APPDATA%\DMW\connector\`, `~/Library/Application Support/DMW/connector/`
or `$XDG_CONFIG_HOME/dmw/connector/`, checked against
[schema/connector-config.schema.json](schema/connector-config.schema.json), which also holds
every default. Nothing in it is secret: keys are named, never written. Without a file, the
connector runs with defaults and the built-in profile `dmw_tools_only` (DMW's tools only, an
empty folder per session, every local permission denied).

An agent's `command` (an adapter you installed, instead of a pinned `adapter`) starts in an
empty working folder: a new folder per session, or a probe folder when the connector checks
the agent. Relative paths in it do not resolve against where you ran the connector, so name
programs and scripts by absolute path, for example
`command = ["node", "C:/tools/my-adapter/index.mjs"]`. A program on `PATH`, such as `node`,
is found as usual.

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
| `routes/api/` | OpenAI-compatible client and tool loop |
| `mcp/` | MCP client for the API-key route; the stdio bridge for agents |
| `secrets/`, `identity/`, `pairing/` | OS keychain, device key and challenge signing, device authorization |
| `capabilities/` | agent probes (`initialize` only) and the capability report |
| `workspaces/`, `process/`, `logging/`, `storage/`, `stateMachine/`, `validation/`, `runtime/` | supporting concerns |

Every external library sits behind one file in its folder (NFR-12).

## Dependencies

| Package | Why |
|---|---|
| `@agentclientprotocol/sdk` (Apache-2.0) | the ACP reference SDK, protocol v1 |
| `@agentclientprotocol/claude-agent-acp`, `@agentclientprotocol/codex-acp` (Apache-2.0) | pinned adapters, run with the connector's own Node. They bring the agents' own binaries (several hundred MB on disk); memory use is per running session only |
| `@modelcontextprotocol/sdk` (MIT) | MCP client for DMW's tools on the API-key route |
| `openai` (Apache-2.0) | OpenAI-compatible chat completions with a base URL per provider |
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
(`test/fakes/fakeAcpAgent.mjs`), a fake OpenAI-compatible server and a fake hub.

## Honest limits

Permission answers and an empty folder narrow what an agent does; they are not an
operating-system sandbox (CN-8, Q-46). The connector keeps keys only in the OS keychain
and stops without one (Q-48).
