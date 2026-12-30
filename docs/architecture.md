# DMW v2 architecture

**What this is.** The skeleton of DMW as built at origin/v2 `7d260639b` (18 Dec 2026): the
containers, the modules and what each owns, the rules of dependence and where they are checked,
and the one owner of each concern. Read it, then the generated
[code map](code-map.md), before you build anything. "Target" marks a change the clean-up plan of
19 Dec makes; everything else is checked against the code. The design Johannes approved on
19 Oct 2026 (ADR-0004 to ADR-0006) is unchanged; its full text, with the MVP build order, is in
[archive/architecture-2026-10-29.md](archive/architecture-2026-10-29.md).

**Before you build** (Johannes, 19 Dec: "Single sources of truth, every issue is elevated and
fixed on the correct abstraction level"):

1. Find the concern in [Who owns what](code-map.md#who-owns-what). Build at its owner.
2. Never extend a place marked *to merge*; fold it into the owner. A *gap* has no owner yet:
   raise it before you build one.
3. A new top-level folder, route group, stored collection or settings section needs its row in
   `scripts/owner_map.toml`; `just check-code-map` fails until it has one (§8).

## 1. Drivers

| Driver | From | Consequence |
|---|---|---|
| Easy to use, no corset | NFR-1, NFR-7, FR-WF-4 | Workflows guide but never lock; free chat is always possible in a Thread. |
| FAIR, provenance, fixed versions | NFR-2 to 4, NFR-16 | Every item has a stable ID and immutable versions; every link names a version. |
| Collaboration with review | FR-VERSION-3 to 5, FR-THREAD-3 to 7 | One versioning and review mechanism; one ordered log per Thread. |
| LLM calls from users' PCs | C-3, FR-CONN-1 to 4, ADR-0023 | Connectors call providers with users' subscriptions and keys; the server only with administrator-held keys, for the people a project names. |
| Low memory, no Java | C-1, C-2, NFR-10 | Few processes, native libraries, no JVM. |
| Few components, central concerns | NFR-11 to 15 | One backend with four modules and a kernel; every external library behind a port. |
| DMW, not its projects | Johannes, 7 Nov | DMW holds structure and mechanisms; a project's content and words live in the project. |

## 2. System context

```mermaid
flowchart LR
  U[People in the browser] --> WEB[Web app]
  WEB -->|HTTP, WebSocket| DMW[DMW server]
  CON[Connector on each PC] <-->|WebSocket dmw-connector/1| DMW
  CON --> AG[Agent CLIs over ACP]
  CON --> GTA[GTA sidecar: API-key routes]
  AG -->|MCP tool calls| DMW
  DMW -->|server keys, ADR-0023| PR[LLM providers]
  AG --> PR
  GTA --> PR
  DMW -->|export, publish| TG[QLever, ResearchSpace]
  DMW <-->|Git host, mirrors| GH[Git hosts]
  CA[Companion apps] -->|OIDC sign-in, captures| DMW
```

## 3. Solution strategy

| Decision | Status |
|---|---|
| One Python 3.13 FastAPI backend with four modules and a kernel; MongoDB for app records; a small runner over the Thread log | accepted, [ADR-0004](adr/0004-backend-stack-and-runner.md) |
| Versioned content in Git through pygit2; DMW is its own Git host | accepted, [ADR-0003](adr/0003-built-in-versioning-and-collaboration.md), [ADR-0022](adr/0022-hosted-workspaces-and-a-source-control-port.md) |
| Connector in TypeScript over ACP; API-key calls through GTA; tray and installer in Rust/Tauri | accepted, [ADR-0005](adr/0005-connector-in-typescript-with-acp.md), [ADR-0020](adr/0020-llm-api-access-through-gta.md), [ADR-0036](adr/0036-connector-tray-and-installer-in-rust-with-tauri.md) |
| Processes as data: Workflows, steps, tools, skills and artifacts are reviewed items; item tools run on the PC | accepted, [ADR-0008](adr/0008-steps-and-workflows-as-pinned-definitions.md), ADR-0015 to ADR-0018, [ADR-0032](adr/0032-typed-inputs-and-outputs.md) |
| Work happens in Threads; every data-model change is a process step | accepted, [ADR-0031](adr/0031-work-happens-in-threads.md), [ADR-0026](adr/0026-reviews-and-server-actions-as-process-steps.md); D6 partly built (§5.2, P3) |
| The DMW library is part of DMW and every project pins it; the process data model is its own project | accepted, [ADR-0037](adr/0037-the-dmw-library-is-part-of-dmw.md), [ADR-0029](adr/0029-the-process-data-model-is-its-own-project.md) |
| One corpus search: MongoDB Search, SQLite FTS5 in light mode | accepted, [ADR-0034](adr/0034-one-search-mongodb-search-by-default.md) |
| RDF on native libraries: pyoxigraph, pySHACL, reasonable | built ([checks.md](components/checks.md)); target: NRESE (its own package and ADR) |

The [ADR index](adr/README.md) holds every decision and its status.

## 4. Building blocks

### 4.1 Containers

| Container | Runs where | Owns |
|---|---|---|
| **DMW server** | Server or local PC | The modules, the HTTP API, the WebSocket hubs, the MCP endpoint, the Git host. `server/src/dmw`. |
| **MongoDB** | Beside the server | App records, one collection prefix per module (§4.2). MongoDB Search (`mongot`) for corpus search. |
| **Git repositories** | Server disk | One content repository per project, one corpus repository per corpus, hosted sources. |
| **Knowledge store** | Server disk | Extraction results' named graphs (pyoxigraph on disk). |
| **Web app** | Browser | Every screen. `frontend/src`, served as static files (`frontend/nginx.conf`). |
| **Connector** | Each person's PC | LLM turns through agents or GTA, reviewed tool runs in a sandbox, keys, caches, derived data. `connector/src`, tray in `connector/packaging/tray`. |

### 4.2 Server modules

```mermaid
flowchart TB
  EP[entry_point] --> API[api: composition root, HTTP, MCP]
  API --> A & B & C & D
  C[C Threads] --> B[B Project content]
  C --> D[D Knowledge data]
  D --> B
  A[A Accounts and projects] --> K[Shared kernel]
  B --> K
  C --> K
  D --> K
  SE[seeding] -->|HTTP only| API
```

| Module | Owns | Stores, settings, routes |
|---|---|---|
| **A Accounts and projects** | People, sessions, projects, groups and permissions, project and installation settings, person preferences, connector pairing, external connections, mail. | `accounts_*`; `[accounts]`; routes `accounts`, `connectors` |
| **B Project content** | Everything versioned: corpora, ontology modules, shapes, questions, process definitions, tools, skills, artifacts. Change sets, review, conflicts, discussions, the Git host, corpus search. | `content_*`; `[content]`; routes `content`, `git`, `process_authoring` |
| **C Threads** | Threads and Runs, the ordered entry log, the runner and turns, built-in tools, the connector hub, live updates, batches, memories, server keys, Run removal. | `threads_*`; `[threads]`; routes `threads`, `server_keys` |
| **D Knowledge data** | Extraction results and their curation, the check engine, datasets, exports, ResearchSpace publishing, reading rounds, companion captures. | `data_*`; `[data]`; routes `data`, `companion_apps` |
| **Shared kernel** | Configuration, the error model and codes, IDs and version references, the state machine, the persistence port, the secret vault, outward HTTP, JSON forms, and the one owner of a child process the server keeps alive (`kernel/child_processes.py`: start, handshake, restart with back-off, idle stop, stop). No data. | `[server]`, `[mongo]`, `[logging]`, `[vault]` |
| **Composition** (`api/`) | No data. Builds each module, fills its ports with the others (`api/*_ports.py`), holds the HTTP routes and the MCP endpoint, runs start-up work. | route `server_build` |
| **Seeding** | Loads a seed into a project as an ordinary HTTP client; installs the DMW library at start through the composition root. | — |
| **Usage counts** | Read-only counters for reporting; a composition root of its own. | — |

Each module states its parts in its packages' docstrings; the [code map](code-map.md) lists them.
Its public surface is the package itself (A, D) or one module per area under `public/` (B, and C
for batches; C's flat facade is target SRD-10).

### 4.3 Dependency rules

- C may import B and D; D may import B; A and B import only the kernel; the kernel imports no
  module; no module imports `api` (the entry point and the usage counts, the two composition
  roots outside it, do); seeding imports only B and the kernel, and only the entry point
  imports it, to hand the DMW library to the application; nothing imports the usage counts.
- Other code imports a module only through its public surface, never its internals.
- Inside C, sub-packages and services are layered; inside `api`, route packages are independent.
- Every external library sits behind a port in its module: MongoDB, pygit2, pyoxigraph, the check
  libraries, argon2, cryptography, OAuth, SQLite, re2, FastAPI.

All of these are import-linter contracts in `server/pyproject.toml`, listed with their ids in the
code map ([What may depend on what](code-map.md#what-may-depend-on-what)); `just check` enforces
them. A rule with no contract is the one above it: modules never read another's collections or
repositories.

### 4.4 Web app

The server decides; the web app words and shows. Layers, highest first: `app/` (composition
root) → `features/`, `projects/`, `shell/` → `api/`, `errors/`, `i18n/`, `session/`, `shared/`,
`theme/`, `ui/`, `vendor/` and the rest. Code outside `features/X/` imports only its `index.ts`.
Both rules are ESLint checks over `frontend/layers.json`, with baselines. Wire types are generated
from `schema/openapi.json` into `api/generated/`. `vendor/` holds code another repository owns,
pinned by tree ID. Design: the UI standard and the catalogue of shared parts in
[frontend/docs/ui-primitives.md](../frontend/docs/ui-primitives.md); tokens in `theme/`; parts in
`ui/`, their jobs in `frontend/shared-components.json`. Texts: `i18n/`, English and German.
Where the web app decides a rule again today, the owner map marks it *to merge* (WEB-1, WEB-3,
WEB-5, WEB-6).
Module B names the viewer an item version's page shows it in (`item_viewers.py`, #287). Which
view shows an artifact's content or a result is still decided outside it (the schema table behind
`editorOf`; `aboxViewProfile`'s fallback and `bound_view` in the api layer) (ARCH-2).

### 4.5 Connector

One executable per PC. Layers, highest first: `cli/` → `runtime/` → `turns/`, `capabilities/`,
`approvalPage/` → `agentAccounts/` → `routes/` (ACP agents, GTA API keys) → `gta/`, `hubClient/`,
`pairing/`, `agentPrograms/` → `tools/` (the sandbox) → storage, protocol, config and helpers
below; checked over `connector/layers.json`. Protocol types are generated from the server's
schema; GTA's from `connector/schema/gta`. The server sends the tool SDK with every tool run
(`threads/tool_runs`), so a new SDK helper needs no connector release.

### 4.6 Seeds and the library

`server/seed/` holds the DMW library (`library/`, installed at every start and pinned by every
project), the project that develops DMW's own ontologies (`dmw-process-ontology/`) and fictional
or public examples (`processes/`, the default; `text-corpus/`, which shows the target shape:
pin the library, bind roles, carry only data; `annual-reports/`). `rg/` is a real project's
content: target, its own home (P2, EDGES-1). Every seed loads through `dmw.seeding` over HTTP,
with the same checks as any client; only the installation's load of the library leaves out the
process graph's at earlier recorded versions (ADR-0037, amendment 4). `scripts/distribution.toml` says what a release ships.

### 4.7 Contracts between containers

Each contract has one producer, and its copies are generated. `just check-generated` checks every
row but GTA's, whose export needs SSH to the GTA repository:

| Contract | Producer | Generated for |
|---|---|---|
| HTTP API, `schema/openapi.json` | `server/src/dmw/api` | `frontend/src/api/generated` |
| Error codes | `kernel/error_codes.py` | the web app's problem codes |
| Connector protocol `dmw-connector/1` | `threads/protocol` | `connector/src/protocol` |
| Live messages | `threads/live` | the web app's validators |
| Process vocabulary | `content/process/graph/dmw-process.ttl` | the web app's `processVocabulary.ts` |
| Connector configuration | `connector/schema/connector-config.schema.json` | `connector/src/config/generated` |
| GTA (pinned from the GTA repository) | `connector/schema/gta` | `connector/src/gta/generated` |

A Python client of the HTTP API is a gap: eight hand-written ones stand in (EDGES-6). The GTA
contract version is also typed by hand in the server's and the connector's clients (ARCH-1).

### 4.8 Tooling

`justfile` is the one entry for every task (`just --list`). `scripts/` holds the checks and their
ratchet baselines (`just check`), the gate (`scripts/gate_runner`, `just gate`; change levels and
path risks in `scripts/code_map.toml`), deploy (`scripts/deploy_setup.py`), worktrees and the
sandbox. `tools/` holds corpus converters and benchmarks, outside the release. Pins live in
`versions.toml`.

## 5. Runtime views

### 5.1 A step in a Thread

The server numbers every entry, so all participants see one order. C resolves the step against
B (Workflow version, prompt, pinned versions), sends it to the host's connector, which runs it
through an agent (ACP) or GTA; the agent reads through the MCP endpoint; the result comes back
as an entry with versions and usage, and live updates go to every browser. A tool step sends
references and small values; the connector fetches the blobs it lacks and runs the merged tool
version in an empty folder with limits. Detail: [threads.md](components/threads.md),
[processes.md](components/processes.md).

### 5.2 A change set through review

A step or a person proposes; B diffs by triples, runs the checks through D's engine and the
conflict check; curators decide; merge makes new versions of all items together, or none. Today
decide and merge have two entry paths, the change set's review step or the route deciding
directly (SC-1); 58 write routes wait on ADR-0026 D6 (`scripts/one_owner_baseline.toml`,
`write-route`). Which path stays is decision P3. Who may decide, merge, bind a custom import
or move a source's `main` has one owner, `ReviewAuthority` in `api/composition`, built once
for the application (SC-2, closed). Detail: [reviews.md](components/reviews.md).

## 6. Deployment

| How | What runs | Owner |
|---|---|---|
| Local, no Docker | `just server`, a local MongoDB; `--light` for SQLite search | `scripts/local_setup.py` |
| Local, Docker | `compose.yaml`: web, server, MongoDB, mongot; `compose.light.yaml` | `just up` |
| Server installation | `compose.yaml` + `compose.production.yml` + a front (`compose.caddy.yml` or `compose.host-proxy.yml`) | `scripts/deploy_setup.py`, [deploy.md](deploy.md) |
| ResearchSpace, exchange targets | `compose.researchspace.yml`; `compose.exchange.yml` (disposable QLever, NRESE) | their compose files |
| Connector | one executable per platform, released by `.github/workflows/connector-release.yml` | [connector-release.md](connector-release.md) |

The update of a live installation (unpack beside, back up, switch, smoke-test, roll back) runs
through a helper outside the repository: target, a command of `deploy_setup.py` (EDGES-5).

## 7. Cross-cutting concepts

| Concept | Owner and rule |
|---|---|
| Identity and versions | An item version is the Git blob of its file, `item ID @ blob`; a collection version is a commit, `collection ID @ commit` (both `kernel/refs.py`). IRIs from `data.identifiers`. |
| Errors | One error type with a stable code (`kernel/errors.py`, `error_codes.py`), RFC 9457 over HTTP, the same shape on WebSocket and MCP. The web app words a refusal by its code, never by its text. |
| Settings | Four kinds, each with one owner: server configuration (`kernel/config`, defaults in `configuration_defaults.toml`), installation settings and project rules (module A), a person's preferences (module A; device layout stays in the browser). "It depends" is a project setting with a performance-first default. |
| States | Explicit state machines: `kernel/state_machine.py`, `frontend/src/shared/state`, `connector/src/stateMachine`. A status is never set directly. |
| Texts | Everything a person reads exists in English and German through the owner's catalogue (`frontend/src/i18n`, `connector/src/locales`); one set of copy rules (`frontend/scripts/copyRules.mjs`). System terms: [glossary.md](glossary.md). |
| Design | The UI standard ([ui-primitives.md](../frontend/docs/ui-primitives.md)): parts first, theme tokens only, no new look. |
| Provenance | Built only from recorded facts (Thread entries, versions, routes, decisions), never by an LLM. |
| Security | Argon2 passwords; one vault seals server-held secrets (`kernel/secret_vault`); users' keys stay on their PCs; MCP tokens are scoped to one Thread. Paths that enforce it carry the gate risk `security`. |
| Stored data | The live database is permanent. Upgrades of stored data have no common owner today: target, one migration runner with a ledger in the kernel (SC-10, SRD-4). |
| Provisional decisions | Marked "built provisionally" in code, with no register: target, a register with ids (SC-3). |

## 8. The owner map and how it stays true

[Who owns what](code-map.md#who-owns-what) is generated by `just code-map` from
`scripts/owner_map.toml`; `just check-code-map` (in `just check`) fails when

- a top-level folder, a route group under `api/routes`, the prefix of a stored collection or a
  section of `configuration_defaults.toml` is claimed by no row, or by two;
- a row names two owners (every other place is *to merge*, with its finding id);
- a path a row names is gone, so a finished merge updates its row;
- a ratchet baseline holds more or fewer entries than its ceiling in the same file.

What is generated: the package tree with each package's own statement, the dependency rules from
the contracts and `layers.json`, the UI catalogue, and the owner map's tables. What is written by
hand: this document, the rows of `scripts/owner_map.toml`, and the owners of areas in
`scripts/code_map.toml`.

## 9. Targets

The plan of 19 Dec changes the skeleton in these places; each is a row in the owner map until it
lands. RG out of DMW: generic document names, RG's content in its own home, fictional test
fixtures (SRD-1, SRD-2, SC-6, SC-7, WEB-2, EDGES-1 to 3; after P2). One owner per decision on the
server (SC-1, SC-2, WEB-1, WEB-3, WEB-6). A migration runner with a ledger (SC-10, SRD-4). A
register of provisional decisions (SC-3). One generated Python client and a deploy update command
(EDGES-5, EDGES-6). Splits by job and folders by concern (SC-8, SC-9, SRD-6, SRD-9 to 11,
EDGES-8). One browser test harness (WEB-7).

## Change log

| Date | Change | By |
|---|---|---|
| 2026-10-19 | First draft for the MVP; approved (ADR-0004 to ADR-0006) | Claude, Johannes |
| 2026-10-29 | Composition row, security, keychain after the MVP | Johannes |
| 2026-12-19 | Rewritten as the skeleton of the build at `7d260639b`, with the owner map (§8); the 29 Oct text archived | the architecture lead, for the orchestrator |
