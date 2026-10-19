# Architecture decision records

Decisions that are expensive to reverse, in [MADR](https://adr.github.io/madr/) format.
Copy [0000-template.md](0000-template.md), take the next number, open as `proposed`.
Only Johannes sets `accepted`. A superseded ADR stays, with a link to its successor.

| ADR | Title | Status | Date |
|---|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | accepted | 2026-10-12 |
| [0002](0002-v2-clean-room-on-orphan-branch.md) | v2 as a clean-room redesign on an orphan branch | accepted | 2026-10-12 |
| [0003](0003-built-in-versioning-and-collaboration.md) | Built-in Git-based versioning with DMW's own reviews, issues and comments | accepted | 2026-10-19 |
| [0004](0004-backend-stack-and-runner.md) | Typed Python backend with FastAPI, MongoDB and a log-based Thread runner | accepted | 2026-10-19 |
| [0005](0005-connector-in-typescript-with-acp.md) | Connector in TypeScript, driving agents through the Agent Client Protocol | accepted | 2026-10-19 |
| [0006](0006-repository-layout.md) | One v2 repository with server, connector and frontend | accepted | 2026-10-19 |
| [0007](0007-thread-log-and-agent-sessions.md) | Gap-free Thread logs, forks by reference, frozen turn input, agent sessions as caches | proposed | 2026-10-19 |
| [0008](0008-steps-and-workflows-as-pinned-definitions.md) | Steps and Workflows pin their definitions and bind data through typed selectors | proposed | 2026-10-19 |
| [0009](0009-connector-device-identity-and-scoped-mcp-tokens.md) | Connector identity by device authorization and a device key; Thread-scoped MCP tokens | proposed | 2026-10-19 |
| [0010](0010-account-keychain-in-age-format.md) | The optional account keychain is end-to-end encrypted in the age format and opened only in the connector | accepted | 2026-10-19 |
| [0011](0011-connector-protocol-over-one-websocket.md) | One outward WebSocket with acknowledged, idempotent messages, typed from the server's models | accepted | 2026-10-19 |
| [0012](0012-iris-under-one-configured-base.md) | Every identifier is an IRI under one configured base, resolved by the server | proposed | 2026-10-19 |
| [0013](0013-provenance-graphs-from-recorded-facts.md) | Each extraction result is an assertion graph and a provenance graph, built deterministically from recorded facts | proposed | 2026-10-19 |
| [0014](0014-exchange-through-graph-store-and-files.md) | Exchange with QLever and NRESE through one exporter port, by named graphs, with a staged backward direction | proposed | 2026-10-19 |
