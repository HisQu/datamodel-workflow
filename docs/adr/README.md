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
| [0007](0007-thread-log-and-agent-sessions.md) | Gap-free Thread logs, forks by reference, frozen turn input, agent sessions as caches | accepted | 2026-10-19 |
| [0008](0008-steps-and-workflows-as-pinned-definitions.md) | Processes pin their definitions and bind data through typed selectors | accepted | 2026-10-19 |
| [0009](0009-connector-device-identity-and-scoped-mcp-tokens.md) | Connector identity by device authorization and a device key; Thread-scoped MCP tokens | accepted | 2026-10-19 |
| [0010](0010-account-keychain-in-age-format.md) | The optional account keychain is end-to-end encrypted in the age format and opened only in the connector | accepted | 2026-10-19 |
| [0011](0011-connector-protocol-over-one-websocket.md) | One outward WebSocket with acknowledged, idempotent messages, typed from the server's models | accepted | 2026-10-19 |
| [0012](0012-iris-under-one-configured-base.md) | Every identifier is an IRI under one configured base, resolved by the server | accepted | 2026-10-19 |
| [0013](0013-provenance-graphs-from-recorded-facts.md) | Each extraction result is an assertion graph and a provenance graph, built deterministically from recorded facts | accepted | 2026-10-19 |
| [0014](0014-exchange-through-graph-store-and-files.md) | Exchange with QLever and NRESE through one exporter port, by named graphs, with a staged backward direction | accepted | 2026-10-19 |
| [0015](0015-tools-run-on-the-hosts-connector.md) | Item tools run on the host's connector in a restricted process; only reviewed versions run | accepted | 2026-10-20 |
| [0016](0016-skills-as-versioned-agent-skills.md) | Skills are versioned items in the Agent Skills format, delivered by folder sync and through DMW's MCP | accepted | 2026-10-20 |
| [0017](0017-capabilities-as-discovered-facts.md) | Model capabilities are discovered facts with sources; overrides are versioned data | accepted | 2026-10-20 |
| [0018](0018-curated-artifacts-and-local-derived-data.md) | Curated artifacts are reviewed items in Git; derived data is content-addressed, local-first and rebuildable | accepted | 2026-10-20 |
| [0019](0019-agent-runtime-port.md) | The connector runs agents behind one agent-runtime port; ACP stays the runtime, T3 Code is a later candidate behind it | accepted | 2026-10-19 |
| [0020](0020-llm-api-access-through-gta.md) | LLM API calls go through GTA, run by the connector as a pinned sidecar; DMW's TypeScript API clients are removed | accepted | 2026-10-20 |
| [0021](0021-the-process-library-is-a-governed-data-model.md) | The process library is a governed data model: one vocabulary, a derived process graph, reviewed shapes, library pins with role bindings, and a lifecycle | accepted | 2026-10-20 |
| [0022](0022-hosted-workspaces-and-a-source-control-port.md) | Sources and workspaces live on DMW's own Git host, behind a source-control port DMW owns | accepted | 2026-10-21 |
| [0023](0023-server-side-api-key-routes.md) | The server calls providers only with administrator-held API keys, for the groups administrators approve and projects name, within each key's budget | Accepted | 2026-10-28 |
| [0024](0024-identity-for-companion-apps.md) | Companion apps such as ResearchSpace sign users in through an OpenID Connect provider backed by DMW accounts | accepted | 2026-10-21 |
| [0025](0025-write-back-from-companion-apps.md) | Edits in companion apps enter DMW as attributable proposals against a published revision, reviewed in DMW | accepted | 2026-10-21 |
| [0026](0026-reviews-and-server-actions-as-process-steps.md) | Every action that changes the data model is a process step (revision 2) | Accepted | 2026-10-26 |
| [0027](0027-savepoints.md) | Savepoints preserve an administrator's DMW instance | Accepted | 2026-10-26 |
| [0028](0028-who-may-merge-their-own-change.md) | Who may merge their own change is a project setting, per kind of change and role | Accepted | 2026-10-26 |
| [0029](0029-the-process-data-model-is-its-own-project.md) | The process data model is its own project, which domain projects pin and extend | Accepted | 2026-10-26 |
| [0030](0030-dmw-supervises-its-services.md) | DMW supervises its own services | Proposed | 2026-10-26 |
| [0031](0031-work-happens-in-threads.md) | Work happens in Threads: direct edits, reviews, memories and new items run as Workflows | Accepted | 2026-10-27 |
| [0032](0032-typed-inputs-and-outputs.md) | Steps and Workflows declare typed inputs and outputs in the process vocabulary | Accepted | 2026-10-27 |
| [0033](0033-readable-versions-and-lineage.md) | Versions people can read: semantic version labels, and update or derive | Accepted | 2026-10-27 |
| [0034](0034-one-search-mongodb-search-by-default.md) | One corpus search: MongoDB Search by default, SQLite FTS5 as light mode | Accepted | 2026-10-27 |
| [0035](0035-external-connections-and-a-github-app.md) | External connections behind a provider port, GitHub App first; the server's one vault in the kernel | Proposed | 2026-10-27 |
| [0036](0036-connector-tray-and-installer-in-rust-with-tauri.md) | The connector's tray and installer are a thin Rust app on Tauri 2 | Accepted | 2026-10-27 |
| [0037](0037-the-dmw-library-is-part-of-dmw.md) | The DMW library is part of DMW: it installs itself, every project pins it, updates are reviewed | Accepted | 2026-10-27 |
| [0038](0038-items-are-kinds-of-items.md) | An item can be a more specific kind of another item: `rdfs:subClassOf` between items | Accepted | 2026-10-28 |
| [0039](0039-work-tabs-a-router-per-tab-one-docking-component.md) | Work tabs: a router per tab, one pinned docking component behind the workspace owner | Accepted | 2026-10-28 |
| [0040](0040-switching-workflow-within-a-thread.md) | Switching Workflow within a Thread, fed by the outputs so far | Proposed (built provisionally) | 2026-10-29 |
| [0041](0041-run-and-workflow-naming.md) | A run of a Workflow is a Run (Durchlauf); Workflow names the template | Accepted | 2026-10-30 |
| [0042](0042-project-checkpoint-is-one-git-bundle.md) | A project checkpoint is its own Git as one repository, downloaded as a Git bundle | Proposed (built provisionally) | 2026-11-02 |
| [0043](0043-abstract-steps-bound-by-the-nesting-workflow.md) | A Workflow may leave steps abstract; the Workflow that nests it binds them, and one typed fit rule checks the result | Proposed | 2026-11-02 |
| [0044](0044-maintained-items.md) | A project may declare items a tool step keeps up to date; they record what built them | Accepted | 2026-11-03 |
| [0045](0045-data-model-ready-by-example.md) | A data model earns readiness for a task through reviewed examples | Taken by the orchestrator on delegation | 2026-11-15 |
| [0046](0046-connector-sets-up-the-pc.md) | The connector sets up the PC from what reviewed tools name by digest | Accepted by the orchestrator on Johannes's delegation; he may reverse | 2026-11-19 |
| [0047](0047-skip-only-what-nothing-needs.md) | A step can be skipped only when no later step needs what it delivers | Taken by the orchestrator on delegation (built) | 2026-11-19 |
| [0048](0048-derivation-rules.md) | Derivation rules are items; the derived graph is rebuilt, never stored | Proposed (built provisionally) | 2026-12-09 |
