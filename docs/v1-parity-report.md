# v1 parity and the plan to the full app

2026-10-21 morning. Evidence cut: `93a50885`. **A working prototype, not full v1 parity or a production replacement.** `mvp-1` is `3bb19510`; `mvp-2` is `3e0b2b9a`. Branch markers overlap development; they are not work-start timestamps. This answers [Johannes's request verbatim](sources/johannes-intent-2026-10-20.md#a-v1-parity-report-and-the-full-app-plan-for-the-morning-verbatim).

Read-only assessment of repository files and recorded tests. No server, database, user records or secrets inspected. “Built” means code or reviewed seed content exists; it does not mean Johannes accepted it. Later component notes and commits take precedence over stale statuses in [roadmap-inputs.md](roadmap-inputs.md).

## 1. Summary

Statuses compare the useful capability, including v1 branches, rather than identical screens. “Better” describes the design and recorded behaviour, not measured user satisfaction. Legacy citations are expanded in section 9.

| ID / area | v1 | v2 now | Status |
|---|---|---|---|
| P-01 Accounts and users | Register, verify, reset, refresh; username or email login; operator authorization [L-auth] | Better approval/roles/history; email login only; no session refresh or account import ([accounts](components/accounts.md), `d279adfc`, `bae63d16`) | partial |
| P-02 Projects | RG-centred ontology branches and collection scopes [L-branches] | Independent projects, corpora, memberships and curator scopes ([accounts](components/accounts.md), `2f8afb91`, `c41b2f20`) | better |
| P-03 Frontend and ontology viewer | Themes, hierarchy, relations, details and Turtle [L-view] | Carried and rewired; version picker, term search and proposals; structured ontology editing remains thin ([CO-1](carry-over/carry-over-matrix.md), AUD-57, `a76640c9`, `83a61477`) | same |
| P-04 Threads / chat | Stored chats; refactor Thread workspace and result history [L-chat] | Shared, live, version-bound Threads; Workflow graph, forks, human/tool/agent steps ([threads](components/threads.md), `24dfd09c`, `9bbd214f`) | better |
| P-05 NER annotation review | Editable spans and labels in the review dialog [L-ner] | Reviewed annotation outputs and exact quote validation; direct span correction still missing (AUD-56, [runbook](demo/mvp2/RUNBOOK.md), `d279adfc`) | partial |
| P-06 Merge dialog | Per-term add/merge/reject, field choices, ABox editing, publish [L-merge] | Three panes, keep/merge/drop, field/module choices, rename, marks, checks, download and release note; provisional; no external publish or split ([CU As built](components/curation-ui.md#as-built-2026-10-21), `a0c97082`, `d5540b52`, `c10055f5`) | partial |
| P-07 ABox / examples | Generated ABox Turtle beside TBox; refactor recorded results [L-abox] | Examples can be proposed and checked; explained statements/source view and graph tab remain designed ([ABox spec](components/abox-view.md), `a76640c9`) | partial |
| P-08 Corpus import / parser | RG XML→JSON→MongoDB; regex/WebAnno exports [L-corpus] | Versioned, configurable imports; RG, annual reports and generic text folders; parser remains an external converter ([content](components/content.md), `599a89f4`, `60af9ff0`, `f5d98530`) | better |
| P-09 Full-text / expert search | MongoDBAPI search branch, query syntax and annotation filters; not proof of server deployment [L-search] | Basic versioned corpus search; decided MongoDB Search replacement unbuilt ([D-16](components/content.md), [roadmap §4](roadmap-inputs.md#4-search-and-embeddings), `49987ae5`) | partial |
| P-10 Embeddings / FAISS | Abbreviation expansion, embedding and FAISS few-shot retrieval [L-vector] | Local reviewed tools, recorded hybrid rankings; latest library wiring not live-tested; shared corpus FAISS index absent ([V-2–V-8](components/vector-search.md), [parity evidence](demo/rg/v1-parity.md), `e16d5348`, `4ec3dfb6`, `52c53dfa`) | partial |
| P-11 Modelling pipeline | NER→OPA, plan, checks, review; refactor recipes [L-workflow] | Processes are editable versioned data; guideline, coverage, few-shot, plan, equivalence and assessment steps; latest additions provisional ([A1–E5](components/v1-workflow-as-processes.md), `c8e581e0`, `b1a900d1`, `52c53dfa`) | partial |
| P-12 GTA model routes | OpenAI, Gemini and KISSKI APIs through GTA [L-gta] | Pinned GTA sidecar, local keys, capability facts; Claude/Codex ACP; paid API routes verified with a fake provider, not owners' keys ([ADR-0020](adr/0020-llm-api-access-through-gta.md), `41b19cb1`, `cb91dfc1`) | partial |
| P-13 Batch runs | E2E CLI: ID lists/ranges, worker pool, JSON results [L-batch] | One child Thread per document, resume; starter only, single-process limits, real route budgets absent ([FR-WF-5 / AUD-59](roadmap-inputs.md#1-content-and-versioning), `99dc1afb`, `0987b290`) | partial |
| P-14 GitHub publishing | Branches, version bumps, commit messages and tags [L-github] | Local Git versions and release labels; external mirror/push round trip absent (FR-VERSION-8, [ADR-0003](adr/0003-built-in-versioning-and-collaboration.md), `d5540b52`) | missing |
| P-15 Checks / knowledge exchange | Refactor check/export ports; ResearchSpace links only [L-exchange] | Native checks, provenance, real QLever/NRESE forward-exchange proof; local ResearchSpace pages/search; no complete correction/login loop ([MVP 3](mvp3/build-plan.md), `e5f50823`, `c94e6ada`, `21bcc10e`) | partial |
| P-16 Deployment | Compose backend/frontend, nginx, server-mounted ontology/index files [L-deploy] | Local setup and hosting guidance; no verified v1-server cutover ([roadmap §9](roadmap-inputs.md#9-operations-and-setup), Q-5/Q-10, `f0a897c9`, `f6cfd7d8`) | missing |
| P-17 INCEpTION / haiu | External curation round trip and ontology RAG [L-workflow] | Own review and on-demand ontology lookup; span-editor gap remains ([Q-80 / D1](components/v1-workflow-as-processes.md), AUD-56) | dropped by design |

**Verdict, five lines:**

1. The collaborative, versioned modelling core goes beyond v1; the newest parity steps still need a live acceptance run ([parity evidence](demo/rg/v1-parity.md), `93a50885`).
2. The merge choices are largely rebuilt, provisionally; full publishing and ABox ergonomics are not ([CU](components/curation-ui.md), `d5540b52`).
3. The biggest daily-use regression is manual annotation correction; search and corpus-scale operation also lag (AUD-56, [roadmap §§1,4](roadmap-inputs.md)).
4. MVP 3 is partly built; source/workspace automation and audited ResearchSpace corrections are still the critical path ([M3 plan](mvp3/build-plan.md)).
5. Keep v1 until v2's parity gaps and server transition pass acceptance; Johannes explicitly said not to replace it yet ([Q-80(l) verbatim](sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim)).

## 2. Omitted by design

The workflow inventory has 36 rows: 12 keep, 15 condense, 9 drop. “Drop” there often means **outside the MVP example**, not permanently cancelled. E1 batch work has since landed in limited form. These distinctions follow [A1–E5 and its As built table](components/v1-workflow-as-processes.md), `99dc1afb` and [tonight's parity evidence](demo/rg/v1-parity.md).

| ID / old step | Reason and decision authority |
|---|---|
| O-01 B1 WebProtégé export / IRI rewriting; B3 marked ontology copy | Import modules once; version them in DMW; label lists reference terms directly. Inventory proposal, **not a specific Johannes approval**: Q-80(b) says he was unsure that export existed. [Inventory B1/B3](components/v1-workflow-as-processes.md), [Q-80 verbatim](sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim). |
| O-02 B6 retrieval-evaluation spreadsheets | Excluded from the shipped example as separate retrieval research. **Not confirmed by Johannes**: Q-80(e) asks what was meant and asks for robust correction. Do not call evaluation unwanted; AUD-58 requires it. [Inventory B6](components/v1-workflow-as-processes.md), [Q-80 verbatim](sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim), [audit decision](sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim). |
| O-03 C6 INCEpTION round trip | Johannes explicitly said “drop it”; use the annotation pipeline and frontend. This does **not** excuse the missing span editor (AUD-56). [Q-80(g) verbatim](sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim), [L-ner]. |
| O-04 D1 haiu / LightRAG | Too large for now; agent requests ontology slices as needed. Explicit temporary replacement. [Johannes verbatim](sources/johannes-intent-2026-10-20.md#on-replacing-haiu-with-an-ontology-lookup-skill-same-morning-verbatim), [inventory D1](components/v1-workflow-as-processes.md), [L-workflow]. |
| O-05 D11 separate post-merge ABox transformation | Write examples against final terms, or send them back; candidate resolution also rewrites references. An inventory/design choice, **no separate verbatim approval located**. [Inventory D11](components/v1-workflow-as-processes.md), [CU-6](components/curation-ui.md), `a0c97082`. |
| O-06 D15 GitHub publish as a mandatory pipeline step | A merge creates the version; mirroring follows the MVP. Deferred, not cancelled. [FR-VERSION-8](requirements.md), [ADR-0003](adr/0003-built-in-versioning-and-collaboration.md), [roadmap answer](sources/johannes-intent-2026-10-20.md#answers-for-the-roadmap-same-day-verbatim), [L-github]. |
| O-07 E1/E2 mass execution and extraction | Not in the first example; batches now exist, full instance extraction is M3-4, orchestration remains later. [Inventory](components/v1-workflow-as-processes.md), [M3 plan](mvp3/build-plan.md), `99dc1afb`; [Johannes requires full extraction](sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim). |
| O-08 Server-held model keys / central model calls | Keys and calls belong on each user's connector. Optional encrypted keychain remains planned. [ADR-0010](adr/0010-account-keychain-in-age-format.md), [audit decision D-1 verbatim](sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim), [v1 branch conflict](carry-over/v1-branches.md). |
| O-09 Automatic migration of old annotations and Threads | Start fresh; back up old DMW data first. User/account transition needs its own plan; no import implementation was verified. [Q-10 decision verbatim](sources/johannes-intent-2026-10-20.md#answers-for-the-roadmap-same-day-verbatim), [transition scope](sources/johannes-intent-2026-10-20.md#server-transition-scope-and-order-same-day-verbatim). |

## 3. Replaced

| ID | v1 → v2 | Why / evidence |
|---|---|---|
| R-01 | Hard-coded NER/OPA/refactor recipes → versioned prompts, tools, skills, steps and Workflows | Change the process through its own review, not a code release. [L-workflow], [ADR-0008](adr/0008-steps-and-workflows-as-pinned-definitions.md), [Johannes verbatim](sources/johannes-intent-2026-10-20.md#building-the-processes-inside-dmw-same-day-verbatim), `d279adfc`. |
| R-02 | RG-specific preparation → converters plus user-defined segment trees | Other corpora use the same core. [L-corpus], [FR-CORPUS-1 / IN-6](mvp2/ingestion.md), [corpus-agnostic intent](sources/johannes-intent-2026-10-20.md#on-corpus-agnosticism-before-testing-mvp-2-same-day-verbatim), `f5d98530`. |
| R-03 | Guideline-version distance / external retry loop → exact bindings, eligible examples, submission validation within the turn | Reproduce context; correct invalid quotes before accepting output. [L-workflow], [inventory C1/C5](components/v1-workflow-as-processes.md), [workflows W-8](components/workflows.md), `d279adfc`, `4ec3dfb6`. |
| R-04 | STRICT/SUGGEST as the main distinction → separate modelling and extraction modes | Johannes said the old prompts did not express the real difference. Optional plan versions survive; full extraction awaits M3-4. [Q-80(h) verbatim](sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim), [parity](demo/rg/v1-parity.md), `b1a900d1`. |
| R-05 | Per-entity merge modals → one review with term candidates, decisions and checks | Keep choices while reducing navigation. Raw scores can be inspected separately. [L-merge], [CU-1–CU-11](components/curation-ui.md), [merge requirement verbatim](sources/johannes-intent-2026-10-20.md#merge-view-parity-with-v1-same-day-verbatim), `d5540b52`. |
| R-06 | App-level provider clients / tables → pinned GTA sidecar and sourced capability facts | Reuse HisQu's component; keep keys local. GTA is reused, not discarded. [L-gta], [CO-2](carry-over/carry-over-matrix.md), [ADR-0020 acceptance](adr/0020-llm-api-access-through-gta.md), `41b19cb1`. |
| R-07 | Copied process definitions per corpus → pinned library plus role bindings | One governed process model, project-specific data. [ADR-0021](adr/0021-the-process-library-is-a-governed-data-model.md), [Johannes's audit decisions](sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim), `c41b2f20`, `6f9c74f3`. |
| R-08 | Old RG core → Daniel's pinned FCO 0.7.0 / FCX 0.1.4 / RGO 0.5.0 stack | Required ontology base, strictly at FCO 0.7.0 / RGO 0.5.0 for now; repin when Daniel tags. No bridge: the old core leaves through DMW's own change sets and old runs stay readable in the history ([phase 3](demo/rg/ontology-move-phase-3.md), Johannes 2026-10-21). [CO-7](carry-over/carry-over-matrix.md), [explicit decision](sources/johannes-intent-2026-10-20.md#the-ontology-base-for-the-rg-path-same-day-verbatim), `dbbfdb41`, `21f200e4`. |

## 4. Better and worse

**Better, with evidence.** Changes can include ontology, examples, questions and process definitions in one reviewed version. Conflicts identify dependent items. Process definitions have a semantic check graph and shared libraries. These are concrete improvements over the separate v1 pipelines and collections, not proof that modelling quality is higher ([L-workflow], [L-branches], [architecture §9](architecture.md#9-mvp-build-order), [process governance](components/process-governance.md), `7b519e0b`, `17a33ca8`, `c41b2f20`).

Version-bound sources, quoted evidence and recorded tool rankings make runs more inspectable. Accounts have an explicit approval workflow instead of a database edit. Real QLever/NRESE exchange was tested, rather than left at a port/mock contract ([L-auth], [L-exchange], [accounts](components/accounts.md), [knowledge data](components/knowledge-data.md), `bae63d16`, `e5f50823`).

**Worse or incomplete.** A v1 curator will miss direct span correction, the convenient ABox editor, GitHub publication and richer search. The new ABox explanation view is still a spec. Merge parity is provisional: label-list review, bulk actions, inbox sections, presence, requests and splitting are missing; matcher usage evidence is absent ([L-ner], [L-abox], [L-search], [L-github], AUD-56/57, [CU As built](components/curation-ui.md#as-built-2026-10-21), Q-130).

The agent cannot yet read an open change set fully; this weakens “Assess the result”. Binding reads can make saved runs non-portable. One tool proposes one item. Few-shot ranking has at most 20 candidates. Equivalence ranking uses the entry rather than the proposed terms because sub-Workflows take no inputs. These are known departures, not complete replacements ([RGC-5/31](demo/rg/campaign.md), [parity: Left](demo/rg/v1-parity.md#left), [ontology move findings](demo/rg/ontology-move-phase-2.md#5-findings), `52c53dfa`).

**Check results need particular caution:** AUD-06 records a pinned-module read using the Thread's bound version; AUD-11 checks the proposal without checking the combined merged result; AUD-12's contradiction rules cover only part of OWL RL. A displayed pass does not establish full consistency. These remain disclosed sign-off limits, not solved by the new merge layout ([sign-off runbook](demo/2026-10-21/RUNBOOK.md#known-limitations-for-the-sign-off), [audit](architecture-audit-2026-10-20.md), `0770e955`).

Annual-report modelling is not an accepted success: the recorded run made 177 annotations, then 138 disclosures with 200 shape violations; it was sent back. Model fit/evaluation, quota budgets, shared-participant routing, session lifecycle and a killable check worker remain work. Consumer-agent, multi-user and large-corpus readiness must not be inferred from passing unit tests ([MVP 2 runbook](demo/mvp2/RUNBOOK.md), [audit AUD-18–23/58/59 and D-7](architecture-audit-2026-10-20.md), [roadmap §§2,3,5,7](roadmap-inputs.md)).

| Measurement | What it establishes; limit |
|---|---|
| Full RG import: 72,070 entries, 37 min / 2,236 s; 14 ms per document with disk sync versus 1.6 ms without | Known import bottleneck. Pack-once writing remains proposed. No comparable v1 time was found. [RG setup measurements](demo/rg/README.md#set-up). |
| Source update: 626 added, 57,326 modified, 14,744 unchanged; 116 pages capped at 500 rows | Bounded review traversal, not a latency SLA. Baseline import + proposal + traversal took 1,098.32 s; sampled segment diffs were bounded. [M3-2 As built](components/content.md), `3d3ff606`. |
| Scoped tool input fixture: 3,000 units; cold 24 manifest + 24 body reads; warm 0 new reads; changed corpus 24 + 1 | Cache reduces transfer counts. Not a measured speedup ratio; defaults cap cache at 512 MiB and pages at 128 units / 4 MiB. [Source-input As built](components/processes.md), `f40de14a` commit validation. |
| Local ResearchSpace: about 1.245 GiB combined in the final lane-R sample; real opt-in acceptance 114.91 s | Small fictional setup only. Trial on roughly 74,000 mostly platform triples used about 1.3 GiB with QLever or 1.8 GiB with Blazegraph. No full-RG or long-lived-update memory claim. [M3 lane R](mvp3/build-plan.md), [RS-7](research/researchspace-trial.md), `65a61c4e`. |
| Fresh RG sample seed: 561 s; reported gate 1,066 server / 434 web / 253 connector tests passed | Replay works in the recorded disposable environment. Latest parity tool steps and live modelling run were **not run**. [Parity evidence](demo/rg/v1-parity.md#evidence), `48090409`, `93a50885`. |

v1 deployment files specify two restarting containers, a loopback backend, nginx API/auth proxying and host-mounted FAISS/ontology files. They do not establish the live server's current configuration, health, backups, data volume or users. This report verifies none of those. v2's local setup is not evidence of a completed production deployment ([L-deploy], [roadmap §9](roadmap-inputs.md#9-operations-and-setup)).

## 5. What is still missing for parity

Priority is this report's proposal: a usable daily workflow first, then scale and operations. Roadmap rows without IDs are quoted by their existing titles; no new scope is silently approved ([roadmap](roadmap-inputs.md)).

| Rank / ID | User need | Covering row / milestone |
|---|---|---|
| 1 / G-01 | Correct annotation spans and labels directly; inspect/edit ABox with evidence | AUD-56; FR-MODEL-7; “ABox view and explained examples”, Q-86/87; CU-4 and label lists. [Roadmap §§6–7](roadmap-inputs.md). |
| 2 / G-02 | Trust the complete modelling/merge loop, including the new tools and ontology | Morning approvals; CU acceptance; AUD-06/11/12; RGC-5/14/19/22; AUD-57/58; phase 3's remaining change sets (P3-CS-4 to P3-CS-7) and OMQ-7. [Sign-off limits](demo/2026-10-21/RUNBOOK.md#known-limitations-for-the-sign-off), [parity](demo/rg/v1-parity.md), [ontology move](demo/rg/ontology-move-phase-2.md). |
| 3 / G-03 | Find documents with phrases, operators, annotation filters and corpus similarity | “MongoDB Search”, “precomputed FAISS index”, “Search syntax and annotation-label filters”; revise D-16/V-5/ADR-0018 first. [Roadmap §4](roadmap-inputs.md#4-search-and-embeddings). |
| 4 / G-04 | Publish reviewed versions externally | FR-VERSION-8; M3-10 covers hosting and incoming mirrors, **not all GitHub publishing**. Tag/release publishing UX beyond mirroring: not planned yet as a separate milestone. [ADR-0022](adr/0022-hosted-workspaces-and-a-source-control-port.md), [roadmap §1](roadmap-inputs.md#1-content-and-versioning). |
| 5 / G-05 | Run a whole corpus reliably and resume within budgets | FR-WF-5, AUD-59, FR-DATA-1/2, Q-18/49/50; leases and paging across server processes. [Roadmap §§1,5](roadmap-inputs.md). |
| 6 / G-06 | Full instance extraction, checked export and corrections | M3-4/5/7/8/14; FR-DATA-5; connected NRESE/CQ Manager. [M3 plan](mvp3/build-plan.md), [roadmap §7](roadmap-inputs.md#7-knowledge-data-and-rdf). |
| 7 / G-07 | Use v2 on the shared server without losing v1 material or access | Q-5; “Server transition”; RG import; FR-VERSION-8. Account import/reset/invitation mapping has **no dedicated approved build milestone yet**. [Roadmap §9 and answers](roadmap-inputs.md), [Q-10 decision](sources/johannes-intent-2026-10-20.md#answers-for-the-roadmap-same-day-verbatim). |
| 8 / G-08 | Install and learn without a repository checkout | “Guided connector setup”, signed installers/background service, German pass, three-lecture course. [Roadmap §§3,6 and answers](roadmap-inputs.md). |

## 6. The plan to the full app

**Proposal, not an accepted roadmap.** The finish line is the original requirements plus Johannes's explicit additions. The batches below allocate the remaining roadmap areas, including later research features; they do not reopen already accepted ADRs. Course preparation follows the settled frontend; the server inventory/backup comes before cutover; external deletion remains a separately approved list ([full-app answer](sources/johannes-intent-2026-10-20.md#answers-for-the-roadmap-same-day-verbatim), [course order](sources/johannes-intent-2026-10-20.md#the-course-after-the-frontend-then-the-full-app-same-day-verbatim), [server authorization](sources/johannes-intent-2026-10-20.md#authorising-the-server-transition-same-day-verbatim)).

| Batch / dependency | Contents and exit condition | Roadmap coverage |
|---|---|---|
| F-00 First: acceptance and settled frontend | Morning approvals and recorded runs; CU decisions; urgent annotation/ABox fixes; guided connector journey including resumable login/profile import; English settles, then German pass. Historian can complete the main click path. | G-01/02/08; §§3,6; AUD-56; OB-3a; Q-85/86/98. |
| F-01 After frontend; operations planning alongside | Three concise follow-along lectures and fresh screenshots; Johannes records videos. Agree licensing options and Q-27 acceptance measures. Plan DMW-only server inventory, backup to Khaleesi and restore check; specify user import versus invitation/reset without accessing records here. | “Three-lecture course”, “Server transition”, Q-5/10/27; §10 licensing. |
| F-02 MVP 3, four lanes | **S:** M3-10 Git host/port → M3-11 hosted workspaces and M3-1 automatic source updates → M3-3 impact/carry-forward; M3-2 paging already built. **X:** finish M3-12 ontology move → M3-4 evidence-backed instance extraction → M3-5 releases/export guard. **R:** accept M3-6/13 local QLever/ResearchSpace stack, pages/forms/search already built provisionally. **K:** M3-7 corrections, M3-8 identity/login, M3-14 model edits; adapters follow R4/R5. Finish M3-9 round-trip with two connectors and a historian. | [Round-2 scope and milestones](mvp3/scope.md), [build plan](mvp3/build-plan.md); `3d3ff606`, `c94e6ada`, `21bcc10e`, `21f200e4`. Not complete merely because pages render. |
| F-03 Infrastructure before scale | Reconcile MongoDB Search/C-2 and server FAISS decisions; reuse MongoDBAPI and Embedding; pack corpus imports; real rate budgets, leases, paging, killable check workers and honest/complete check outcomes. Resolve pinned reads and merged-candidate checks; shared-participant routing; lifecycle supervisor; GTA review trigger/session decision, warm/delta sessions, lazy sidecar imports, bounded PC caches/local MCP facade. | §§1–4,7–9; AUD-06/11/12/18–23/59; NFR-9/10/11/17; W2-2/4/6; Q-52/59/83/84/96/102; CO-3/5. |
| F-04 Expert modelling and governed learning | Structured class/property/axiom editor; rule-based label lists and CU-4; remaining CU inbox/presence/requests/bulk/split; explained ABox/graph; refresh-as-Workflow; authoring-loop repairs, tool/skill browser editing, process governance metrics. Skills cookbook, scopes, switches, reflection, import/export, evaluation; personal skills permissions and cross-project copy. Orchestrated extraction and model-fit facts use measured results. | §§1,4–8; AUD-57/58; S-1–S-7; GW follow-ups; W2-5/7/8; FR-DATA-1/2; FR-CONN-6; W-12; J-2; RGC rows. |
| F-05 Connected apps and complete API | NRESE as connected check/reasoning app, CQ Manager connection beyond one-time import; shared/scoped identity. Audit API coverage of every web action; generate Python/Rust/Lua clients from OpenAPI, provide full CLI and HTTPS examples. Contract tests cover an entire modelling/export/correction journey outside the browser. | §§2,3,7,8 and “CLI …”, “NRESE and CQ Manager as connected apps”; FR-ACCESS-2; FR-MODEL-3/5; FR-DATA-4/7. Depends on F-02 contracts and app owners. |
| F-06 Production and transition | Signed installers/background connector; optional encrypted keychain; account password/reset/session/throttling/transaction gaps; Git mirroring and publication; server backup/restore rehearsal, fresh RG import, account transition, parallel smoke test, explicit v1 deprecation. Public release needs licences, history/privacy review, owners' consent; process vocabulary website/Zenodo release. | §§1,3,8–11; FR-VERSION-8; FR-CONN-4; Q-5/10; D-2a; NFR-11/17. Depends on F-02/03 and user acceptance, not just container startup. |
| F-07 Remaining full-app / research features | Linked multi-view workspace and multitasking; non-sequence Workflows; redaction/read-position follow-ups; FactGrid export; larger-ontology loading; corpus-format/OCR/table/PDF evidence work, annual-report figures/ESEF/IFRS; research-grade skill evaluation and bounded paper claims; optional T3/OpenCode runtimes/MCP Skills extension. Track upstream GTA/Embedding/Ontology-Development reviews and retire conflicting v1 branches with owners. | Remaining rows in §§1–11; FR-UI-2/3; FR-DATA-6; Q-47/66/74/90/91/92; S-7/8; §11 coordination. Optional runtimes and paper research need separate acceptance scope. |

F-03 and bounded parts of F-04/05 can overlap after contracts settle. F-06 planning starts in F-01; cutover waits for usable parity. F-07 can run as an independent research lane. All batch priorities and groupings are this report's proposal based on [roadmap dependencies](roadmap-inputs.md#dependencies-that-cross-areas).

## 7. How long

### Calibration against the last two days

At `93a50885`, `git log --since=2026-10-19T00:00:00+02:00 --until=2026-10-21T04:00:00+02:00` contains **362 commits**: 127 on the 19th, 222 on the 20th and 13 on the 21st. `mvp-1..93a50885` contains **57** (22 through `mvp-2`, 35 afterwards), of which 16 use `feat` and four use `fix`. That is a reproducible change count, **not 57 features or a person-hour log**. Commit subjects also use older nonstandard prefixes.

Counted by delivered work, the two-day tree contains **seven architecture milestones M0–M6**, **four MVP-2 implementation lanes A–D plus rehearsal evidence**, and **ten later packages**: approval hardening (`bae63d16`), real exchange (`e5f50823`), batch (`99dc1afb`), governance/library (`17a33ca8`, `c41b2f20`), term alignment (`5d7e1b34`), scoped cache (`f40de14a`), source diff (`3d3ff606`), local ResearchSpace (`c94e6ada`), merge UI (`d5540b52`), and ontology/parity library work (`21f200e4`–`93a50885`). Package count is an explicit grouping, not a claim that all are accepted. [Architecture §9](architecture.md#9-mvp-build-order), [MVP-2 plan](mvp2/build-plan.md), [demo evidence](demo/mvp2/RUNBOOK.md), [parity evidence](demo/rg/v1-parity.md).

| Original estimate | Actual evidence | Calibration |
|---|---|---|
| Processes-as-data minimal slice: “in one day” | Main core/process/connector commits on 19 October; substantial safety, governance and authoring corrections continued on the 20th. | Initial implementation fit; “finished and accepted” would have been optimistic. [Plan](components/processes-build-plan.md), `d279adfc`, `17a33ca8`, [audit](architecture-audit-2026-10-20.md). |
| MVP 2: 66 listed task-hours = 8.25 eight-hour person-days; 1–2 days with 4–5 implementers | Design `d7b71c76` 19 Oct 14:29; converter `36976616` 15:28; authoring `aa0ee3d8` 16:02; broader wiring 20:42; smoke report `a9fed217` 20 Oct 08:37, about 18 hours after design. Rehearsal criteria and model quality still have limits. | Build estimates ran high for local coding; elapsed delivery fits the lower end of the 1–2-day forecast. No measured effort ratio: concurrent work and prior infrastructure helped. [Plan](mvp2/build-plan.md), [runbook](demo/mvp2/RUNBOOK.md). |
| MVP 3 round 2: 31.5 person-days, 9–10 working days / four lanes | M3-2 (1 planned day) and lane R (4.5) are already built, lane R provisionally. M3-12 partly delivered. Roughly 26 nominal days remain before credit for partial ontology work. | Keep external integration/review allowance; discount repeatable local implementation only. A rendering/search trial is not the correction loop. [Plan and As built](mvp3/build-plan.md), `3d3ff606`, `c94e6ada`, `65a61c4e`, `21f200e4`. |

**Applied rule:** estimate repeatable local implementation at roughly 0.7–1.0 of comparable plan effort; reserve 1.0–1.5 for new integration, acceptance and operations. These are forecasting assumptions, not measured agent productivity. The ranges below already include that adjustment and integration allowance. They do not promise another two-day sprint can finish the whole roadmap.

### Remaining estimate from this evidence cut

One person-day means eight hours of focused engineering/review work in one lane. Four helper lanes need a lead for contracts, integration and review; assume about three effective concurrent lanes overall. Calendar column means working days after dependencies, with four available helpers; rows overlap and must not simply be summed. F-00/F-01 estimates and F-03 onward are this report's new estimates from the scope above; F-02 is calibrated from the [31.5-day plan](mvp3/build-plan.md).

| Batch | Person-days remaining | Calendar working days |
|---|---:|---:|
| F-00 Frontend, approvals, acceptance | 4–7 | 2–4 |
| F-01 Course, measures, licence/transition planning | 4–7 | 2–4, after frontend; excludes video recording time |
| F-02 Finish MVP 3 | 18–30 | 6–10; research answers can add waiting |
| F-03 Search, scale, runtime reliability | 15–25 | 5–9 |
| F-04 Expert editing, review, skills and evaluation | 20–35 | 7–12 |
| F-05 Connected apps, CLI and generated clients | 15–25 | 5–9 |
| F-06 Production transition and release | 10–18 | 4–7 |
| F-07 Remaining full-app/research scope | 12–24 | 4–8, partly independent |
| **Total** | **98–171** | **About 33–57 working days at three effective lanes, before external waiting** |

**Planning range: 9–16 calendar weeks to the full agreed app**, assuming five working days per week, four helpers, daily owner decisions and roughly two to four additional weeks for external/review delay. A usable MVP-3 demo is nearer **one to two working weeks of build time**, plus the frontend/course order and R4/R5 waiting. With only one implementer, the arithmetic is roughly **20–35 working weeks** before external delays. These are scope estimates, not commitments.

What could move the range ([MVP-3 risks](mvp3/scope.md#risks), [roadmap dependencies](roadmap-inputs.md#dependencies-that-cross-areas), [Johannes's MVP-3 decisions](sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim)):

- **Johannes's review time:** unaccepted defaults, tool approvals and historian evaluation are on the critical path. Delayed answers extend calendar time without adding the same amount of coding.
- **Daniel's tag and modelling decisions:** build against `d084bada` now; repinning, OMQ-7 and example alignment can create rework. The tag need not block local mechanics.
- **DHI publication:** local MVP-3 demonstration can proceed; public RG text/release policy cannot be presumed cleared.
- **R4/R5:** shared login and provenance-safe write-back may change adapters and contracts. Provisional fictional stand-ins do not satisfy production acceptance.
- **The server:** capacity, MongoDB replica-set/search support, backup/restore and routing are unverified here. New limits can alter F-03/F-06.
- **Full-app finish line:** Q-27 lacks complete quality/cost/memory thresholds. Unbounded ontology editing, OCR, reasoning or publication work needs a separate estimate once scoped.

## 8. Decisions waiting for Johannes

One docket; references give options rather than silently selecting them. The [open-question file](open-questions.md) remains authoritative except where later verbatim decisions explicitly supersede its status.

- **D-01 Deployment/quality:** Q-5, Q-27, Q-34, Q-100. Set production model, acceptance targets and namespace details. Q-10 is still labelled open but “start fresh, back up first” is already [decided](sources/johannes-intent-2026-10-20.md#answers-for-the-roadmap-same-day-verbatim); only account-transition details need a new decision.
- **D-02 Workflow/permissions:** Q-18, Q-49, Q-52, Q-59, Q-66, Q-71, Q-75, Q-76, Q-78, Q-81, Q-82, Q-96, Q-97, Q-98. These cover vetting, subjects, protocol/pairing, read position, definitions, acceptance/publishing/withdrawal, tool trials, route defaults, workspace inputs and library access. [Questions](open-questions.md).
- **D-03 Search/review/examples:** Q-83, Q-84, Q-85, Q-86, Q-87, Q-88; Q-80(b/d/e) and remaining label/merge details. Server-side search/index direction is [already decided](sources/johannes-intent-2026-10-20.md#answers-for-the-roadmap-same-day-verbatim); reconcile specs instead of asking again. Q-85's visible marks are built provisionally; CU still awaits acceptance. [CU](components/curation-ui.md), [Q-80 answers](sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim).
- **D-04 Remaining domain/platform questions:** Q-90, Q-91, Q-92, Q-102, Q-111, Q-112. IFRS/figures/PDF positioning, personal Gemini ACP, DMW's own model governance, and extraction gaps. Q-9's shared identity mechanism and Q-117 now depend on R4; Q-60 still lacks the host-offer log event. [Questions](open-questions.md), [threads As built](components/threads.md), [R4](research/tasks/2026-10-20-R4-sso-for-a-self-hosted-research-platform.md).
- **D-05 Ontology:** OMQ-7 (vacancy/state versus event, prospective vacancy, provision mandate, petition, death/resignation); the build-out runs' `rgx:` proposals (open this round; nothing deviating from RGO 0.5.0 merges) and phase 3's remaining change sets. Also confirm the recorded provisional OMQ-1/8 choices and Daniel's reference-example alignment. [Move](demo/rg/ontology-move.md), [phase 2 §§4,6](demo/rg/ontology-move-phase-2.md).
- **D-06 MVP-3 design:** accept/amend/reject [ADR-0022](adr/0022-hosted-workspaces-and-a-source-control-port.md). Q-122 primary source; Q-123 workspace visibility; Q-124 update host; Q-125 Git deployment; Q-126 exported text; Q-127 stand-ins before research; Q-128 token proxy/upstream fix; Q-129 editable types. R4/R5 stand-ins are proposed, not verified completed work; lane-R's proxy and fictional Person/Dataset forms are built provisionally. [M3 As built](mvp3/build-plan.md), [R5](research/tasks/2026-10-20-R5-provenance-first-write-back-from-editing-layers.md).
- **D-07 Review splitting:** Q-130, no split / move selected units / partial merge. Current proposal: send back for the MVP, closed-unit split later; partial merge conflicts with atomic change sets. [Question](open-questions.md#q-130--splitting-a-change-set-during-review).
- **D-08 Provisional acceptance:** CU; latest few-shot/coverage/equivalence/plan/assessment versions; Q-69 selector defaults; Q-98 library access; batch starter-only control; `creator_curates` default. Do not bundle them into a claim of signed-off full parity. [CU](components/curation-ui.md), [parity](demo/rg/v1-parity.md), [vector search](components/vector-search.md), [accounts](components/accounts.md), [roadmap FR-WF-5](roadmap-inputs.md).
- **D-09 Morning tool approvals, at the PC terminal:** modelling reaches `expand_abbreviations`, latest `match_term_candidates`, scoped `embed_units`, `vector_query`, scoped `lexical_match`, `merge_rankings`; separately `check_trigger_coverage`; ontology/guideline runs need `render_annotation_guideline` and `read_pinned_ontology_files`. Inspect/approve each version when prompted, then record live runs. Owner approval was not bypassed. [Exact instructions](demo/rg/README.md#morning-approvals).
- **D-10 Full-app planning:** accept/reorder F-00–F-07, decide user-import/reset policy, licence/publication scope and course sign-off. Existing ADRs accepted in `133d04bd` and later decisions should **not** be presented as still proposed just because roadmap rows are stale. [Verbatim audit decisions](sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim), [roadmap answers](sources/johannes-intent-2026-10-20.md#answers-for-the-roadmap-same-day-verbatim).

## 9. Legacy evidence key

Files establish implementation or branch intent, not live-server use. The refactor is identified separately from v1's main app. No legacy file was changed.

[L-auth]: ../../legacy/dmw/datamodel-workflow/src/datamodel_workflow/auth.py
[L-branches]: ../../legacy/dmw/datamodel-workflow/src/datamodel_workflow/branch_storage.py
[L-view]: ../../legacy/dmw/datamodel-workflow/frontend/src/components/ontology/viewer/OntologyViewer.tsx
[L-chat]: ../../legacy/dmw/datamodel-workflow-refactor/frontend/src/discussions/ThreadWorkspace.tsx
[L-ner]: ../../legacy/dmw/datamodel-workflow/frontend/src/components/ner/AnnotationReviewDialog.tsx
[L-merge]: ../../legacy/dmw/datamodel-workflow/frontend/src/components/ontology/review/OntologyMergeEntityCard.tsx
[L-abox]: ../../legacy/dmw/datamodel-workflow-refactor/frontend/src/components/ontology/OntologyReviewDialog.tsx
[L-corpus]: ../../legacy/corpus/RG_data/src/rgdata/read_rg_xml.py
[L-search]: ../../legacy/deps/MongoDBAPI/src/MongoDBAPI/RG_raw.py
[L-vector]: ../../legacy/pipelines/NER/src/ner/scripts/example_retrieval.py
[L-workflow]: components/v1-workflow-as-processes.md
[L-gta]: ../../legacy/deps/GTA/README.md
[L-batch]: ../../legacy/dmw/datamodel-workflow/src/datamodel_workflow/e2e_batch_runner.py
[L-github]: ../../legacy/dmw/datamodel-workflow/src/datamodel_workflow/github_io.py
[L-exchange]: ../../legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/export/researchspace.py
[L-deploy]: ../../legacy/dmw/datamodel-workflow/docker-compose.yml

| Key | Exact evidence |
|---|---|
| L-auth / branches | `legacy/dmw/datamodel-workflow/src/datamodel_workflow/auth.py`; `legacy/dmw/datamodel-workflow/src/datamodel_workflow/branch_storage.py`; `legacy/deps/MongoDBAPI/src/MongoDBAPI/collection_scopes.py`. |
| L-view / chat | `legacy/dmw/datamodel-workflow/frontend/src/components/ontology/viewer/OntologyViewer.tsx`; `legacy/deps/MongoDBAPI/src/MongoDBAPI/thread_manager.py`; `legacy/dmw/datamodel-workflow-refactor/frontend/src/discussions/ThreadWorkspace.tsx`. |
| L-ner / merge / ABox | `legacy/dmw/datamodel-workflow/frontend/src/components/ner/AnnotationReviewDialog.tsx` and `AnnotationTextEditor.tsx`; `legacy/dmw/datamodel-workflow/frontend/src/components/ontology/review/OntologyMergeEntityCard.tsx`; `legacy/dmw/datamodel-workflow/src/datamodel_workflow/ontology_merge_review.py`; `legacy/dmw/datamodel-workflow-refactor/frontend/src/components/ontology/OntologyReviewDialog.tsx`. |
| L-corpus | `legacy/corpus/RG_data/src/rgdata/read_rg_xml.py`; `legacy/corpus/RG_data/scripts/json_to_mongo.py`; `legacy/corpus/RG-parser/scripts/rg_annotations_to_webanno_tsv.py`. |
| L-search | `legacy/deps/MongoDBAPI/src/MongoDBAPI/RG_raw.py` at **`origin/feature/regest_search`**, read with `git show`; `count_regests_by_fulltext` / `get_regests_by_fulltext` use `$search`. Syntax/filter/frontend evidence: [v1 branch audit row 4](carry-over/v1-branches.md). The local working branch has different contents. |
| L-vector / workflow | `legacy/pipelines/NER/src/ner/scripts/example_retrieval.py`; `legacy/deps/Embedding/src/embedding/embed_eval.py`; `legacy/pipelines/OPA/src/opa/create_prompt.py`; full file-level map in [A1–E5](components/v1-workflow-as-processes.md). |
| L-gta / batch / GitHub | `legacy/deps/GTA/README.md`; `legacy/dmw/datamodel-workflow/src/datamodel_workflow/e2e_batch_runner.py`; `legacy/dmw/datamodel-workflow/src/datamodel_workflow/github_io.py`. |
| L-exchange / deploy | `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/export/researchspace.py`; `legacy/dmw/datamodel-workflow/docker-compose.yml`, `Dockerfile.backend`, `Dockerfile.frontend`, `frontend/nginx.conf`. |
