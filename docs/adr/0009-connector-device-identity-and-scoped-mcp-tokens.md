# ADR-0009: Connector identity by device authorization and a device key; Thread-scoped MCP tokens

- Status: accepted
- Date: 2026-10-19
- Deciders: Johannes
- Requirements: FR-CONN-1, FR-CONN-4, FR-THREAD-9, NFR-6, NFR-14. Detail:
  [connector-protocol.md](../components/connector-protocol.md#pairing-http),
  [mcp-endpoint.md](../components/mcp-endpoint.md#tokens).

## Context

A connector on a user's PC acts for that user for months. An agent on that PC calls DMW's
tools for one Thread. Both credentials can leak from a PC, and the server must not hold
anything that works if its database leaks (NFR-6). Installed connectors keep whatever
scheme they were paired with, so the scheme is hard to change.

## Options

For connectors:

1. **A pairing code typed into the connector, then a long-lived bearer token** (v1
   Connect). Simple; the server stores a digest; the token can be replayed if stolen from
   the PC.
2. **The OAuth device authorization grant (RFC 8628) with an Ed25519 key pair made on the
   PC.** The user approves the device in the browser where they are logged in; afterwards
   the connector signs a fresh server challenge on every connection. The server stores
   only the public key.
3. **Full OAuth with refresh tokens,** also for the MCP endpoint. Standard, but it needs an
   authorization server DMW does not have yet (FR-ACCESS-2 comes after the MVP).

For the MCP endpoint: (a) reuse the connector's credential; (b) tokens scoped to one agent
session of one Thread, issued per session, expiring, and revoked on every change of host or
state.

## Decision

Option 2 for connectors and (b) for the MCP endpoint. Module A issues and verifies both, so
token handling stays in one place (NFR-14); module C defines the scope, which A stores
without interpreting it.

## Consequences

- A database leak exposes no usable connector credential. A stolen MCP token reaches one
  Thread's tools while a turn runs, until it expires.
- Pairing is one approval in the browser; the page shows the device's details against
  remote phishing (RFC 8628 §5.4).
- A later OIDC provider (FR-ACCESS-2) can add OAuth to the MCP endpoint without changing
  connectors.
- Module A gains two record kinds and three token operations.
