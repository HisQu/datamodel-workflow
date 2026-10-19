# ADR-0011: One outward WebSocket with acknowledged, idempotent messages, typed from the server's models

- Status: proposed
- Date: 2026-10-19
- Deciders: Johannes
- Requirements: FR-CONN-1 to 3, FR-WF-6, FR-THREAD-5, NFR-5. Builds on
  [ADR-0005](0005-connector-in-typescript-with-acp.md) (types generated from one schema).
  Detail: [connector-protocol.md](../components/connector-protocol.md).

## Context

Connectors are installed on users' PCs and updated at the users' pace, so the server must
speak to older connectors, and the protocol's shape is hard to change. Turns can cost
money, so a lost or repeated message must never repeat a paid call (FR-WF-6). Two
implementers build the two ends in parallel.

## Options

1. **HTTP long-polling** by the connector. Works through any proxy; more latency and
   requests, and streaming progress is awkward.
2. **One WebSocket with JSON envelopes,** acknowledgements for the messages that matter,
   idempotent handling by natural keys (the turn ID), lossy progress, and state rebuilt
   from a hello after every reconnect.
3. **gRPC streams.** Typed and efficient, but it adds HTTP/2 and code generation in both
   languages, and proxies on institutional networks often break it.

## Decision

Option 2: `wss://…/connectors/live`, subprotocol `dmw-connector.v1`, an integer major
version, only optional fields added within a version, and new message types only behind
announced features. The server's Pydantic models are the source of truth; JSON Schema is
exported to `schema/connector-protocol/`; the connector generates its types and validates
at runtime against the same schema; CI fails when either is out of date.

## Consequences

- At-least-once delivery with idempotent handling gives each turn exactly one effect.
- There is no transport-level session resumption: a reconnect authenticates again and
  reconciles from the hello, which keeps both ends simple.
- Old connectors keep working across additive server changes; a breaking change needs a
  new major version, served alongside the old one for a while.
- The example messages in `schema/connector-protocol/examples/` are the shared contract
  tests.
