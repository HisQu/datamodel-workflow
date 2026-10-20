# ADR-0015: Item tools run on the host's connector in a restricted process; only reviewed versions run

- Status: accepted 2026-10-20 by Johannes ([verbatim](../sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim))
- Date: 2026-10-20
- Deciders: Johannes (delegated the call to the design: "a strategical decision you can make
  better")
- Requirements: C-1, C-2, C-3, FR-CONN-3, FR-CONN-5, FR-WF-6, NFR-4, NFR-6, NFR-10.
  Detail: [processes.md P-4 to P-6](../components/processes.md#p-4--where-tools-run).

## Context

Processes now contain tool steps: versioned scripts that run without an agent, such as
abbreviation expansion, guideline rendering and vector search. Some call an embedding
model. Tools may be written by an LLM in a tool-building step. Model calls must leave from
users' PCs (C-3); the server has no GPU and little memory (C-1, C-2); untrusted code must
never run unreviewed; runs must be reproducible. Johannes: "anything we can do local is
better to do local to have less server in the loop." Once projects hold tools, where they
run is hard to change.

## Options

1. **The host's connector, in a restricted subprocess,** like an agent turn.
2. **A bounded worker process on the server** for tools that call no model.
3. **A WASM sandbox** (WASI, Pyodide or QuickJS), on the PC or the server.
4. **The agent's own shell,** running skill scripts natively.
5. **The server process itself.**

## Decision

Option 1 for item tools; vetted built-in tools (the checks) run on the server.

- A tool run is a turn: same state machine, journal, at-most-once rule and records as agent
  turns. Its route is a tool runtime.
- The MVP runtime is Node with its permission model (run folder only, no child processes),
  a heap limit, a timeout that kills the process tree, an output cap and an empty
  environment. Keys never enter the tool process: model calls go through a loopback
  endpoint of the connector.
- A tool version runs only if it is reachable from the project content's `main`. The PC
  owner decides whether reviewed tools run at all (`item_tools` in the permission profile).
- Later path: a WASM runtime kind with the same header, which allows trial runs of
  unreviewed tools and, on top of it, option 2 for host-less batch work.

## Consequences

- No user code runs on the server; no server memory goes to tools; embeddings use the
  PC's keys and caches.
- Tool steps need the host online, like agent steps.
- A subprocess is not an OS sandbox; Node's permission model does not govern sockets.
  Review by curators is the real boundary, as stated in the design.
- A tool-building Thread cannot test its tool before a curator merges it, until the WASM
  runtime exists (Q-82).
