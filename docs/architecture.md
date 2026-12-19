# DMW v2 architecture

**Status:** approved by Johannes on 2026-10-19 (ADR-0004 to ADR-0006). Built from the agreed
[requirements](requirements.md) and the [overview](overview.md). Technology choices
marked **proposed** become ADRs only when Johannes accepts them (§3). Structure follows
[the outline](outlines/architecture.md), condensed. The target is the MVP
([requirements §11](requirements.md#11-mvp-target)).

## 1. Architecture drivers

| Driver | From | Consequence |
|---|---|---|
| Easy to use, no corset | NFR-1, NFR-7, FR-WF-4 | Workflows guide but never lock; free chat is always possible in a Thread. |
| FAIR, provenance, fixed versions, linkage | NFR-2 to 4, NFR-16 | Every item has a stable ID and immutable versions; every link names a version. |
| Collaboration with review | FR-VERSION-3 to 5, FR-THREAD-3 to 7 | One versioning and review mechanism; one ordered log per Thread. |
| Model calls only from users' PCs | C-3, FR-CONN-1 to 4 | The server never holds usable keys or calls providers; connectors do the work. |
| Low memory, no Java, local or server | C-1, C-2, NFR-10 | Few processes, native libraries, no JVM, bounded work. |
| Few components, swappable dependencies, central concerns | NFR-11 to 15 | One backend with four modules; every external library behind a port. |

> **Proposed amendment (provisional, awaiting Johannes's acceptance), driver "Model calls only
> from users' PCs"** (28 Oct, spec consistency SC-08; with FR-CONN-3 and C-3). The row keeps its
> text until he accepts. New row: "Model calls from users' PCs; server API keys only for approved
> users | C-3, FR-CONN-1 to 4 | Connectors do the work with users' subscriptions and keys. The
> server holds no user's key. It calls providers only with administrator-held API keys, for users
> an administrator approved, within budgets (ADR-0023)."

## 2. System context

```mermaid
flowchart LR
  U[Team members in the browser] --> DMW[DMW server]
  CON[Connector on each user's PC] <-->|WebSocket: steps out, results back| DMW
  CON --> AG[Agent CLIs: Claude Code, Codex, ...]
  AG --> PR[Model providers]
  CON -->|API-key route| PR
  AG -->|MCP tool calls| DMW
  DMW -->|export| TG[QLever / NRESE, later ResearchSpace]
  DMW -.->|backup push; two-way mirror after MVP| GH[GitHub or other Git host]
  DMW -.->|OIDC, after MVP| IDP[Shared login provider]
```

## 3. Solution strategy

| # | Decision | Status | Why |
|---|---|---|---|
| 1 | One backend process with four modules; a connector per user; the existing web app. | proposed | Fewest moving parts (NFR-15). |
| 2 | Versioned content lives in Git repositories driven by **pygit2** (libgit2, native). | accepted in principle ([ADR-0003](adr/0003-built-in-versioning-and-collaboration.md)); library proposed | Lazy storage and content hashes for free; readable by any Git tool. |
| 3 | App records in **MongoDB**: users, projects, Threads, reviews, comments, usage. | proposed (Q-3) | Named by Johannes; v1 experience; good for logs and documents. |
| 4 | Backend in **Python 3.13 with FastAPI**; Rust through PyO3 only where measured hot. | proposed (Q-1) | Team skills, v1 reuse; compiled code where it pays (NFR-11). |
| 5 | RDF work: **rdflib** for parsing, **Oxigraph** (pyoxigraph) for SPARQL, **pySHACL** for shapes (its SPARQL on Oxigraph since 2026-10-21; rudof optional per shape), **reasonable** for OWL 2 RL, behind one check contract; NRESE later. | decided for now (Q-4) | Native, low memory, no Java. |
| 6 | **Connector in TypeScript**, driving agents through the Agent Client Protocol (ACP), with an OpenAI-compatible client for the API-key route. | proposed (new ADR) | The ACP reference SDK and the Claude and Codex adapters are TypeScript or Node; T3 Code (MIT) shows the pattern. Python is the alternative, using the ACP Python SDK. |
| 7 | Live updates over **WebSocket**; everything else over HTTP with an OpenAPI contract. | proposed | Shared Threads need push; a generated client keeps the frontend in step. |
| 8 | Server-side runner is a small state machine over the Thread log, not a job engine. | proposed (Q-7) | The heavy work runs on connectors; the server only advances steps, waits for humans and records. |
| 9 | Processes as data: agent, human and **tool** steps; tools, skills and artifacts are reviewed items; item tools run on the host's connector; derived data stays on the PC; model capabilities are discovered facts. | proposed ([ADR-0008](adr/0008-steps-and-workflows-as-pinned-definitions.md), [ADR-0015](adr/0015-tools-run-on-the-hosts-connector.md) to [ADR-0018](adr/0018-curated-artifacts-and-local-derived-data.md)) | The MVP acceptance criterion (Johannes, 2026-10-20); local-first; C-1 to C-3; no hardcoded provider facts. Detail: [processes.md](components/processes.md). |

> **Proposed amendment (provisional, awaiting Johannes's acceptance), rows 3, 4, 6, 8 and 9**
> (28 Oct, spec consistency SC-25; the [ADR index](adr/README.md) lists these ADRs as accepted).
> The rows keep their text until he accepts.
> - Rows 3, 4 and 8, status: "accepted (ADR-0004)".
> - Row 6, status: "accepted (ADR-0005; API-key calls through GTA under ADR-0020)"; "with an
>   OpenAI-compatible client for the API-key route" becomes "with the GTA API-key route"; the
>   sentence "Python is the alternative, using the ACP Python SDK." goes.
> - Row 9, status: "accepted (ADR-0008, ADR-0015 to ADR-0018; later amendments apply)".

## 4. Building blocks

### 4.1 Containers

| Container | Runs where | Responsibility | Technology |
|---|---|---|---|
| **DMW server** | Server or local PC | The four modules, HTTP API, WebSocket hub, MCP endpoint | Python, FastAPI |
| **MongoDB** | Next to the server | App records | MongoDB |
| **Git repositories** | Server disk | One content repository per project, one corpus repository per corpus | Git (pygit2) |
| **Data store** | Server disk | Extracted RDF and check graphs | Oxigraph (embedded, on disk) |
| **Web app** | Browser | The existing frontend plus Thread and Workflow views | React (existing app) |
| **Connector** | Each user's PC | Runs steps through the user's agents or API keys; runs reviewed tool steps in a restricted process; delivers skills; keeps keys, content-addressed caches and derived data (indexes); discovers model capabilities | TypeScript / Node |

### 4.2 Server modules

```mermaid
flowchart TB
  subgraph Server[DMW server]
    API[HTTP API · WebSocket hub · MCP endpoint]
    A[A Accounts and projects]
    B[B Project content]
    C[C Threads]
    D[D Knowledge data]
    K[Shared kernel: config, errors, IDs and refs, events, ports]
  end
  API --> A & B & C & D
  C --> B
  C --> D
  D --> B
  A & B & C & D --> K
```

| Module | Owns | Main operations |
|---|---|---|
| **A Accounts and projects** | Users, sessions, projects, members, roles, curator assignments | Sign up by invitation, log in, check permission (`can(user, action, item)`). OIDC added after the MVP behind the same interface. |
| **B Project content** | Everything versioned: corpus, ontology modules, shapes, competency questions, Workflow and step definitions, prompts, label lists, examples, tools, skills, artifacts, capability overrides. Reviews, issues, comments. | Read an item at a version; propose a change set (a branch); triple-level diff; run checks; run the conflict check; merge, send back, scrap. |
| **C Threads** | Threads, the ordered entry log, runs, hosts, forks, usage, search index | Start a Thread from a Workflow version; append a message; hand a step to the host's connector; record a result; fork; hand off; search. |
| **D Knowledge data** | Extracted graphs with provenance, check reports, exports | Store a step's extracted data; run SHACL and competency-question checks; export a dataset. |
| **Composition** | No data | Wires the modules, adapts each module's ports to the others, and holds the use cases that span modules. Doors (HTTP, MCP, WebSocket) call it; it uses no web framework. (Accepted 29 Oct, [his words](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1424`.) |
| **Shared kernel** | No data | Configuration, the error model, IDs and version refs, the internal event bus, the ports for external libraries, and the one owner of a child process the server keeps alive (`kernel/child_processes.py`: start, handshake, restart with back-off, idle stop, stop; the check worker today, GTA's and NRESE's children later). |

**MCP endpoint.** A second door into the same module functions, scoped to one Thread
and one user's rights. Tools: read a document or segment, search the corpus, read an
ontology slice, term cards and term usage, search Threads, list and read skills, read
process items, validate a definition, propose a change, run a check. No logic of its own.
Built-in tool steps (the checks) run in the module that owns the data; item tools never
run on the server ([processes.md P-3, P-4](components/processes.md#p-3--built-in-tools-and-item-tools)).

> **Proposed amendment (provisional, awaiting Johannes's acceptance), module C and the MCP
> endpoint** (28 Oct, spec consistency SC-26). The text above stays until he accepts.
> - Module C, *Owns*, adds: "memories (memory records and their Workflow coordination, ADR-0031
>   D5, [memory.md](components/memory.md))".
> - The paragraph's last sentence becomes: "Built-in steps execute in the module that owns their
>   effect, including checks, merge, release and export (ADR-0026). Item tools normally execute on
>   the host's connector. Reviewed deterministic source converters may use the server host only
>   under ADR-0015 Amendment 1's guards."

### 4.3 Dependency rules

- Modules call each other only through their public functions. No module reads
  another's collections or repositories.
- C may call B and D; D may call B; B and A call nobody but the kernel. No cycles.
- Every external library (pygit2, pyoxigraph, pySHACL, reasonable, MongoDB driver)
  sits behind a port in the kernel or its module, so it can be swapped (NFR-12).
- Enforced in CI with import-linter contracts, as in v1.

## 5. Runtime views

### 5.1 A step in a shared Thread

```mermaid
sequenceDiagram
  actor U as Team member
  participant C as Threads (server)
  participant B as Project content
  participant H as Host's connector
  participant AG as Host's agent
  participant M as MCP endpoint
  U->>C: message "@agent annotate this document"
  C->>C: append entry #41 to the Thread log
  C->>B: resolve step: Workflow version, prompt, selectors, versions used
  C->>H: step #42 (prompt, allowed tools, model, Thread-scoped MCP token)
  H->>AG: run via ACP (or API-key route)
  AG->>M: tool calls (read document, read ontology slice)
  AG-->>H: answer, usage
  H-->>C: result for step #42
  C->>C: append entry #43, with versions and usage
  C-->>U: live update over WebSocket
```

Entries get their number from the server only, so all participants see one order
(FR-THREAD-5). If the host is offline, the Thread is saved; it continues after an accepted
hand-off, or as a fork ([FR-THREAD-4 and 6](requirements.md#65-threads-thread)).

### 5.2 A change set through review

1. A step or a person proposes changes: B creates a branch with the changed items.
2. B diffs the branch against its base by triples, runs SHACL, competency-question and
   consistency checks through D's check contract, and runs the conflict check on
   connected items (requirements §6.10).
3. Curators of the touched items see diff, check results and conflicts, and discuss.
4. Merge creates new fixed versions of all items in the change set together, or none.
   Send back keeps the branch open with feedback. Scrap closes it with a reason.

### 5.2a A tool step

The runner prepares a tool step like an agent step, but the frozen input is references
and small values, and the route is a tool runtime. The host's connector checks that the
PC owner allows reviewed tools, fetches only blobs it lacks, runs the tool in an empty
folder with limits, answers its embedding calls through a loopback endpoint with the PC's
key, and returns outputs or derived-data manifests. A tool version runs only if it is
merged. Detail: [processes.md P-6](components/processes.md#p-6--the-tool-run).

### 5.3 Fork

A fork is a new Thread with `parent = (thread, entry)`. Its log starts empty and refers
to the parent's entries up to the fork point. Continuing starts a fresh agent session
with that history as context. Nothing reruns by itself.

## 6. Deployment view

- **Server or local:** one `docker compose` with the DMW server, MongoDB and the web app
  (static files served by the server or a small web server). Git repositories and the
  Oxigraph store are volumes. No GPU, no JVM.
- **Without Docker:** the server runs from Python with a local MongoDB, for developers.
- **Connector:** a small installable program per user (Windows, macOS, Linux). It
  connects outward to the server's WebSocket, so the server needs no access to PCs.

## 7. Cross-cutting concepts

| Concept | Decision |
|---|---|
| **Identity and versions** | Every item has a stable ID; every version is a Git commit and blob. A reference is `item ID @ version`. Each version gets a resolvable IRI for FAIR access. |
| **Provenance** | Built only from recorded facts (Thread entries, versions used, model and route, reviewer decisions), as PROV-O with the core ontology. Never generated by a model. |
| **Error model** | One error type with a stable code, message, details and cause. HTTP returns it as RFC 9457 problem details; WebSocket and MCP use the same shape. Nothing is swallowed; unknown states stay unknown. |
| **Configuration** | One configuration module, one section per module, loaded from files and environment. No defaults hidden in code paths. |
| **Security** | Passwords hashed with Argon2. Keys the server holds follow [NFR-6](requirements.md#7-quality-requirements): the one vault seals them with a key-encryption key kept outside the database ([ADR-0023](adr/0023-server-side-api-key-routes.md), C3; for GitHub connections [ADR-0035](adr/0035-external-connections-and-a-github-app.md), D7, whose App key and secret are files named in the configuration); who may use server keys is ADR-0023's. Users' own keys stay on their PCs; the optional account keychain is after the MVP (§9). MCP tokens are scoped to one Thread and expire. (Accepted 29 Oct, [his words](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1424`.) |
| **Memory bounds** | Checks and exports run with explicit size and time limits and stream large data. A bounded scheduler for heavy checks is designed in as a port and filled after the MVP (NFR-10). |
| **Observability** | Structured logs with Thread, step and request IDs; no prompt bodies or secrets in logs. |
| **Search** | MongoDB text index over Thread entries and item metadata for the MVP; behind a port so a better engine can follow. |

> **Proposed amendment (provisional, awaiting Johannes's acceptance), Search** (28 Oct, spec
> consistency SC-26). The row keeps its text until he accepts. New text: "Corpus search uses
> `CorpusSearch`: MongoDB Search by default, SQLite FTS5 in light mode (ADR-0034). Thread and
> metadata search keep their separately documented indexes."

## 8. Quality scenarios

| NFR | Mechanism |
|---|---|
| NFR-2, 4, 16 FAIR, fixed versions, linkage | Git versions, `ID @ version` references, resolvable IRIs, export packages with metadata. |
| NFR-3 Provenance | PROV-O from the Thread log and review records. |
| NFR-5 Error model | One error type, enforced by tests on every API surface. |
| NFR-6 Security | The vault and the secret files of §7; scoped MCP tokens (accepted 29 Oct, [his words](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1424`). |
| NFR-8 Cost | Capability filtering, usage per step, condensing skills; the orchestrator after the MVP. |
| NFR-10 Memory | No JVM, embedded native stores, limits on checks and exports. |
| NFR-11 to 15 Maintainability | Four modules, ports for libraries, import contracts in CI, one place per concern. |

## 9. MVP build order

Each milestone ends with something Johannes can try in the browser.

| # | Milestone | Done when |
|---|---|---|
| M0 | UX review of the existing frontend (FR-UI-5) and a working skeleton: server, MongoDB, web app wired to it, CI. | The review is written; the app starts and logs in. |
| M1 | Accounts and projects; corpus import with user-defined segmenting into a corpus repository. | A fictional corpus imports and its documents open by `ID @ version`. |
| M2 | Ontology, shapes and competency questions in the content repository; checks through the check contract. | A change is proposed, diffed by triples and checked with SHACL, SPARQL and OWL 2 RL. |
| M3 | Connector (ACP and API-key routes) and Threads: one user, one Workflow, the generic step, MCP tools. | An annotation step runs on a document through Claude Code or an API key. |
| M4 | Shared Threads with host, ordering, hand-off and forks; search. | Two users work in one live Thread; a fork continues with another ontology version. |
| M5 | Review with conflict check and per-process curators; "save as Workflow". | A model change flags a dependent example; a curator merges the change set. |
| M6 | Provenance and forward export to QLever and NRESE. | An extracted dataset loads in QLever with provenance. |
| M7 | Processes as data: tool steps, tools, skills, artifacts, the Workflow view, and the v1 development workflow as seed data ([build plan](components/processes-build-plan.md)). | The acceptance script runs: the v1 workflow runs end to end with SHACL and consistency checks, and the agent changes the process as data. |

The split stands. The optional end-to-end encrypted account keychain (FR-CONN-4) is after
the MVP: Johannes postponed it (28 Oct, night; this text accepted 29 Oct,
[his words](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
`:1424`). M3 needs only keys on the PC. The order inside M3 is in
[threads.md](components/threads.md#implementation-plan-for-m3).

## 10. Risks

| Risk | Mitigation |
|---|---|
| ACP adapters or agent CLIs change behaviour. | Keep the connector's agent layer thin and tested against recorded sessions; the API-key route always works. |
| Triple-level diff and conflict rules are harder than expected. | Start with added/removed triples and used-term lookup; refine rules with use (requirements §6.10). |
| Large corpora strain Git. | Separate corpus repositories; measure early with RG; Git LFS or packed formats if needed. |
| The existing frontend resists new views. | UX review first (M0); wire new views as separate routes. |
| Scope creep, as in v1. | Build only the MVP rows of requirements §11; everything else goes to open questions. |

## 11. Decisions taken

All three were approved on 2026-10-19 as ADR-0004, ADR-0005 and ADR-0006.

### Previously open

1. **Q-1/Q-3/Q-7:** Python + FastAPI backend, MongoDB, and the small server-side runner
   (§3 rows 3, 4, 8).
2. **New:** connector in TypeScript (ACP reference SDK, T3 Code pattern) or in Python.
3. **Q-11:** one repository `v2` with `server/`, `connector/`, `frontend/` and later
   `crates/` for Rust. The existing frontend is copied in from v1's `dev` branch through a
   carry-over row.

> **Proposed amendment (provisional, awaiting Johannes's acceptance), item 2** (28 Oct, spec
> consistency SC-25). The item keeps its text until he accepts. New text: "Connector in
> TypeScript through ACP: accepted in ADR-0005; the tray and installer use Rust/Tauri under
> ADR-0036."

## Change log

| Date | Change | By |
|---|---|---|
| 2026-10-19 | First draft for the MVP | Claude |
| 2026-10-19 | §9: account keychain placed in M4, pointer to the M3 plan (component specs for M3) | Claude |
| 2026-10-20 | §3 row 9, §4.1 connector, §4.2 module B and MCP endpoint, §5.2a tool step, §9 M7: processes as data (proposed, ADR-0015 to ADR-0018) | Claude |
| 2026-10-29 | §4.2 Composition row; §7 Security and §8 NFR-6 follow NFR-6 and ADR-0023 as accepted; §9 keychain after the MVP (AM-4 to AM-7, [his words](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1424`) | Johannes |
