# Roadmap inputs: from MVP 2 to the full app

Status: input for a planning conversation, 2026-10-20 · Not a roadmap: it sets no
priorities and no dates.

This file collects what is still open after MVP 1 and MVP 2, with its source, so nothing
gets lost when Johannes and Claude plan the roadmap. Items are sorted by area. Each row
says where the item comes from, how far it is, and what it waits for.

**Sources read:** [requirements](requirements.md) (§6, §7, §11), every spec in
[components/](components/), [mvp2/](mvp2/), [ADR index](adr/README.md),
[open questions](open-questions.md), [v1 branches](carry-over/v1-branches.md),
[carry-over matrix](carry-over/carry-over-matrix.md), the demo READMEs and runbooks in
[demo/](demo/), and [Johannes's statements of 2026-10-20](sources/johannes-intent-2026-10-20.md).
Items marked *brief* come from this week's chat and are not yet written into a spec.

**State:**

| State | Meaning |
|---|---|
| not started | nothing built, maybe not even designed |
| designed | a spec or ADR describes it; nothing built |
| partial | some of it is built; the row says what is missing |
| built, limited | built, but not verified for real use; the row says why |
| decided, not built | Johannes decided; no spec or code yet |
| open | a question waiting for Johannes (Q-…) or an ADR still `proposed` |

Requirement rows met by MVP 1 or MVP 2 are left out. Status checks against code were
done by reading the tree on 2026-10-20, not by running it.

---

## 1. Content and versioning

FR-MODEL-3 is met by the one-time reviewed CSV import; see [acceptance notes](acceptance-notes.md).

| Item | Source | State | Depends on |
|---|---|---|---|
| FR-VERSION-8: mirror the Git repositories to an external host; pushes come back as proposals | requirements §6.3, §11 "after the MVP"; ADR-0003 | not started | deprecating v1 (§9); Q-5 |
| FR-WF-5: one Workflow over many documents (batch) | requirements §6.4; [mvp2/scope.md](mvp2/scope.md) "out of scope" | built, limited: batch runs on the starter's connector, one child Thread per item, resume without repeated paid calls, started from a vetted Thread (`99dc1afb`, `0987b290`; [workflows.md, As built](components/workflows.md)); no entry from the Workflow page; only the starter controls a batch (built provisionally, awaiting acceptance); the concurrency limit holds per server process | a lease for several server processes; paging item syncs for thousands of items; chunked change sets beyond content annotations |
| AUD-59, quotas: a corpus-wide run needs a rate budget per provider route and resume over several days without repeating paid calls (KISSKI's base quota is 10 requests per minute, 400 per day, 3,000 per month; Pro/Max limits assume ordinary individual use). API-key routes are the default for batches, subscription agents for interactive work | [audit AUD-59, §9.1](architecture-audit-2026-10-20.md#91-ar-1-consumer-subscriptions-team-use-and-quotas) | partial: two-day resume tested; the batch waits on its route's budget (the seam), but every route is unlimited; the start dialog suggests API-key routes. Missing: each route declares `requests_per_minute` and `requests_per_day` in its connector configuration and reports them, with the calls it started, in the capability report; a server budget class reads them | KISSKI's own limits per key (the citation audit confirmed the numbers) |
| Corpus agnosticism: check that the app works on any text corpus, against the original intent | [statement "On corpus agnosticism"](sources/johannes-intent-2026-10-20.md#on-corpus-agnosticism-before-testing-mvp-2-same-day-verbatim); FR-CORPUS-1; A2-7 | built for RG and annual reports; the check against the original intent is asked for | a third, differently shaped corpus |
| ADR-0008: processes pin their definitions and bind data through typed selectors | [ADR index](adr/README.md) | open: proposed (revised 2026-10-20), built as described | Johannes's acceptance |
| ADR-0012: every identifier is an IRI under one configured base | ADR index | open: proposed, built in M6 | Q-34, Q-77, Q-27 (FAIR details) |
| ADR-0018: curated artifacts in Git; derived data content-addressed, local-first | ADR index | open: proposed | server-side FAISS index (§4) changes "local-first" |
| Q-34: IRI form of references. Proposal: HTTP IRIs under one base (ADR-0012); a w3id.org redirect later | [open-questions](open-questions.md#q-34--iri-form-of-references) | open | Q-27 |
| Q-41: merge two changes to one RDF item when their terms don't overlap; else decide per term | open-questions Q-41; [reviews.md](components/reviews.md#open-points) "merges stay item-level" | decided, not built | curation UI (§6) |
| Q-10: migration from v1: import v1 data, or a fresh start with the corpus re-imported? | open-questions Q-10 | open, no proposal | deprecating v1 (§9) |
| The pin cascade: an edit makes new versions of every step and Workflow that pins it, in one change set | [workflows.md W-5](components/workflows.md#w-5--definitions-pin-definitions-data-is-bound-at-run-time); [authoring-ui.md](mvp2/authoring-ui.md) | partial: the form and agent path cascade; seeds repin by one command (`just seed-repin`) | *brief*: what remains is to be named |
| W-12 "Use in my project": copy items between projects | [mvp2/scope.md](mvp2/scope.md) "out of scope"; workflows.md W-12 | not started | skill scopes S-4 (§5) reuse the same copy |
| Q-92: page and position attributes on segments. Proposal: pages stay in metadata until a PDF view highlights evidence | open-questions Q-92; [ingestion.md IN-6](mvp2/ingestion.md) | open | a PDF view |
| Annual-reports converter: tables split across pages are not merged; Docling as a later backend; no OCR | [ingestion.md](mvp2/ingestion.md); [mvp2/build-plan.md](mvp2/build-plan.md) "Risks" | not started | — |
| Import proposals are all titled "Import an annual report"; outline paths sort as text (`10.1` before `2`) | [mvp2/RUNBOOK.md](demo/mvp2/RUNBOOK.md#known-limits-of-mvp-2) | known limit | — |
| Annotation change sets name the document by ID, not key | mvp2/RUNBOOK.md, known limits | known limit | — |
| Corpus import syncs every Git object to disk: 14 ms per document on Windows (1.6 ms without the sync), so all 72,070 RG entries take 37 minutes. Write an import's documents as one pack, synced once | [demo/rg/README.md](demo/rg/README.md#set-up) (measured 2026-10-20) | not started | — |
| Thread import: an imported Thread's model versions are the import's, not the recording's; check-run IDs in check reports keep the recording's values; replayed change sets name no Thread as origin | [demo/rg/README.md](demo/rg/README.md#the-saved-example-runs) | known limit | — |
| RG anomalies: RG 10's 5,610 entries with the whole regest in the head; RG 2's 568 `_AM_` entries | [demo/rg/README.md](demo/rg/README.md#source-questions-for-johannes); [tools/rg](../tools/rg/README.md) | open | Johannes |
| RG shapes: the core ontology `core@d9cb1be6` has none; the RG project checks consistency and competency questions only | [demo/rg/README.md](demo/rg/README.md#generic-processes-rg-bindings) | open | Johannes: shapes elsewhere, or proposed by a run |

## 2. Threads and agents

| Item | Source | State | Depends on |
|---|---|---|---|
| Agent sessions move into GTA (`session.*`: new, prompt with streamed updates, permissions by policy, cancel and close); GTA drives agents through the ACP Python SDK | [ADR-0020, Open points](adr/0020-llm-api-access-through-gta.md#open-points) | not started; needs its own decision against ADR-0019's runtime port | the ADR-0020 review trigger (§3); GTA owners (§11) |
| T3 Code as a later runtime behind the agent-runtime port | ADR-0019; [statement "On building on T3 Code"](sources/johannes-intent-2026-10-20.md#on-building-on-t3-code-same-day-verbatim) | not started; deliberately deferred | the session decision above |
| W2-4 session efficiency: native session IDs in the journal, ACP `session/load`, `seen_through_entry` and delta input, warm adapter pool, MCP auth memo | [processes-build-plan.md W2-4](components/processes-build-plan.md#wave-2-in-this-order-each-independent-once-the-slice-runs) | not started | may move into GTA with the sessions |
| Q-47: a redact action hides content in the log, keeping a fingerprint, who and why | open-questions Q-47 | decided, not built (only secret screening exists) | — |
| Q-49: one subject per Thread. Proposal: (a) one subject; several through batches or tools | open-questions Q-49 | open | the orchestrator (§5) |
| Q-66: where "read up to" is kept. Proposal: browser now; server record when users work across devices | open-questions Q-66 | open | — |
| Q-50: cost limits in tokens and calls; unknown usage is never 0 | open-questions Q-50 | decided; build state not checked | the orchestrator (§5) |
| An `@agent` message gets a reply without DMW tools; process changes need "Improve this process" | [demo/2026-10-21/README.md](demo/2026-10-21/README.md#known-rough-edges-avoid-on-stage) | known limit, by design | — |
| A host offer has no log entry kind; that part of Q-60 waits for Johannes | [threads.md, As built](components/threads.md#as-built-for-the-web-apps-gaps-q-57-q-60-to-q-65) | open | — |

## 3. Connector and GTA

| Item | Source | State | Depends on |
|---|---|---|---|
| FR-CONN-4 (second half): the optional end-to-end-encrypted account keychain | requirements §6.6; ADR-0010 (accepted); [connector.md CN-10](components/connector.md#cn-10--the-optional-account-keychain-end-to-end-encrypted) | not started: the `keychain` feature does not exist yet | — |
| FR-CONN-6 (second half): model scores from reviewed outputs, as facts with source `measured` | requirements §11 "later"; [capabilities.md](components/capabilities.md#open-points) | not started | skill evaluation S-3 (§5) |
| API-key routes (OpenAI, Anthropic, Gemini, KISSKI) tested only against a local fake through the real GTA | [mvp2/RUNBOOK.md, known limits](demo/mvp2/RUNBOOK.md#known-limits-of-mvp-2) | built, limited | Johannes's keys |
| Gemini CLI route not installed on the build PC | mvp2/RUNBOOK.md, known limits | built, limited | — |
| Agents' context sizes are asserted once per project in a reviewed override | mvp2/RUNBOOK.md, known limits | known limit, by design (no hardcoded model facts) | — |
| OpenCode as a further provider | [statement on ADR-0019](sources/johannes-intent-2026-10-20.md#on-adr-0019-and-the-provider-scope-same-day-verbatim) | not started; "for after the MVP" | — |
| ADR-0020 review trigger: after MVP 2, count DMW changes that also needed a GTA change; if routine, revisit the ADR | [ADR-0020, Acceptance](adr/0020-llm-api-access-through-gta.md#acceptance-2026-10-20) | due now | git history of MVP 2 |
| GTA: lazy imports so the sidecar starts faster than about 3 s | *brief*; [connector.md, As built](components/connector.md#as-built-providers-and-capability-facts) ("about 3 s") | not started | GTA owners (§11) |
| GTA `batch.*` namespace for bulk completions | ADR-0020, Open points | not started (reserved) | the orchestrator (§5) |
| Q-96: choices made moving API routes to GTA. Proposal: keep (1) `tools = true` on API routes and (2) fallback routes as a Thread setting | open-questions Q-96 | open (3 is done: GTA PR 30) | — |
| Q-81: reviewed tools on PCs by default. Proposal: ask once at pairing, "allow" preselected | open-questions Q-81; Johannes answered in direction in the [2026-10-20 statement](sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim) | open in the file | — |
| Q-82: test tools before review. Proposal: merge-then-run now; a WASM runtime after the MVP; curator-approved trial runs on top | open-questions Q-82 | open | — |
| Q-52: pairing routes in the OpenAPI document. Proposal: generate the connector's types from it | open-questions Q-52 | open | — |
| Q-59: key fingerprint during pairing. Proposal: the connector prints it next to the code | open-questions Q-59 | open | — |
| ADR-0015: item tools run on the host's connector, restricted; only reviewed versions run | ADR index | open: proposed, built | — |
| W2-2 PC cache, lazy blob fetch, run memo (also the memo for Python tools) | processes-build-plan W2-2; [processes.md, As built](components/processes.md#as-built-python-tools-workspace-files-and-corpus-imports-mvp-2-2026-10-19) | not started | — |
| W2-6 local MCP facade and `run_tool` for item tools named in skills | processes-build-plan W2-6 | `run_tool` built on the server's MCP endpoint (2026-10-28, provisional); the local facade not started | W2-2 |
| Choosing the workspace file from a list (the participant types its path today) | processes.md, As built (MVP 2) | not started | — |
| Signed installers; the connector as a background service | [connector.md, Open points](components/connector.md#open-points) | not started | Q-5 |
| v1 take item "check a key when it is added" | [v1-branches.md, Take](carry-over/v1-branches.md#take) | built (`keys set` checks before storing) | — |
| v1 take item "a length stop is final, never retried" | v1-branches.md, Take | built for API routes (`apiTurnRoute.ts`); ACP routes not checked | — |
| v1 consider-later: an output cap per request from the measured prompt | v1-branches.md, Take | built in GTA (`src/gta/completion/budget.py`, at DMW's pin) | — |
| Guided connector setup after a new account's first sign-in: install, pair, sign in the agents (the dedicated Codex profile, RGC-1), a test turn, then the first Thread; skippable and resumable, progress read from server state. Today the pairing page, the connector list and the pair command exist separately, and the connector is run from a repository checkout (signed installers come after the MVP) | [statement](sources/johannes-intent-2026-10-20.md#guided-connector-setup-same-day-verbatim); [connector.md](components/connector.md) | designing (`/architect` sketch for Johannes's sign-off) | how users get the connector without the repository |
| RG campaign RGC-1: Codex brings the user's own MCP servers into Threads under `profile = "user"` and runs them without asking; the connector's `CODEX_CONFIG` switches off its shell, apps, plugins and sub-agents but cannot remove them. Default the template's Codex to `profile = "dedicated"` (one `agents login codex`), and have `status` warn about a user profile. Also RGC-16 and RGC-20 (stale adapter sessions after a server restart; idle Thread sessions holding the agent process limit), for the lifecycle supervisor package AUD-18 to AUD-22 | [campaign.md, Findings](demo/rg/campaign.md#findings); [connector.md](components/connector.md) "Codex's own tools and the profile" | partly fixed; rest not started | Johannes's login for the dedicated profile |

## 4. Search and embeddings

| Item | Source | State | Depends on |
|---|---|---|---|
| MongoDB Search (`mongot`) for full-text and expert search, building on PR #177 and MongoDBAPI's `feature/regest_search`; server-side, read-only | *brief*; [statements "Accepting NFR-17 and MongoDB search" and "On search"](sources/johannes-intent-2026-10-20.md#on-search-the-v1-branch-check-and-skills-same-day-verbatim) | built 2026-10-27 (P6): MongoDB Search by default, SQLite FTS5 as light mode ([content.md D-16](components/content.md#d-16--corpus-search-m3), [ADR-0034](adr/0034-one-search-mongodb-search-by-default.md), Proposed); expert search by annotation label still open | Simeon owns later engine work (F31); question 1 below |
| A precomputed FAISS index per frozen corpus version, through the Embedding package; server-side, read-only | *brief* | decided, not built; [vector-search.md V-5](components/vector-search.md#v-5--indexes-are-derived-data-on-the-hosts-pc) and ADR-0018 still say indexes live on the host's PC | the Embedding FAISS backend with a manifest (§11); FR-CORPUS-3 versions |
| W2-1 embedding and few-shot selection: Python seed tools over the pinned `embedding` package | processes-build-plan W2-1; [vector-search.md V-2 to V-5](components/vector-search.md#v-2--the-search-code-is-item-tools) (revised, awaiting Johannes) | partial: the package side is built; tools with `model_use = "embedding"` and a local model run since 2026-10-20 (built provisionally; [vector-search.md, As built](components/vector-search.md#as-built-local-embedding-tools-and-few_shot_examples1-2026-10-20)); API embeddings wait for GTA | Johannes on the revised V-2 to V-5 |
| V-1 source scopes: typed, composable, resolve to frozen units (document to any hierarchical subset) | vector-search.md V-1; [mvp2/scope.md](mvp2/scope.md) "W2-1 out of scope" | designed | W2-1 |
| V-7 / Q-69 few-shot selection: a fixed selector plus a recorded similarity-search tool | vector-search.md V-7; open-questions Q-69 (decided) | built provisionally: `few_shot_examples@1` (ranking, tags, pinned items); the format awaits Johannes | W2-1; ABox view `few_shot_examples@2` (§6) |
| V-8 equivalence checks; W2-7 `match_equivalent_terms` | vector-search.md V-8; processes-build-plan W2-7 | designed | W2-1 |
| Q-83: a shared store for derived data. Proposal: PC only now; server store by digest when two hosts share an index | open-questions Q-83 | open; overlaps the server-side FAISS decision | — |
| Q-84: corpus-wide similarity search. Proposal: an approximate index on the PC when a Workflow needs it | open-questions Q-84 | open; overlaps the server-side FAISS decision | — |
| Search syntax and annotation-label filters (phrases, `OR`, fuzzy), with #177's parser tests as acceptance cases | [v1-branches.md, Consider later](carry-over/v1-branches.md#consider-later) | not started | MongoDB Search above |
| B3: `search_corpus` limited by a key prefix (one report) | [mvp2/build-plan.md B3](mvp2/build-plan.md) (optional) | not started (not found in code) | — |

## 5. Processes and skills

| Item | Source | State | Depends on |
|---|---|---|---|
| FR-DATA-1, FR-DATA-2: vet on a few runs, then one call to an orchestrator that picks models and condenses context | requirements §6.7, §11 "after the MVP" | not started | Q-18; Q-49; Q-50; GTA `batch.*`; source scopes |
| Q-18: what vetting must show, who signs off, stop conditions. Proposal: the orchestrator is a Workflow; budget and stop conditions in the one call; plan and cost shown first | open-questions Q-18 | open | — |
| ADR-0016: skills as versioned Agent Skills, by folder sync and MCP | ADR index | open: proposed | — |
| Skills S-1 cookbook and records; S-2 switches; S-3 model fit and evaluation; S-4 scopes; S-5 reflection; S-6 export and import; S-7 research-grade evaluation; later the MCP Skills extension | [skills.md, Build order](components/skills.md#build-order-after-mvp-2) | designed ("built after MVP 2") | a follow-up ADR for cookbooks and scopes; proposed edits to six other specs ([skills.md](components/skills.md#proposed-changes-to-other-specs)) |
| W2-5 skill folder sync (`skills_directory` per agent) | processes-build-plan W2-5 | not started | — |
| W2-7 remaining seed processes: `check_trigger_coverage`, `draft_competency_questions`, `guideline-lookup` | processes-build-plan W2-7 | partial: the DMW library has "Check trigger coverage" (the example seed's drafts in `upcoming/` were removed after 6dcbba42a, EDGES-3); a "Draft competency questions" Workflow ships with MVP 2 | W2-1 |
| W2-8 `rg_ontology_processor` as a pinned package instead of the JavaScript re-implementations (CO-4) | processes-build-plan W2-8; [carry-over CO-4](carry-over/carry-over-matrix.md) | not started; after the MVP 1 sign-off | the Python tool runtime (built); Ontology-Development owners (§11) |
| Q-80 (e): a robust annotation setup that errors less, lets the LLM correct, checks annotated text exists | open-questions Q-80 | open: proposal rejected, Johannes asked what was meant | — |
| Q-80 (c): seeding label lists from v1 | open-questions Q-80; [label-lists.md](components/label-lists.md#open-points) | decided in direction | label lists (§7) |
| Q-91: structured figures in extraction mode. Proposal: an extraction output contract writing ABox statements with evidence, shape-checked; a table-to-values tool inside it | open-questions Q-91 | open | — |
| ESEF / inline XBRL figures as a cross-check | mvp2/scope.md, out of scope | not started | Q-91 |
| A2-6 "Analyse a chapter" end to end was not run with an agent in the rehearsal | [demo/mvp2/README.md](demo/mvp2/README.md#what-the-rehearsals-did-not-drive-by-hand) | built, limited | today's test |
| Editing an existing skill, and tool code, in the browser (the agent does it today) | mvp2/scope.md; mvp2/RUNBOOK.md, known limits | not started | — |
| Non-sequence Workflows | mvp2/scope.md, out of scope | not started | — |
| Q-44 follow-up: DMW skills as MCP prompts or resources | [mcp-endpoint.md, Open points](components/mcp-endpoint.md#open-points) | not started | S-8 "later" |
| Process governance: the process library as a data model (vocabulary `dmw-process@1`, derived process graph, process shapes and questions as checks, library pins with role bindings instead of copies, lifecycle, conventions artifact, metrics); GW-0 to GW-11 | [process-governance.md](components/process-governance.md#build-plan); [ADR-0021](adr/0021-the-process-library-is-a-governed-data-model.md) | open: proposed | ADR-0021; Q-98 (library access); Q-99; Q-77 (namespace); Q-29 (curation rules) |
| D-4: bringing a change set up to date with the current main state is itself a DMW process (an "Update change set" Workflow). A change set merges only once it is current and its checks have run again | [statement](sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim); audit D-4; [campaign.md, Findings](demo/rg/campaign.md#findings) (parallel proposals from one base added the same terms) | decided, not built | the RG campaign (it owns the seed process files now) |
| AUD-58: Workflow versions measured against pinned starter examples. Opus builds them; Johannes audits them with the historians; they are updated or dropped as content versions change. A layered score per version, never one number: SHACL violations; span and term precision and recall; taxonomy F1 on direct edges and on ancestors; relation F1; strict and minor-fix CQ coverage; pitfalls per 100 axioms as local SHACL/SPARQL checks (not the external OOPS! service); cost, tokens and time. Accepted, edited and rejected counts and repair time per Workflow version, from reviews (FR-CONN-6's data source). Examples split into a development and an evaluation part, so they never sit in the evaluated Workflow's few-shot context (RG examples are picked by tag today). A run manifest per run: model ID and revision, prompt and skill hashes, versions, tokens (closes AUD-23). Repeated runs for ACP subscription agents, which expose no seed or temperature | [statement](sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim); [audit AUD-58, §9.2](architecture-audit-2026-10-20.md#92-ar-2-how-to-tell-whether-one-workflow-version-is-better) | decided, not built | AUD-56 (offsets); AUD-23; the citation audit of AR-2 |
| RG campaign: the agent's authoring loop. Generate "Process item formats" from the format models (RGC-2); `validate_definition` for a list of edits together (RGC-3); refuse agent-given IDs on create or offer local references (RGC-4); an MCP `read_change_set` with the head's items, decisions and comments, a Thread that follows its own change set's head, and `resubmit` for the agent (RGC-5); DMW tools in reply turns after a Workflow ends (RGC-6); ontology modules in process search (RGC-7); an optional Markdown `description` on change sets (RGC-18); the "Update change set" refresh Workflow (RGC-19); large reference artifacts for tools and agents (RGC-14); the propose step reading its own proposed items (RGC-22); recording which Thread messages a step turn passed on or dropped (RGC-23) | [campaign.md, Findings](demo/rg/campaign.md#findings) | not started (validation at the bound version is fixed) | — |

## 6. Curation and review UI

| Item | Source | State | Depends on |
|---|---|---|---|
| Condensed review page: outline, focus and context panes; marks and inbox; candidate proposals ("may duplicate X"); presence and review requests | [curation-ui.md, Build order](components/curation-ui.md#build-order) (Q-80 (j)) | designed: today's page is the M5 card layout | — |
| CU-4 label lists in review | curation-ui.md CU-4 | designed | label lists (§7) |
| Q-85: are marks visible to the team before a decision? Proposal: (a) visible at once | open-questions Q-85 | open | — |
| ABox view and explained examples (`dmw-few-shot-example/2`, comment anchors, view profile, selector `few_shot_examples@2`) | [abox-view.md, Build order](components/abox-view.md#build-order) (Daniel's issue #115) | designed | — |
| Q-86: examples with open interpretation questions. Proposal: may merge and be used, `skip_example` per step | open-questions Q-86 | open | ABox view |
| Q-87: a graph view of instance data. Proposal: after the MVP | open-questions Q-87 | open | ABox view |
| FR-UI-2: combinable, linked views for Threads, Workflows, Ontology and Source | requirements §11 "later" | partial: the views exist, final design open | — |
| FR-UI-3: Thread overview modelled on T3 Code, multitasking | requirements §11 "later" | partial: Thread list with live status | — |
| User-facing text: English is the source; German is translated in one pass once the English text settles. Split `frontend/src/i18n/locales/{en,de}/common.json` (2,739 lines each, 34 areas) into one sorted file per area, merged into the same namespace so no call site changes; a test enforces sorted keys, parity and areas; a script lists German entries whose English source changed since translation (like gettext's fuzzy flag). Server-written user-facing text (check results) becomes codes with parameters rendered from the locale files | [statement](sources/johannes-intent-2026-10-20.md#translations-after-the-english-text-settles-same-day-verbatim); the design review of 2026-10-20 | not started | the English copy pass from the design review |

## 7. Knowledge data and RDF

| Item | Source | State | Depends on |
|---|---|---|---|
| FR-DATA-4: export to QLever and NRESE, tested only against a pyoxigraph stand-in and a file hand-off | requirements §6.7; [knowledge-data.md, As built](components/knowledge-data.md#as-built-in-m6) | built, limited | Q-79 |
| Q-79: run the exchange against real QLever (with `PERSIST_UPDATES`) and NRESE (Docker) | open-questions Q-79 | open | Q-27 scenarios; Docker on the test PC |
| FR-DATA-5: the backward direction and the ResearchSpace connection | requirements §11 "after the MVP"; [knowledge-data.md K-8](components/knowledge-data.md#k-8--the-backward-direction-designed-not-built-fr-data-5); planned as MVP 3: [scope](mvp3/scope.md), [build plan](mvp3/build-plan.md) (M3-5 to M3-8, M3-13, M3-14) | designed; MVP 3 plan revised to Johannes's decisions (2026-10-20): ResearchSpace on QLever, locally; a correction in ResearchSpace is a step of a DMW Workflow, reviewed like any output | ADR-0014; Q-113, Q-116 to Q-121, Q-126 to Q-129; research tasks R4 and R5; the [ResearchSpace trial](research/researchspace-trial.md) |
| FR-DATA-6: reduced export to FactGrid | requirements §11 "later" | not started | — |
| FR-MODEL-5 and FR-DATA-7: full reasoning, NRESE as the check engine | requirements §11; [checks.md](components/checks.md#open-points); A-4 | partial: native OWL 2 RL and SHACL engine built | NRESE's own checkpoints |
| NFR-10 / Q-39: checks in a separate, killable worker pool with a memory cap | requirements §11; open-questions Q-39 (decided) | partial: limits and one engine thread built; the worker pool not | — |
| FR-MODEL-6 (amended 2026-10-27): editing with DMW's forms and agents in Threads; Protégé for viewing through "Download the ontology file (with its imports)", no round trip | [requirements FR-MODEL-6](requirements.md); [his words](sources/johannes-intent-2026-10-26.md#answers-to-the-open-decisions-list-27-oct-evening) | partial: browse, add definition, triple patches; the download action not built | — |
| AUD-57: structured proposals to create and edit classes, properties, restrictions and axioms beside the Turtle editor (smallest version: class or property, parent, label, definition, domain and range) | [audit AUD-57](architecture-audit-2026-10-20.md) | not started | FR-MODEL-6 |
| AUD-56: correct an annotation's span in the source during review. The carried-over `AnnotationTextEditor.tsx` isn't mounted and counts UTF-16 offsets where the wire contract counts code points; it needs an adapter and tests (non-BMP text, selection across controls) | [audit AUD-56](architecture-audit-2026-10-20.md) | not started | — |
| Label lists generated from the ontology by a rule set and adjusted by people (`dmw-label-rules/1`, `dmw-label-list/2`) | [label-lists.md](components/label-lists.md#build-in-one-day) | designed | — |
| Q-88: do new ontology terms wait for a decision before they become labels? Proposal: (a) they wait | open-questions Q-88 | open | label lists |
| Q-71: which property a new definition uses. Proposal: `skos:definition`; a project setting for OBO projects | open-questions Q-71 | open | — |
| Q-74 (later part): load large ontologies' subtrees on demand | open-questions Q-74 | decided, not built | — |
| ADR-0013: provenance graphs built deterministically from recorded facts | ADR index | open: proposed, built in M6 | — |
| ADR-0014: exchange through one exporter port, by named graphs, staged backward direction | ADR index | open: proposed, forward built | Q-79 |
| Q-75: who accepts extraction results. Proposal: a curator of the result's label list | open-questions Q-75 | open | — |
| Q-76: which action creates datasets and exports. Proposal: `propose_change` now; `publish_data` when targets are shared | open-questions Q-76 | open | — |
| Q-77: namespace of DMW's own terms. Proposal: a fixed w3id.org namespace before the first export leaves the team | open-questions Q-77 | open | publishing (§10) |
| Q-78: withdrawing an accepted result. Proposal: `accepted → withdrawn` when a team asks | open-questions Q-78 | open | — |
| Q-90: IFRS taxonomy. Proposal: cite concept names only; ask the IFRS Foundation only if the researcher needs the full taxonomy | open-questions Q-90 | open | — |
| A-5: confirm the core ontology version used for provenance | requirements §9; [carry-over CO-7](carry-over/carry-over-matrix.md) | open (pinned to `d9cb1be`) | Q-27 |
| **Decided 2026-10-20: the RG path builds on branch `rgo-0.5.0-rg-vi-02029` (`d084bada`), pinned by commit, repinned when Daniel tags** ([statement](sources/johannes-intent-2026-10-20.md#the-ontology-base-for-the-rg-path-same-day-verbatim)); the move runs now, not after the release. Move the RG project to Daniel Motz's Factoid Core Ontology (FCO): 0.7.0 is on Zenodo (10.5281/zenodo.23265629, concept DOI 10.5281/zenodo.21738031; namespace `https://hisqu.de/fco#`, which does not resolve yet), while DMW pinned the older core `hisqu.de/ontology/0.1.0` from a June side branch (`core2duo` at `d9cb1be`) until it left the RG model without a bridge on 2026-10-21 ([phase 3](demo/rg/ontology-move-phase-3.md)). The repository's `core` branch (`670fc9d4`, 2026-10-16) is the current state: FCO 0.6.0, FCX 0.1.4 and RGO 0.3.0 (Daniel, 2026-10-20). The Zenodo DHd record's files are labelled FCO 0.7.0 and RGO 0.4.0; Johannes aligns this with Daniel in person. FCO 0.7.0 is in development; Daniel offers RGO 0.5.0 from branch `rgo-0.5.0-rg-vi-02029` (`d084bada`, 2026-10-14: FCO 0.7.0, FCX 0.1.4, RGO 0.5.0, extraction rule 1.4, and worked example regests in `src/ontology/mockup/`: `rgi_RG_III_01482.ttl`, `rgi_RG_VI_02029.ttl`, `rgi_instances.ttl`; it has diverged from `core` by 8 commits each way). Plan: prepare the mapping in DMW as a draft change set against `d084bada`, kept current with the refresh process (D-4), and merge it once Daniel merges into `core` and tags the release. Daniel's worked regests become reference starter examples, pinned to that ontology version; the RG campaign's four starter examples (10300058, 10500240, 10700441, 10905046) are aligned to their modelling patterns. Expert-built examples suit the evaluation part of AUD-58's split, the agent-built ones the few-shot part. The move changes namespaces (`rg:` to `fco:` and `rgo:`), including the three terms of `dmw-provenance@1`. Take the next, cleaned FCO release as a reviewed ontology change set in DMW; import its competency questions through the CQ Manager import as the RG project's starting checks; map the RG campaign's new Event and State classes onto FCO where FCO has them | [statement](sources/johannes-intent-2026-10-20.md#daniel-motzs-core-ontology-on-zenodo-same-day-verbatim) | not started | Daniel's cleaned FCO release with CQs; A-5 |
| v1 consider-later: the factoid pattern as a mapping test; each tool's revision in provenance | v1-branches.md, Take | built: RG's modelling conventions and worked examples; `AgentRan` names agent, version, LLM and GTA per turn | the RG real import (§9) |

## 8. Accounts and permissions

| Item | Source | State | Depends on |
|---|---|---|---|
| FR-ACCESS-2: shared login (OIDC) with sibling apps, and app-to-app transfer with scoped tokens | requirements §11 "after the MVP" | not started (a port names it) | A-6 |
| J-2: personal skills in shared Threads, as the permission `use_personal_skills_in_shared_threads` | [skills.md J-2](components/skills.md#decided-by-johannes-2026-10-20); [accounts.md](components/accounts.md#as-built-members-create-projects-j-1) | decided, not built | skills S-4 (§5) |
| Own password change; an administrator-issued reset link when no mail is configured | [accounts.md, Open points](components/accounts.md#open-points) | not started | — |
| Login throttling in the app (only the web container's `limit_req` today) | accounts.md, Open points | not started | Q-5 |
| Clean-up of registrations that never verify | accounts.md, Open points | not started | — |
| History for account roles (only project roles and curations have one) | accounts.md, Open points | not started | — |
| Session idle timeout and refresh | accounts.md, Open points | not started | — |
| Transactions for acceptance and project creation once MongoDB runs as a replica set | accounts.md, Open points | not started | MongoDB Search (`mongot` needs a replica set) |
| Q-29 follow-up: do curator scopes need "outputs of Workflow X"? | accounts.md, Open points | open | Q-75 |

## 9. Operations and setup

| Item | Source | State | Depends on |
|---|---|---|---|
| Q-5: deployment model. Options: one Compose stack as the reference; Helm later; local mode | open-questions Q-5 | open | — |
| RG real import, and its speed | *brief*; Q-80 (l); [carry-over CO-5](carry-over/carry-over-matrix.md) | not started at full size | MongoDBAPI for the loader (§11); Q-10 |
| The RG store on the server instead of v1, later; v1 is not replaced yet | Q-80 (l) | not started | RG real import; FR-VERSION-8; Q-5 |
| Deprecate v1 once v2 covers it; merge or close v1 branches then | *brief*; [statement "On search"](sources/johannes-intent-2026-10-20.md#on-search-the-v1-branch-check-and-skills-same-day-verbatim) | not started | v2 covers v1 (FR-VERSION-8, RG on the server, Q-10) |
| Split `server/src/dmw/kernel/config.py` (722 lines, over the 500-line rule) | *brief*; AGENTS.md | not started | — |
| D-2a: configuration with one owner per setting. Each setting is configured at its owner's level and nowhere else; each component declares the settings it accepts. Plus a check of the skills, to find why split settings kept appearing and to stop it | [statement](sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim); audit D-2a | decided, not built (next wave) | — |
| Q-27: measures for NFR-1 (usability), NFR-2 (FAIR), NFR-8 (cost), NFR-9 (scale), NFR-10 (memory); v2's acceptance scenarios and sign-off | open-questions Q-27; requirements §10 | open: users and corpus size answered; MVP sign-off by Johannes and Patrick 2026-10-21 | question 3 below |
| NFR-11: architecture rules enforced in CI | requirements §7 | partial: the connector's provider-boundary check exists; no general module-boundary check found | — |
| NFR-17: every reused HisQu component pinned, with a carry-over row | requirements §7 | partial: GTA pinned; Embedding pinned in waiting tools; CO-4 and CO-5 "to be replaced" | §11 |

## 10. Research and publication

| Item | Source | State | Depends on |
|---|---|---|---|
| Publish the repositories publicly | *brief* | not started | licences; a privacy check of history; owners' consent (question 5) |
| ESWC and ISWC papers | *brief* | not started | question 4 |
| Release the DMW process vocabulary on Zenodo with a DOI, like FCO: reserve the DOI, write it into the `.ttl`, publish together with the website PR ([HisQu/hisqu.github.io#23](https://github.com/HisQu/hisqu.github.io/pull/23)); a shared HisQu Zenodo community with FCO if Daniel agrees | [statement](sources/johannes-intent-2026-10-20.md#daniel-motzs-core-ontology-on-zenodo-same-day-verbatim) | not started | the vocabulary's licence; who uploads |
| IMP-182: publish only bounded process-learning claims; research-grade skill evaluation (S-7) | [implications-for-dmw.md](research/implications-for-dmw.md); skills.md SK-7 | designed | S-3, S-7 |
| The annual-reports researcher: follow-up after the MVP 2 demo (structured figures, ESEF, IFRS) | mvp2/scope.md "Close"; Q-90, Q-91 | not started | Q-90, Q-91 |

## 11. Coordination with HisQu repos and teammates

| Item | Source | State | Depends on |
|---|---|---|---|
| Embedding: PRs on `dev` need the owners' review into `main`; a FAISS backend with a manifest | *brief*; [vector-search.md](components/vector-search.md) (package side built); CO-3 | partial: PRs open on `dev` | the Embedding owners |
| GTA: `dev` PRs need the owners' review into `main`; DMW pins GTA `dev` today | *brief*; ADR-0020; connector.md, As built | partial: PRs open on `dev` | the GTA owners |
| Ontology-Development: PRs for what `rg_ontology_processor` lacks (W2-8) | processes-build-plan W2-8; CO-4 | not started | MVP 1 sign-off |
| MongoDBAPI for the RG loader instead of `tools/rg`'s own; a written trade-off for Johannes (CO-5) | processes-build-plan W2-8; CO-5 | not started | — |
| MongoDBAPI `feature/regest_search` and PR #177 as the base for search | *brief*; v1-branches row 4 | decided, not built | PR #177's owner (PatrickStahl) and its commit author |
| Tell PR #177's owner how v2 uses it; v1-branches still calls Atlas Search a conflict | *brief*; v1-branches.md, Conflicts | not started | the D-16 revision (§4) |
| Tell `feature/dynamicUserOwnedAPIKey`'s author (PR #219) where per-user server keys stand: against FR-CONN-4 and ADR-0023; the key check is taken | *brief*; v1-branches row 5, Rests on a decision | waits on Johannes's decision on #219 (v1-branches row 5) | — |
| INCEpTION (#132): Q-80 (g) is decided "drop" | open-questions Q-80; v1-branches row 13 | decided: drop; v1-branches updated | tell SamuelGlowka when v1 is deprecated |
| v1 consider-later items: historians' wording ("Petentenvita"); CQ prompt wording from `refactor/prompt-library` | v1-branches.md, Take and Still open | wording built (RG seed calls each document a Petentenvita); "proposals" wording built; "evidence, never instructions; preserve uncertainty" open as issue #276 | — |
| Daniel's issue #115 and Nico's graph-view wish: feedback on the ABox view | abox-view.md; Q-87 | designed | ABox view (§6) |

---

## Dependencies that cross areas

- **Search decision vs. written specs.** MongoDB Search (§4) contradicts content.md D-16
  (SQLite FTS5), v1-branches row 4 and the "no Java, low memory" constraint C-2 (`mongot`
  runs on the JVM). It also needs MongoDB as a replica set, which unlocks the account
  transactions in §8. D-16 must be revised before it is built.
- **Server-side FAISS vs. local-first.** The decided server-side index (§4) changes
  ADR-0018 (proposed) and vector-search.md V-5, and settles part of Q-83 and Q-84. It needs
  Embedding's FAISS backend and manifest (§11) and frozen corpus versions (§1).
- **GTA as the hub.** Agent sessions (§2), lazy imports and `batch.*` (§3) and the
  orchestrator (§5) all go through GTA's owners (§11). The ADR-0020 review trigger (§3)
  should come first, since its numbers say whether the boundary is right.
- **The RG chain.** The RG real import (§9) needs MongoDBAPI (§11) and Q-10 (§1); RG on
  the server, Git mirroring (§1) and that import together are what deprecating v1 needs
  (§9); deprecation is when teammates' v1 branches get closed (§11).
- **W2-1 unblocks several areas.** Few-shot selection, source scopes and equivalence
  checks (§4), the remaining seed processes (§5), the ABox selector `few_shot_examples@2`
  (§6) and Q-84 all wait on it.
- **Skills and permissions.** J-2 (§8) waits on skills S-4 (§5); S-3's evaluations feed
  model scores (FR-CONN-6, §3) and research claims (§10).
- **Label lists** (§7) feed the review page's CU-4 (§6) and the seeding from v1 in Q-80 (c)
  (§5).
- **Q-27** (§9) blocks real-target testing (Q-79, §7), IRIs and FAIR details (Q-34, §1)
  and v2's acceptance.
- **Publication** (§10) needs Q-77's fixed namespace (§7) before exported data leaves the
  team, and public repos need the HisQu owners (§11).

## Answers and scope from Johannes (2026-10-20)

Verbatim in [johannes-intent-2026-10-20.md](sources/johannes-intent-2026-10-20.md#answers-for-the-roadmap-same-day-verbatim).

1. **Search:** use what the v1 branch implemented (MongoDBAPI `feature/regest_search`, PR #177). It uses MongoDB's `$search`, so self-hosted it runs `mongot`. Accepted. D-16 and constraint C-2 get revised accordingly; FAISS stays the vector index.
2. **v1 data (Q-10):** v2 starts fresh. v1's server data is backed up first (§9, server transition). Claude records example runs of the Workflows, using the existing data as reference, and writes a condensed course of three lectures that Johannes records as videos for people to follow along.
3. **The full app:** everything agreed at the start, plus:
   - **ResearchSpace:** full integration, including the backward direction (FR-DATA-5, K-8) and **source updates** (re-imports and changed sources flowing through review).
   - **Connected apps:** NRESE and the CQ Manager as connected applications, where their functions are not already ported.
   - **A general API:** everything the web app does is possible from a **CLI**, and from **Python, HTTPS, Rust and Lua** clients. The OpenAPI document is the contract; clients are generated from it, not hand-written.
4. **Papers:** Johannes handles venues and deadlines. Claude suggests topics that are new compared with existing data-modelling work, checked against related work before any novelty claim.
5. **Licensing:** DMW is DFG-funded. Claude researches which licences fit code, ontologies, data and docs.

| Item | Source | State | Depends on |
|---|---|---|---|
| Server transition: inventory, backup to Khaleesi, restore check, then cleanup from an approved list | *brief* | not started | who runs it (open); the privacy rule in AGENTS.md |
| Three-lecture course with follow-along material, recorded by Johannes. Written once the frontend is settled (the design review's follow-ups, the guided connector setup, the one German pass), with fresh screenshots; then the full app implementation follows | *brief*; [statement](sources/johannes-intent-2026-10-20.md#the-course-after-the-frontend-then-the-full-app-same-day-verbatim) | not started | RG project with example runs (lane B); bring-your-own-corpus; the settled frontend |
| CLI over the full API; generated clients for Python, Rust and Lua; HTTPS documented | *brief* | not started | API coverage of every web-app action |
| ResearchSpace integration including source updates | *brief*; FR-DATA-5; K-8; MVP 3: [scope](mvp3/scope.md), [build plan](mvp3/build-plan.md) | designed (partly); MVP 3 plan revised (round 2): DMW's own Git host with hosted workspaces and a source-control port, automatic source updates, impact report, the move to FCO 0.7.0 and RGO 0.5.0, instance data, release graphs, ResearchSpace on QLever, corrections as Workflow steps (M3-1 to M3-14) | ADR-0014; proposed ADR-0022; Q-113 to Q-129; R4, R5; the [ResearchSpace trial](research/researchspace-trial.md) |
| NRESE and CQ Manager as connected apps | *brief*; FR-MODEL-3; FR-DATA-4 | partial | Q-79; a CQ Manager export |
| Licensing for code, ontologies, data and docs (DFG) | *brief* | research running | the institution's rules; RG data rights |

## Questions for Johannes before the roadmap

1. **`mongot` and C-2.** MongoDB Search runs `mongot`, a separate JVM process, beside a
   replica-set MongoDB. Is that an accepted exception to "no Java, low memory" on the
   server, and how much memory may it take? Does a local install without it keep a simpler
   search?
2. **Q-10, v1 data.** Must v2 import v1's annotations, Threads and results, or does it
   start fresh with only the RG corpus re-imported? This decides the RG import and when v1
   can be deprecated.
3. **The finish line.** Which end-to-end scenarios must pass for the full app, with which
   targets for usability, cost and memory, and who signs them off (Q-27)?
4. **Papers.** Which venue and deadline (ESWC or ISWC), and which results must the papers
   show? That fixes what has to be built and measured first.
5. **Going public.** Which repositories go public, under which licence, and with or
   without their history? Do the RG data and teammates' code need consent first?
