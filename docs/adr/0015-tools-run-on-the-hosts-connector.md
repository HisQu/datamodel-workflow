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

## Amendment 1 (2026-10-25): the server may run reviewed source converters

- Status: accepted 2026-10-25 by Johannes, guards included ([verbatim](../sources/johannes-intent-2026-10-25.md)): "sure we
  can also run reviewed ones, that is the whole point of the tool stuff. And for the server we only allow people we
  trust to actually build the account there and have tooling there, so make sure security is still guarded." Then,
  on the six guards below: "Ok yses approved". Guard 2 as amended below: accepted by Johannes, 28 Oct (night).
- Context: "Update the source" converts a hosted source with a reviewed converter (Q-124). On a host's connector it
  waits while that person is offline. The server is "one more host" with the connector protocol in-process (D-1 as
  revised), so it can run the same tool turn.

The server's in-process host may run an item tool only when every guard holds:

1. **Deterministic converters only.** The tool declares no model calls and no network; a tool with a model route never
   runs on the server (C-3 stands).
2. **Reviewed.** The exact version is reachable from project content's `main` with its recorded reviews: the check
   every tool run already passes (P-5, `tool_not_reviewed`, in `server/src/dmw/threads/preparation/tool_turns.py`).
   Signed reviews (H-1 fix 4) are later hardening; guards 3 and 4 are the trust boundary.
   Accepted by Johannes, 28 Oct (night): "5. yes ofc accept"
   ([his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
   `:1309`).
   *Context (28 Oct, rule-context audit R1).* The guard first read "reviewed and signed … the
   same bar as auto-approval", the connector's 21 Oct condition "signed reviews before
   automatic approval", given when he said "Yes to all the recommendations / We move forward"
   to unblock a run ([verbatim](../sources/johannes-intent-2026-10-21.md)). On the owner's own
   PC that condition is replaced: approval follows the agent's permission mode, as in Claude
   Code and Codex (D38, 26 Oct; MA-B1 and "Just follow industry leading standards", 28 Oct;
   [verbatim](../sources/johannes-intent-2026-10-26.md); connector.md TA-3). His words of 25 Oct
   for the server stand: "make sure security is still guarded".
   *As built (28 Oct).* No code checks signatures: the connector's always-false
   `reviewEvidenceIsVerifiable` went with the auto-approval rule (`44ee84fe4`, D38). Server-run
   converters are not built yet: the server host offers no tool runtime
   (`server/src/dmw/threads/server_keys/server_host.py`), so item tools, converters included,
   run on a PC's connector. When the server host gains one, guard 2 is the existing check above,
   not a second one.
3. **Opt-in per project, off by default.** A server administrator enables server-run converters per project and per
   tool; the grant names the tool and is recorded with who granted it.
4. **Trusted accounts only.** Only accounts an administrator approved for tooling may set up a source connection that
   uses a server-run converter.
5. **The same restricted runtime as on a connector:** run folder only, input given as a folder the server's Git host
   prepares, no child processes, no sockets beyond the loopback the runtime offers, empty environment, no keys, heap
   and time limits, an output cap. Limits fit the server's memory budget (C-2); a run that exceeds them fails and is
   recorded.
6. **The same records:** a tool run is a turn with journal, at-most-once rule and provenance, so a server run is as
   reviewable as a connector run.

Everything else in this ADR stands: model-calling tools and agent turns run on users' PCs.
