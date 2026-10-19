# ADR-0005: Connector in TypeScript, driving agents through the Agent Client Protocol

- Status: accepted
- Date: 2026-10-19
- Deciders: Johannes
- Requirements: FR-CONN-1 to FR-CONN-7, C-3.
  Source: [answer to Q-6](../sources/johannes-intent-2026-10-19.md#answer-to-q-6-what-the-connector-runs-same-day-verbatim),
  [approval](../sources/johannes-intent-2026-10-19.md#approval-of-the-architecture-decisions-and-quality-bar-same-day-verbatim).

## Context

All model calls run on users' PCs, through the agents they are logged into (Claude
Code, Codex and others) or with their own API keys. Johannes wants this to work like a
barebones T3 Code.

## Options

1. **TypeScript / Node.** The Agent Client Protocol's reference SDK is TypeScript; the
   Claude and Codex ACP adapters are Node or native packages that Node starts; T3 Code
   (MIT) shows the pattern.
2. **Python, with the ACP Python SDK.** One language with the server, but the adapters
   still need Node on the PC.

## Decision

Option 1. The connector is a small TypeScript program with strict typing. It connects
outward to the server over WebSocket, runs each step through ACP or an
OpenAI-compatible client for the API-key route, keeps keys in the operating system's
keychain, and applies the user's own limits on what agents may do. Its message types
are generated from the same schema as the server's, so the two cannot drift apart.

## Consequences

- Two languages in the product (Python server, TypeScript connector and frontend),
  joined by one schema.
- Node is needed on users' PCs, which agent CLIs such as Claude Code already require.
- The connector can borrow designs from T3 Code where licensing allows (MIT).
