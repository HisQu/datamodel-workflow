# Naming and semantics review, 25 Oct 2026

Area: names of packages, modules, folders, public classes and functions, routes, error codes and
config keys, compared with [glossary.md](glossary.md), [architecture.md](architecture.md) and the
component specs. Package P3 of the organisation phase. Goal (Johannes, 25 Oct): a reader, also a
colleague new to the code, finds where things live, and things are named for what they are.

**Method.** Three read-only reviews (Python server; web app; connector, tools, scripts and
contracts), each finding backed by a file and line, then merged and checked here. Counts of
importers are `grep` counts at the commit the finding was made.

**Classes.**
- **(a) internal rename:** module-private, or a local folder or file name.
- **(b) public rename:** an import surface used by other modules, or a TypeScript export.
- **(c) contract rename:** wire names, stored names, error codes, config keys, URLs, user-facing
  commands, pinned package names. These are decisions; this review proposes them.

**Status.** *Done* (commit given), *P4* (Python class (b), waits for the module restructuring of
package P4), *Proposal* (class (c), for the orchestrator and Johannes), *Glossary* (a glossary
entry Johannes confirms).

**Rank.** *High:* a reader forms a wrong model. *Medium:* a reader has to read the code to find
out. *Low:* cosmetic.

## Summary

1. **A few core words each mean several things.** "Route", "host", "connection", "source",
   "batch", "tool", "module", "item" and "collection" each name two to six different things, and
   the glossary defines few of them. This misleads more than any single file name (NR-1 to NR-9).
2. **The glossary is mostly v1.** It defines Recipe, Run, Release and Connection, which v2 code
   doesn't use in that sense. It lacks change set, item, connector, route, Workflow, memory,
   capability, curator and others the code is built on (NR-40).
3. **Misleading TypeScript names were fixed now.** Fifteen folders and files moved or were renamed
   (NR-3, NR-11, NR-15). The connector's layer baseline went from 8 to 2 entries on the way.
4. **Python class (b) renames wait for P4** (list below). Class (c) is a list of proposals.
5. **Spec IDs in names are rare.** Production identifiers carry none. Test names and one web-app
   type (`Milestone = "M1"…"M6"`, shown to users) do (NR-25, NR-36).

## High

| ID | Names today (evidence) | What it is | Proposed | Class | Status |
|---|---|---|---|---|---|
| NR-1 | "route": provider route (provider-routes.md, wire `RouteKind`); HTTP routes (`dmw/api/routes/`); error `route_not_found` (`kernel/errors.py:86`, an unknown URL); connector `routes/`; web app `appRoutes.tsx`, `ROUTE_PATTERNS` | "Route" in the specs is the way a turn reaches a model | Keep "route" for provider routes. Error code `path_not_found`. HTTP and React Router keep "routes" as the framework's term, and the glossary says so | (c) error code; glossary | Proposal, Glossary |
| NR-2 | "host" / "hosting": the Thread's host (threads.md); `threads/server_host/` (server-held keys, PR-1); `content/hosting/` (Git smart HTTP); `threads/service/hosting.py` (host role, settings, Workflow actions); `threads/persistence/hosting.py` (agent sessions, host offers); wire fact source `override_host` (the PC owner); `routeHost` (a hostname) | Six things | "Host" only for the Thread's host. `content/git_host/`, `threads/server_keys/` (with `server_host.py` inside), `threads/service/thread_control.py`, `threads/persistence/sessions_offers.py`; wire `override_pc_owner` | (b) Python; (c) wire | P4, Proposal |
| NR-3 | "connection": glossary "a user's way to reach a model provider" (v1); `content/hosting/connections.py` (a source followed by a corpus); `connector_hub/connection.py` (a socket); web app `connection/` (server readiness) | Four things | `source_connections.py`; web app `serverStatus/`; glossary row marked v1 | (a/b) TS; (b) Python; (c) stored `dmw-connections.json`, URL `/sources/{id}/connections` | Done 2e660409 (TS); P4; Proposal |
| NR-4 | `threads/batches/` vs `threads/batching/` (`batching/plan.py:1`) | Batch runs (scheduler) vs packing segments into model calls for an extraction plan (W-14) | `threads/extraction_planning/` for `batching/` | (b), 6 importers | P4 |
| NR-5 | RG words in generic code: `vita`, `regest` (`threads/batching/plan.py`, `content/process/batch_artifacts.py:33-34` `regest_segment_type`), route `/batches/:id/vitae/:vita` | A document and its segments | `document`, `segment` / `entry_segment_type`; route `/batches/:id/assemblies/:unit` | (c): stored `dmw-batch-plan/1`, URL | Proposal |
| NR-6 | "collection" and "repository" each mean Git and Mongo: `content/model/collections.py` ("one Git repository each") vs `content_collections` (Mongo); `project_repository.py`, `corpus_repository.py` (Git) vs `BatchRepository` (Mongo) | Two storage kinds under one pair of words | Content `Collection` → `Repository`; Git `*_repository.py` → `*_git_store.py` | (c): `<collection id>@<commit>` is stored | Proposal |
| NR-7 | One `CollectionId`, five URL nouns: `/sources/{source_id}`, `/repositories/{repository_id}`, `/workspaces/{id}/mounts/{source_id}`, `/corpora/{corpus_id}`, `/git/{repository_name}` | The same identifier | One noun per resource kind; `/repositories/{id}` for anything kind-independent | (c) URLs | Proposal |
| NR-8 | "source": two `source_updates.py` (`data/knowledge/model/` re-anchors a result; `threads/service/` updates a corpus from its hosted source); source scope, batch source, memory source, release "source graphs", `threads/source_inputs/` | Five or more things | "Source" only for a hosted Git source. `carry_forward.py`, `batch_input.py`, `memories/domain/passages.py`, "corpus graphs", `threads/frozen_scopes/` | (b) Python | P4 |
| NR-9 | `data/native_threads.py`, `NativeThreadsState` | OS worker threads that own pyoxigraph and reasonable objects | `native_workers.py`, `NativeWorkerState` ("Thread" is module C) | (b), 6 importers | P4 |
| NR-10 | `content/model/`, `data/knowledge/model/` | Module B's and D's domain values, not the Data model (glossary) | `content/domain/`, `data/knowledge/domain/`, as in `accounts/domain`, `threads/domain`. The package docstrings now say "not the Datamodel" (97781454) | (b), 175 + 76 importers | P4 |
| NR-11 | Web app `features/data/`, `api/data/`, beside `threads/data/` and `workflows/data/` (loading hooks) | Module D, knowledge data | `knowledgeData/`; the hook folders could become `loading/` | (b) | Done 2e660409 (module D); hook folders open |
| NR-12 | Dataset version: `DatasetVersion`, `DatasetRelease` (`datasets.py:79`), `ReleaseContext`, `release_graphs.py`, wire `publication_version`; plus `ReleaseNote` (a merge note) | One concept, three names; "Release" in the glossary is a v1 bundle | "Dataset version" everywhere; `ReleaseNote` → `MergeNote` | (c): `publication_*` in `dmw-companion-capture/1` | Proposal |
| NR-13 | "tool": `TurnStart.tools` (MCP tools for the agent) beside `ToolTurnStart.tool` (an item tool); connector `mcp/dmwToolClient.ts` | Two kinds of tool in one message | Wire `agent_tools`; `dmwMcpClient` | (c) wire; (b) TS | Proposal |
| NR-14 | Config `skill_servers`, `personal_servers`, wire `mcp_servers` | MCP servers the PC owner offers; the glossary's Skill is an instruction file | `shared_mcp_servers`, `personal_mcp_servers` | (c) config | Proposal |
| NR-15 | Connector `runtime/` held the composition root and low-level helpers; `hub/` is a client; `process/` holds OS child processes; `validation/` is one JSON Schema validator; `routes/api/` is the API-key route | Misleading folder names, and upward imports into `runtime/` | `timing/`, `config/connectorVersion.ts`, `hubClient/`, `childProcess/`, `jsonSchema/`, `routes/apiKey/`; `TurnResultBuilder` to `routes/` | (a/b) | Done 25d50e88, 1772e813 |
| NR-16 | Agent "profile" (`user`/`dedicated`), "setup" (`extend`/`dmw_only`), `permission_profiles`; spec "Agent profiles" defines setups | Two axes, three "profiles" | `profile` → `agent_home`; keep `agent_setup`; "profile" only for permission profiles | (c) config, wire | Proposal |
| NR-17 | Tool "consent" vs "approval": `tools/consent/`, `approvalPage/`, `tool_consent.*`, error `tool_consent_required` titled "Approve this tool…", CLI `tools approve` | One act, two words | "Tool approval" throughout | (c) config, error code | Proposal |
| NR-18 | The server's public address: `threads.connector_hub.public_origin` (also used by mail links), `DMW_URL`, `DMW_SERVER_URL`, `DMW_ORIGIN`, `LOCAL_ORIGIN`, `PROJECT_SERVER_ORIGIN`, `/api/connectors/server-address` | One installation-wide value under a module's section, seven names | `server.public_origin`; one env var | (c) config | Proposal |
| NR-19 | `/api/connector/tool-uploads/{turn}/inputs/…` (GET reads), key `threads.tools.upload_path` mounts both routers (`api/application.py:296-297`) | Reads under an "uploads" URL; singular `/connector/` | `/api/connectors/turns/{turn}/outputs/…` and `…/inputs/…`; key `turn_files_path` | (c) URL, config | Proposal |
| NR-20 | Web app `milestones/` (`Milestone = "M1"…"M6"`, text "Coming in milestone M2") | The notice for a feature the server doesn't serve yet | `errors/unavailableFeature/`; text "not available yet". M2–M7 are built | (b) + UI text | Proposal (user-visible text) |
| NR-21 | Web app `features/sources/`, `api/content/sourcesApi.ts` (`SourceDocument`), route `/sources`, label "Sources" | Corpus browsing; the server's `/sources` is hosted Git sources | `features/corpus/`, `CorpusDocument`; route and label are Johannes's call | (b) + (c) URL, label | Proposal (one decision for code, URL and label) |
| NR-22 | Web app "Process" for one Workflow: `ProcessView`, `useProcess`, `loadProcess`, `ProcessReader`, `ProcessDisplay` (`features/workflows/`) | Loading and drawing one Workflow version; elsewhere "process" covers all process items | `WorkflowView`, `useWorkflow`, `WorkflowReader`, `WorkflowDisplay` | (b), 11 importers | Open (next TS pass) |

## Medium

| ID | Names today | Proposed | Class | Status |
|---|---|---|---|---|
| NR-23 | Mongo repositories in `content/records/`, `data/knowledge/records/`, `accounts/persistence/`, `threads/persistence/`; `memories/domain/records.py` is the domain model | `persistence/` everywhere; `memory.py` | (b) | P4 |
| NR-24 | `service/` vs `services/`; `context.py` holds dependency bundles; `content/services` (40 files) and `threads/service` (33) over the twenty-file rule | `services/` everywhere, `dependencies.py`, split by concern | (b) | P4 |
| NR-25 | `threads/preparation/catalogue.py` is the step catalogue module B validates against | `threads/step_catalogue/` with the batch and memory-cleanup catalogues | (b), 16 | P4 |
| NR-26 | `threads/knowledge_handoff/` vs Thread hand-off (host role) | `threads/knowledge_recording/` | (b), 4 | P4 |
| NR-27 | `content/process/values.py` (value kinds), `definition_values.py` (selectors) | `value_kinds.py`, `item_selectors.py` | (b), 19 | P4 |
| NR-28 | `accounts/service/failures.py` holds shared lookups too | `shared_lookups.py` | (b), 13 | P4 |
| NR-29 | `threads/service/tool_support.py`: the gate and recorder for MCP tool calls | `mcp_tool_calls.py` | (b), 8 | P4 |
| NR-30 | `kernel/anchor_impact.py`, used only by module B | `content/impact/anchor_rule.py` | (b), 8 | P4 |
| NR-31 | Vocabulary modules spread over `kernel/rdf_vocabularies.py`, `kernel/dmw_terms.py`, `content/process/graph/vocabulary.py`, `dmw_vocabularies.py`; `kernel/capability_vocabulary.py` holds capability keys | `kernel/vocabularies/`, `dmw_process_vocabulary.py`, `capability_keys.py`; config `[content.capability_vocabulary]` | (b); (c) config | P4, Proposal |
| NR-32 | `data/knowledge/connected_apps/` exports `Companion*`; docs say "connected app" | `companion_admissions/`; glossary "Companion app" | (b), 20 | P4, Glossary |
| NR-33 | "check" also names definition validation (`definition_checks.py`, `tool_step_checks.py`) | `definition_rules.py` | (b), 12 | P4 |
| NR-34 | "module": server module, ontology module (`ModelModule`), `ModuleKind` = project/library, `Dependent.module` | `OntologyModuleGraph`, `ContentRole`, `owner_module` | (b); `ModuleKind` may be stored | P4 (check storage first) |
| NR-35 | Two `canonical_json` forms (repository file layout vs RFC 8785 `jcs.py`) | Package P2's `kernel/json_forms` already separates them (Q-133) | (b) | Done by P2 |
| NR-36 | "Saved run", "recording" and "Thread import" for one thing (`seeding/saved_runs.py`, `dmw-thread-recording/1`, `threads_imports`) | "Thread recording" | (c) stored | Proposal |
| NR-37 | "workspace": the project's cloud workspace (`content/hosting/workspaces.py`) vs a PC folder (`WorkspacePath`) | `ProjectWorkspace`, `ToolWorkingDirectory` | (c) wire | Proposal |
| NR-38 | Route paths: `/accounts/registration` vs `/registrations`; `POST /threads/{id}/fork` vs `GET …/forks`; `/discussion` singular; three search layouts; extraction at two paths; verbs as path parameters | Plural collections, sub-resource search | (c) URLs | Proposal |
| NR-39 | "item": project item, batch item (`threads_batch_items`), "chunk" | `BatchMember`, `ChangeSetGroup` | (c) collection names | Proposal |
| NR-41 | Error codes `stored_content_invalid` and `stored_data_invalid` mean the same failure | `stored_record_invalid` | (c) | Proposal |
| NR-42 | Web app `features/threads/data/useMemberNames.ts` has 17 importers outside Threads | `projects/members/useMemberNames.ts`, with `namedPerson` | (b) | Done by release-screen, 16 Nov |
| NR-43 | Module A spread over `features/auth/`, `features/profile/AccountApprovalsPage`, `projects/`, `session/`, `api/account*.ts` | `features/accounts/`, `api/accounts/` | (b) | Open (next TS pass) |
| NR-44 | One page, five names: route `/profile/accounts`, tab "Registrations", title "Pending accounts", `AccountApprovalsPage`, `listPendingAccounts` | "Registration approvals" | (c) URL, labels | Proposal |
| NR-45 | Authoring forms under `/workflows/new/{step,artifact,skill,…}` | `/items/new/<kind>`, pairing `/items/:ref/edit` | (c) URL | Proposal |
| NR-46 | Split view: `sidePane`, `"dmw-side-page"`, storage keys `dmw.sidePage.*` vs `dmw.split.*` for in-page panes | "side page" for the split view, `dmw.beside.*` for panes | (c) stored keys | Proposal |
| NR-47 | Connector `identity/` and `pairing/` split one concern | One `pairing/` folder | (a) | Open (next TS pass) |
| NR-48 | Connector `routes/apiKey/apiFailures.ts` is mostly GTA error mapping used by capabilities and the CLI | `gta/gtaProblems.ts` | (b), 4 | Open (next TS pass) |
| NR-49 | `tools/annual-reports` package `dmw_ar` | `dmw_annual_reports`; the seeded tool item imports it, so the item's blob ID and the wheel version change | (c) pinned | Proposal |
| NR-50 | `tools/researchspace-config` (`dmw-researchspace-config`) also holds sign-in and installation | `dmw-researchspace` | (b) now, (c) once seeded | Proposal |
| NR-51 | Recipes and scripts named after milestones: `seed-mvp2`, `mvp2-prepare`, `scripts/mvp2_prepare.py` (imported by `text_corpus_prepare.py`) beside `seed-text-corpus`; `rs-up` | `seed-annual-reports`, `annual-reports-prepare`, `researchspace-up` | (c) user-facing commands | Proposal |

## Low

| ID | Names today | Proposed | Class | Status |
|---|---|---|---|---|
| NR-52 | `tools/rg/reviewed-tool.py` is a test copy with another item ID than the seeded `convert-rg-source.py` | `tool_entrypoint_fixture.py`, or test the seed file | (a) | Proposal (tools owner) |
| NR-53 | `tools/researchspace-config/stack/store.py` calls itself a gateway; compose mounts it | `qlever_store.py`, `rs_gateway.py` | (a), compose mounts | Proposal |
| NR-54 | `tools/nrese-check-ab` / `dmw_check_ab`; `tools/cq-manager` holds one import script | `check-engine-ab`; `cq-manager-import` | (a), cited across docs and BB-16 | Proposal |
| NR-55 | Spec IDs in test names: `test_m3_routes.py`, `test_ps1_…`, `test_w8_…` | Name tests by behaviour | (a) | P4 / test owners |
| NR-56 | Config abbreviations: `max_output_tokens` beside `maximum_*`; `env`, `env_passthrough` | `maximum_output_tokens`, `environment` | (c) | Proposal |
| NR-57 | Error-code word order: `invalid_value` vs `output_invalid` | Freeze existing codes; `<noun>_invalid` for new ones | (c) | Proposal |
| NR-58 | `api/mcp/tool_framework.py` `ToolModel` (a pydantic base) beside `ModelUse` (an LLM) | `McpToolSchema` | (b) | P4 |
| NR-59 | Web app `features/ontology/viewer/types.ts` holds a shared domain model (15 importers); test fixtures named like modules (`reviewFixtures.ts`) | `ontologyEntities.ts`; `*.fixtures.ts` | (b)/(a) | Open (next TS pass) |

## NR-40: glossary against the code

| Glossary term | In the code | Proposal |
|---|---|---|
| Recipe, Prepared run, Automation level, Mode A/B, Snapshot (closure hash), Step kind (v1 list) | not used | mark v1-only |
| Run | Thread | point to Thread |
| Source revision | document version | rename the entry |
| Release, Publication | dataset version; change-set merge | see NR-12 |
| Connection, Connect (local runner) | route, server key, grant; connector | replace with Route and Connector |

Central code terms missing from the glossary: change set, item and process item, curator,
connector, route, server key and grant, host and hand-off, Workflow (only inside the Thread row),
entry, turn, path, agent session, memory, capability, library and bindings, repository,
workspace and mount, hosted source, impact and anchor, candidate, term alignment, dataset,
extraction, curation decision, companion app, capture and admission, value kind, selector.

**Proposal:** one glossary pass, with Johannes, that adds these terms with one meaning each and
marks the v1 rows. Every later rename then cites a glossary row.

## What was carried out (classes (a) and (b), TypeScript)

| Commit | Change |
|---|---|
| 69933851, bee60a07, 3b9f9e88 | `app/appPaths` → `shared/routing/appPaths.ts`; one ESLint layer rule for both packages |
| 25d50e88 | connector `timing/`, `config/connectorVersion.ts`, `routes/turnResultBuilder.ts` (layer baseline 8 → 2) |
| 1772e813 | connector `hubClient/`, `childProcess/`, `jsonSchema/`, `routes/apiKey/` |
| 2e660409 | web app `serverStatus/`, `shell/`, `knowledgeData/`, `issueReportsApi.ts`, `SegmentChangeList` |

No `tools/` or `scripts/` rename was safe as class (a): each candidate is a user-facing recipe,
a pinned wheel, a seed history entry or a cross-document reference (NR-49 to NR-54).
