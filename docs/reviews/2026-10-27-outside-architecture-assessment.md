# Outside architecture assessment: checked findings and owner decisions

Filed 27 October 2026. Owner: Johannes; follow-up coordination: DMW orchestrator.
This is a review record, not an accepted architecture change or a build order.
No product code, dependency, deployment or demo changes are authorized by this filing.

Johannes's instruction is recorded in `docs/sources/johannes-intent-2026-10-26.md:856`
(the section is dated 27 October): take the outside assessment with a grain of salt,
file its findings and elevate decisions, without bothering the demo now.

## Scope and evidence

The superseding component synthesis governs this review. Its five notes were read;
the earlier reuse/effort report is background. Their original locations are in the
[pointer README](README.md). Source abbreviations below are stable file-and-line
locators in those external originals:

| Key | Original source |
|---|---|
| S | `reports/DMW component architecture assessment.md` |
| N1 | `research_notes/DMW component architecture assessment/01_ontology_alignment.md` |
| N2 | `research_notes/DMW component architecture assessment/02_extraction_assessment.md` |
| N3 | `research_notes/DMW component architecture assessment/03_runtime_platform.md` |
| N4 | `research_notes/DMW component architecture assessment/04_fair_release.md` |
| N5 | `research_notes/DMW component architecture assessment/05_reconciliation.md` |
| SUB | `.local/ux-review/subtraction/synthesis.md`, outside v2 |

The outside inspection used `b8cd1cb3`, with some later reads at `e6d6c47f`.
This review checked v2 at `8cb1c7a0c5fa48561027de94331554d125a98abf`.
Local `origin/v2` resolves to `760e0102fa75614a50fd5c47bfa76a528da7e6b1`;
no fetch was performed. Between that ref and the checked HEAD, changes are research/
intent documents and the live-ACP verification helper, not application code.
Other agents' uncommitted research files were left alone.
Before commit, HEAD had advanced to `25d925ed` through source/research docs commits;
a path comparison found no changes to the inspected application code, seeds, tools
or cited requirements/component/carry-over/process records.

Batch 8 was inspected as a separate committed comparison at
`wt/integrate-8`, `8103f90c2fe0cd1395944159a540e6cdab9fc549`.
It is not treated as landed. Its changed application paths concern types, library
pins, reviews, accounts and presentation. The comparison changes MCP tools/registry,
but not `api/mcp/endpoint.py`; it changes neither the two API loop implementations
nor `data/checks` or `data/knowledge`. Thus batch 8 does not retire the principal
transport, import, reasoning or release findings here. This is a path/diff check,
not a review or acceptance of batch 8.

Checks here are static reads and targeted searches. No new web research, upstream
qualification, model call, corpus experiment, test suite, database access, container
or server was used. File locators below are relative to v2 and refer to the checked
HEAD. A documented mechanism is not proof of runtime correctness or scientific
accuracy. An absent dependency in the inspected manifests does not prove that an
external service has never been used elsewhere.

Repeated claims across the notes are consolidated into one finding. Explicitly
rejected inherited claims are included where mistaking them for current findings
would change a decision. Optional products without an observed missing job remain
in the decision docket, rather than becoming a second landscape survey.

## Findings register

Status means: **confirmed** by the inspected tree; **stale since fixed** for an old
defect whose correction is evidenced; **partly** where only part of the claim is
supported; **disputed** where the claim conflicts with evidence or scope; **not
checkable** where static repository evidence cannot establish it.

“Within existing authority” applies to the proposed next step, not to unrestricted
implementation. **Yes** means retain/report/inventory within existing contracts or
route an already directed consolidation. **No** means Johannes or a scientific,
rights, institutional or upstream owner must choose first. Nothing here starts a
builder before the demo. SUB IDs are overlaps, not duplicate work orders; “none”
means that synthesis has no matching item. “Related” marks a shared principle only.

| ID | Claim (one line) | Source note and locator | Current-tree check, status and evidence | Owner module or person | Within existing authority | Proposed next step | SUB overlap |
|---|---|---|---|---|---|---|---|
| OA-01 | Model creation, source assessment, queryability and FAIR remain required outcomes. | N1:15; N5:9; S:1 | **confirmed** — `docs/requirements.md:140` (OWL/shapes/CQs), `:216` (data checks), `:260` (whole-process FAIR), `:273` (exact linkage). The clarified uncertainty/community outcome is owner intent, not completion evidence. | Johannes + scientific project owner | yes | Preserve these outcomes in all comparisons; map remaining policy gaps in NS-1. | none |
| OA-02 | DMW already reuses substantial RDF, Git and UI foundations. | N1:28; N3:26; N5:60 | **confirmed** — `server/pyproject.toml:14` declares pygit2/PyMongo/Oxigraph/pySHACL/RDFLib/reasonable; `frontend/package.json:30` declares existing UI libraries; lock versions remain 7.6.0/0.5.12/0.40.1/0.4.4 for RDFLib/Oxigraph/pySHACL/reasonable. | B content; D checks/data; web | yes | Retain owners; count no fresh savings for adopting libraries already used. | related B1–B9 |
| OA-03 | Existing ontology screens are not demonstrated equivalent to arbitrary expert OWL editing. | N1:25,61 | **partly** — `frontend/src/features/ontology/term/` and `proposals/` provide term/review surfaces; FR-MODEL-6 at `docs/requirements.md:145` still asks for frontend editing. No expert round-trip was executed; screen breadth alone cannot prove inadequacy. | B ontology + web; Johannes | no | D-01: choose the advanced editing boundary before deleting or expanding screens. | related B7 |
| OA-04 | Current RG top-level pins are FCO 0.8.0, FCX 0.3.0 and RGO 0.6.0. | N1:17; N5:16 | **confirmed** — `server/seed/rg/items/artifacts/upstream-ontology-modules.json:3` and `:6` identify versions and commit `946e76d4`; entries retain source/stored hashes and licences. N5's older versions describe CO-7's historical record, not current artifacts. | B seed/import owner; Daniel Motz upstream | yes | Use the artifact manifest for NS-2; flag the older CO-7 wording without rewriting history. | none |
| OA-05 | Top-level pins do not establish a transitive import closure. | N1:26,110; N4:39 | **confirmed** — manifest `server/seed/rg/items/artifacts/upstream-ontology-modules.json:3` explicitly leaves PROV-O/Web Annotation/HiCO imports unpinned; `docs/components/content.md:291` intentionally forbids import fetching. This is a declared boundary, not an accidental loader defect. | B model/imports; D check scope; scientific owner | no | Inventory under NS-2; D-02 chooses effective scope and acquisition policy before loader changes. | none |
| OA-06 | Embedded logical checking is an RL subset, not full OWL consistency. | N1:30,124; N3:54 | **confirmed** — `server/src/dmw/data/checks/consistency.py:174` names the subset and `:177` says a pass is no proof of consistency; `:179` separately names unsatisfiable-class patterns. Eight false-head rules are not full RL coverage. | D check engine; ontology owner | yes | Keep honest result names; inventory required unsupported constructs for D-03. | none |
| OA-07 | A Core-only SHACL replacement cannot be assumed to preserve existing checks. | N1:29,64 | **confirmed** — `docs/components/check-engines.md:26` selects pySHACL/Oxigraph; `:28` retains fallback; `:90` records predominantly SHACL-SPARQL shapes. These recorded engine comparisons were not rerun. | D checks | yes | Retain the existing seam; require equivalent declared shape behavior before substitution. | related B1 |
| OA-08 | Running a CQ without an expected answer establishes execution, not answer correctness. | N1:31,125 | **confirmed** — `server/src/dmw/data/checks/competency_questions.py:91` and `:144` return a “Ran” result without comparison; `:95` compares an actual expected boolean. | D CQs; domain CQ author | yes | NS-2 distinguishes query-present, expected-answer and domain-reviewed coverage. | none |
| OA-09 | RG's migrated model still lacks demonstrated replacement CQ/shape coverage. | N1:47; N5:64 | **confirmed** — `docs/demo/rg/ontology-move-phase-3.md:68` retires old queries/shapes; `:69` leaves reference review next. All six files in `server/seed/rg/rg-derived/items/competency-questions/` have null query/expected result and `query-pending` (e.g. `which-source-stated-academic-qualifications-birth-impediment.json:3,8`). `docs/demo/mvp3/README.md:228` says no reviewed RG shapes. This says nothing about private/live project edits. | B RG seed; Daniel/domain reviewers; D coverage | yes | Inventory those six CQs and actual shapes; do not describe a vacuous shape pass as domain coverage. | none |
| OA-10 | Alignment search and mapping records already exist; semantic equivalence remains a curator judgment. | N1:27,40; N4:111 | **confirmed** — `server/src/dmw/content/term_alignment/alignments.py:3` separates evidence/definitions from judgment; `:24` permits four SKOS mapping predicates. | B alignment; domain/ontology curators | yes | Preserve weaker/no-match decisions and source-trigger evidence in D-04/D-10. | none |
| OA-11 | CRM/NFDI alignment intentions are not completed formal alignments or upstream acceptance. | N1:18; N4:109 | **confirmed** — `server/seed/rg/rg-derived/items/ontology-modules/upstream-fco.ttl:228` marks E53 alignment planned; `server/seed/rg/rg-derived/items/ontology-modules/upstream-rgo-core.ttl:37,47` calls formal alignments future work. Some existing SKOS mappings do not settle every term. | Daniel + RG domain/ontology owners; receiving maintainers | no | D-10 selects target versions, mapping strength and receiving process. | none |
| OA-12 | sssom-py interchange is a proposed adapter, not an installed mapping publication path. | N1:65; N4:81 | **confirmed** — `server/pyproject.toml:6` and tool manifests contain no sssom dependency; current owner is `server/src/dmw/content/term_alignment/alignments.py:24,67`. Targeted source search found no SSSOM adapter. This is a bounded absence finding, not a global deployment audit. | B mapping + D release | no | D-04: choose recipient-compatible exchange and preserve companion evidence. | none |
| OA-13 | A Protégé/ROBOT boundary would reduce custom work while preserving DMW contracts. | N1:61–63,122–124 | **not checkable** — current versioned-item contract is `docs/components/content.md:287`; FR-MODEL-6 is `docs/requirements.md:145`. Neither proves lossless editor/import/reasoner integration or net deletion. No proposed round-trip was run. | B ontology/imports; D diagnostics; Johannes | no | D-01/D-02/D-03 permit only a bounded fixture after the missing job is chosen. | none |
| OA-14 | Existing converters reuse parsing libraries and preserve corpus-specific work. | N2:17–20 | **confirmed** — `tools/text-corpus/dmw_text_corpus/reading/pdf.py:9,20` uses pdfminer/page offsets; `tools/text-corpus/dmw_text_corpus/reading/markup.py:1` documents retained/lost markup; `tools/text-corpus/dmw_text_corpus/reading/text.py:33` normalizes NFC. `tools/annual-reports/dmw_ar/conversion.py:117,121` records converter/library identity; `tools/rg/dmw_rg/conversion.py:82` counts domain segments. | B converter tools | yes | Retain working converters; identify a hard-PDF failure before D-06. | none |
| OA-15 | Quote anchoring checks occurrence in a pinned source, not support for its interpretation. | N2:21,89 | **confirmed** — `server/src/dmw/threads/services/output_checks/span_anchoring.py:26` checks source/scope and `:48` finds the quote; it does not evaluate entailment, polarity or omitted context. | C admission; domain assessors | yes | Keep this check separate from source-faithfulness assessment in NS-3. | none |
| OA-16 | Extraction curation already retains proposed/accepted decisions and lineage safeguards. | N2:24; N4:29 | **confirmed** — `server/src/dmw/data/knowledge/services/extractions.py:88` records PROPOSED; `:154` checks stale lineage before accept; `:171` constructs the decision; `:248` selects accepted heads. Static evidence does not certify all races. | D curation; authorized curator | yes | Reuse this ledger; adapters must preserve its IDs, decisions and reasons. | related C2 |
| OA-17 | Recorded extraction statements do not require the richer ABox explanation basis fields. | N2:26 | **confirmed** — `server/src/dmw/data/knowledge/domain/facts.py:70` requires triples/evidence/note; `server/src/dmw/threads/domain/turn_entries.py:264` defines the submission statement. `docs/components/abox-view.md:124,126` describes basis/premises in the richer explanation contract. | C output contract; D facts; B examples; web | no | D-07 chooses required uncertainty/derivation representation before a schema expansion. | none |
| OA-18 | End-to-end uncertainty and alternative-reading coverage remains unproven. | N5:18,74; S:9 | **not checkable** — the assessment explicitly withholds this claim. `server/src/dmw/data/knowledge/graphs/provenance.py:76` separates generation kinds; `server/src/dmw/data/knowledge/domain/facts.py:70` lacks a mandatory interpretation lifecycle. Domain triples may encode distinctions, so missing typed fields do not prove impossibility. | Scientific owner + B/C/D/web | no | D-07 defines publishable cases; NS-3 tests the complete trace. | none |
| OA-19 | Part assembly proves unit coverage, not complete claim coverage or entity reconciliation. | N2:25 | **confirmed** — `server/src/dmw/threads/extraction_planning/assembly.py:1` declares deterministic union without entity matching; `:77` computes missing units. | C extraction planning; domain assessment | yes | Retain explicit partial status; NS-3 separately inventories claims and identity alternatives. | none |
| OA-20 | INCEpTION improvement and a thin, lossless adapter remain hypotheses. | N2:62,94,136; N5:105 | **not checkable** — `server/src/dmw/threads/services/output_checks/span_anchoring.py:1` uses code points; N2:94 reports upstream UTF-16 offsets and short history. No installed adapter or comparative user trial is evidenced by current manifests. Upstream behavior remains dated note evidence. | B/C annotation interaction; domain reviewers; Johannes | no | D-05: prove a gap first; stop on lost anchors/history/alternatives; retain DMW decision authority. | none |
| OA-21 | Docling fidelity and maintenance benefits remain unmeasured. | N2:61,70,119 | **not checkable** — the current PDF seam is `tools/text-corpus/dmw_text_corpus/reading/pdf.py:16`; annual reports use `tools/annual-reports/dmw_ar/conversion.py:71`. Neither establishes a Docling result, exact weights licence or effort benefit. | B converter; corpus owner | no | D-06: one identical-PDF comparison only for observed failures; separate code/model qualification. | none |
| OA-22 | Releases already emit DCAT metadata, acceptance provenance and deterministic RDF packages. | N4:31; S:51 | **confirmed** — `server/src/dmw/data/knowledge/graphs/packages.py:79` builds metadata, `:91` DCAT Dataset, `:122` acceptance activity; `:155` canonical N-Quads. This is implementation evidence, not a newly rerun byte-stability test. | D release | yes | Extend the existing frozen release boundary; do not replace it with a second metadata authority. | related B1 |
| OA-23 | Release checking uses one newest merged model and refuses incomplete/failed checks. | N1:33; N4:32 | **confirmed** — `server/src/dmw/data/knowledge/services/release_checks.py:4` specifies the newest model; `:23` reports cannot-run rather than pass; `server/src/dmw/data/knowledge/services/exports.py:66` refuses unchecked publication. | D release + B check sources | no | D-03/D-07 record scope; D-08 decides if new releases need an explicitly older model selector. | B1 (publication checks; partial overlap) |
| OA-24 | Git alone can rebuild all extraction, curation and release facts. | N3:19; N4:17 (rejected inherited claim) | **disputed** — `docs/components/knowledge-data.md:30` locates extraction decisions in mutable records; `:234,247` makes recorded facts the authority and Oxigraph the query copy. Git contains content versions, not the complete mutable decision ledger. | D records + operations/backup owner | yes | State both backup authorities; verify independent export/restore only in a separately selected slice. | none |
| OA-25 | Prepared w3id redirects establish operational external persistent identifiers. | N4:34,51 (claim explicitly qualified) | **partly** — resolver/layout work exists, but `docs/components/identifiers.md:164` says registration is prepared, not opened. Static local docs cannot establish today's remote registration; none was looked up. | Johannes namespace steward; D identifiers | no | D-09: confirm external status and long-term target/steward before claiming operational PIDs. | none |
| OA-26 | Release context contains full source text, so public distributions need a rights profile. | N4:41; S:53 | **confirmed** — `server/src/dmw/data/knowledge/graphs/release_graphs.py:8` documents full document/segment text; `:74` emits it. `server/src/dmw/data/knowledge/graphs/packages.py:140` includes named source/model context. This is a capability/policy gap, not evidence of a leak or lack of RG permission. | D distributions; corpus rights steward | no | D-09 defines per-source/public/protected profiles, allowed quotations and separate digests. | none |
| OA-27 | An RO-Crate release envelope is not yet an evidenced DMW export adapter. | N4:82,94 | **confirmed** — `server/src/dmw/data/knowledge/graphs/packages.py:140,155` emits existing RDF packages; `server/pyproject.toml:6` has no ro-crate dependency; targeted server/tool search found no crate adapter. Research vocabulary documents are not an implementation. | D release; recipient repository | no | D-08 chooses a released profile; preserve RDF digest separately from crate/archive digest. | none |
| OA-28 | Deposit, discovery, preservation and receiving-community inclusion remain unverified. | N4:51,98,135 (withheld claim) | **not checkable** — `server/src/dmw/data/knowledge/services/exports.py:55` records target graph receipts, not a repository preservation agreement or community acceptance. `docs/components/identifiers.md:164` records unfinished registration. No remote deposit/maintainer investigation was authorized. | Institutional repository/steward; receiving community | no | D-08/D-10 name destination, submission and acknowledgement separately. | none |
| OA-29 | Connector and server API routes currently have two tool-loop implementations. | N3:30,70; S:57 | **confirmed** — `connector/src/routes/apiKey/apiTurnRoute.ts:111` owns `toolLoop`; `server/src/dmw/threads/server_keys/turns.py:245` calls GTA `completion.tool_loop`. `docs/adr/0023-server-side-api-key-routes.md:148` explicitly records the transition. | GTA shared owner + connector; C attempt/history | yes | D-12 records already supported convergence; a selected parity slice must precede duplicate deletion. | B5 (delivery owner; related, not the same loop) |
| OA-30 | GTA is publicly installable from a qualified pinned FOSS release. | N3:43,99 | **not checkable** — `docs/distribution.md:148` still describes pinned git+ssh access and a public licensed release as remaining work. Local MIT descriptions and existing reuse do not verify external access or exact release licensing. No new 404 test was made. | Johannes/HisQu GTA release owner | no | D-11 separates public distribution qualification from loop consolidation. | none |
| OA-31 | DMW still owns duplicated provider clients that predate GTA reuse. | N5:91,116 (historical distinction) | **stale since fixed** — `docs/carry-over/carry-over-matrix.md:14` records removal; `connector/src/gta/` is now the boundary and `connector/src/routes/apiKey/apiTurnRoute.ts:111` is loop orchestration, not a replacement provider implementation. The remaining OA-29 seam must not be counted twice. | GTA + connector | yes | Record the achieved reuse; do not budget removal of the old clients again. | related B5 |
| OA-32 | Python MCP manually implements protocol mechanics while the TS client uses its SDK. | N3:32,71 | **confirmed** — `server/src/dmw/api/mcp/endpoint.py:125` parses JSON-RPC, `:165` initializes, `:183,190` dispatches and `:340` envelopes replies; `connector/src/mcp/dmwToolClient.ts:2,31` uses official SDK transport. Batch 8 does not change the endpoint. | API MCP transport; C/B/D domain handlers | no | D-13: qualify official Python SDK at the transport seam, retaining all domain controls. | A4 (rate-window ownership must survive migration) |
| OA-33 | HTTP responses retain hand decoders beside existing schema generation. | N3:35,72 | **confirmed** — `frontend/src/api/accountAdministrationApi.ts:56` hand-decodes accounts; `frontend/scripts/generate-live-validators.mjs:19` compiles existing Ajv live-message validators. Generated static types are not runtime validation. | Web API contracts | yes | D-14: propose one generated HTTP family using existing generation before adding a new stack. | B6 (exact-item fetch/decoders; partial overlap) |
| OA-34 | Custom credentials remain; external OAuth connections do not establish OIDC login. | N3:36,75 | **confirmed** — `server/src/dmw/accounts/services/password_resets.py:27`, `server/src/dmw/accounts/services/sessions.py:111` and `server/src/dmw/accounts/adapters/argon2_password_hasher.py:25` own account lifecycle; `server/src/dmw/accounts/external_connections/oauth.py:1` owns external connection OAuth. No login-provider parity is demonstrated. | A accounts; institutional IAM owner | no | D-15 defers replacement until an existing IAM option and actor-history contract are chosen. | A3, B9 (related account mechanics only) |
| OA-35 | Replacing MongoDB is substantive because the persistence port exposes Mongo operations. | N3:28,73 | **confirmed** — `server/src/dmw/kernel/persistence/documents.py:10` declares Mongo query/update language; `server/src/dmw/kernel/persistence/mongo.py:246,256` implements update/find-and-update. A new driver alone does not translate those contracts. | Kernel persistence + A/B/C/D repositories | no | D-11 chooses licence policy first; migration needs fictional-record restore, conflict/order and search parity. | none |
| OA-36 | SQLite light search is a competing application-state database. | N3:19,34 (rejected inherited claim) | **disputed** — `server/src/dmw/content/search/sqlite_corpus_search.py:1` identifies corpus FTS; `:170` refuses fuzzy search. `server/src/dmw/kernel/persistence/mongo.py:330` still opens application persistence. Search alternatives are not two authorities for curation records. | B search; kernel persistence | yes | Correct the comparison; choose search by required fuzzy/phrase/ranking semantics, without claiming Mongo removal. | none |
| OA-37 | MongoDB prevents an unqualified strict-OSI/all-FOSS stack claim. | N3:86; S:61 | **partly** — current dependency is established by `server/pyproject.toml:15` and `README.md:91`. SSPL/non-OSI classification comes from N3's cited licence evidence, not this tree or a fresh legal audit. Free-to-run server and permissive driver claims do not settle it. | Johannes licence policy; distribution owner | no | D-11 explicitly chooses strict OSI versus a disclosed SSPL dependency; do not launch SQL migration for the demo. | none |
| OA-38 | Packaging still blocks a claim of publicly repeatable all-FOSS distribution. | N5:141; S:63 | **confirmed** — `connector/package.json:4,6` says private/UNLICENSED; `versions.toml:69` identifies a private ResearchSpace build; `docs/distribution.md:148` records GTA access work. This does not prove the underlying upstream projects proprietary or internal use unauthorized. | Johannes; connector/GTA/ResearchSpace release owners | no | D-11 distinguishes code licence, public artifact access, weights, services and data rights. | none |
| OA-39 | Older local-only provider requirements forbid the already directed server-as-host route. | N2:36 versus N3:42; S:63 | **partly** — `docs/requirements.md:200` still says local-only, but `docs/sources/johannes-intent-2026-10-21.md:27,289` explicitly revises/supports server-as-host. `docs/adr/0023-server-side-api-key-routes.md:3` remains proposed/provisional. A blanket prohibition is contradicted; formal document reconciliation remains. | Johannes; C provider routes; A key authority | no | D-12 asks for formal ADR/requirement reconciliation, without reopening the already stated direction. | related B5, C1 |
| OA-40 | Process-local background tasks are not a durable queue; this alone does not warrant a new engine. | N3:33,76–78 | **confirmed** — `server/src/dmw/kernel/background_tasks.py:18,23` holds asyncio tasks in memory; `server/src/dmw/threads/batches/services/scheduler.py:1` separately uses persisted conditional batch transitions. No measured restart gap or net deletion selects DBOS/Prefect/BPM. | C batch scheduler; kernel task lifecycle | yes | Retain current owners; consider a durable mechanism only after one named unattended-job failure. | related D2, E |
| OA-41 | Possible provider contact is modeled, but exactly-once paid effects are not established. | N3:113,124–125 | **partly** — `connector/src/journal/turnJournal.ts:25,94,99` records none/possible/confirmed; this read does not exercise crash/retry behavior or prove the whole stack has no hidden retry. A queue's recovery guarantee would not settle provider effects. | Connector journal; GTA; C attempts/payer | yes | D-12 parity includes ambiguous contact, cancellation, partial tools and duplicate delivery with a fake provider. | B5, C4 (related delivery/cancellation) |
| OA-42 | Prepared demonstration and tests do not establish general scientific accuracy. | N5:64; N2:28,48 | **confirmed** — `docs/demo/mvp3/README.md:6,12` records prepared state and quote-normalization limits; `:254` labels a shape fallback. Recorded successes remain useful evidence for their stated cases, not independent corpus-quality measurement. | Demo owner; scientific evaluation owner | yes | Keep demo scope honest; put comparative assessment in NS-3 after the demo. | related D5 |
| OA-43 | Documented duplication and late sequencing caused avoidable rework. | N5:65,160; S:73 | **confirmed** — `docs/carry-over/v1-retrospective.md:40,43,54,63,66` records churn, replaced UI, duplicate paths, late stories and late boundaries; `docs/process-retro-2026-10-20.md:18,19,22,24` records shared-index/reuse/acceptance failures. These are documentary findings, not an allocation of working hours or proof each defect remains live. | Johannes + orchestrator; named module owners | yes | Consolidate with SUB and reuse the existing owner/sequence rules; add no new framework or per-finding builder. | D3, D4, D6, E |
| OA-44 | A one-month equivalent delivery or total waste verdict follows from the reports. | N5:50,66,169; S:73 | **not checkable** — `docs/carry-over/v1-retrospective.md:34` is chronology, not a labor ledger; `docs/requirements.md:140,260` retains work excluded by ready-ontology pilots. The supplied evidence contains no comparable labor allocation or equivalent-output trial. | Johannes; project/funding owner | yes | State the limits plainly; measure future active work against NS-1/NS-3 rather than reconstructing hours from commits. | related E |
| OA-45 | A fixed-schema product pivot is equivalent if model creation, deep assessment or FAIR can be dropped. | N5:32,44,46; S:68–71 | **disputed** — `docs/requirements.md:140,146,260,273` retains those outcomes. The superseding synthesis itself rejects this inherited inference; faster reduced scope cannot price equivalent delivery. | Johannes + scientific owner | yes | Keep whole-product pivots out of this docket unless Johannes explicitly changes outcomes. | none |
| OA-46 | Guideline/trigger behaviors were reimplemented and still warrant an ownership decision. | N5:116 | **confirmed** — `docs/carry-over/carry-over-matrix.md:16` records CO-4; `server/seed/processes/items/tools/check_trigger_coverage.mjs:56` still implements trigger coverage and `server/seed/processes/items/tools/render_annotation_guideline.mjs:1` remains. This confirms custom behavior exists, not measured upstream parity or a license-qualified replacement. | B item tools; HisQu Ontology-Development owner | no | D-16 reconciles approved reuse and actual contracts before replacing tools or counting savings. | related B7; E (reuse/sequence) |

## Decisions for Johannes

All decisions below are **pending**, except the already expressed direction explicitly
noted in D-12. Recommendations are review input. They do not amend requirements,
accept an ADR, authorize external submission or add work to the demo. Budgeted trials
are decision experiments, not delivery promises.

| ID / findings | Options | Assessment recommendation | Review recommendation | What choosing it would change / acceptance boundary |
|---|---|---|---|---|
| D-01 Expert editing / OA-03,13 | Keep frontend authoring scope; add external file editing for experts; adopt a collaborative authoring platform. | Add Protégé Desktop round-trip; retain ordinary DMW UI. Use bounded ROBOT jobs for suitable import/profile work. | Prefer the existing non-JVM surface for ordinary work. Consider external Protégé only for named advanced axioms. Explicitly reconcile FR-MODEL-6 before dropping frontend scope. | A specialist JVM exception to the native preference; model edits enter one reviewed change set against a pinned base. Prove restriction/blank-node axiom/annotation preservation, unrelated-triple stability and base-drift conflict handling. No second model history. |
| D-02 Imports / OA-04,05,13 | Keep explicit partial loaded scope; acquire/pin required transitive imports offline; add controlled ROBOT module extraction. | Pin effective dependency closure; no silent online fetching; ROBOT where needed. | Inventory first. Let the ontology owner distinguish required, intentionally omitted and reference-only dependencies. Choose a bounded job only if supplied complete files are insufficient. | Changes the effective checked model and manifests, potentially check results and dependency licences. Following `owl:imports` transitively is a policy change to D-8, not a hidden bug fix. Missing required local imports must report incomplete/cannot-run; record extraction method and seed signature. |
| D-03 Logical coverage / OA-06–09,23 | Retain declared RL subset; add a profile-qualified stronger checker through existing CheckEngine/NRESE seam; require full OWL checking for selected releases. | Retain native foundations; evaluate stronger reasoning only for required constructs; ROBOT/default ELK is not universal DL certification. | Use NS-2 to name the unsupported obligation before choosing an engine. Keep the non-JVM checker first; audit exact reasoner/plugins if a JVM job is justified. | Changes which contradictions can be detected, execution cost and diagnostics. Full OWL consistency beyond RL needs profile/closure identity and an unsupported-case fixture. It cannot establish source truth or decide which inferences may be published. |
| D-04 Mapping interchange / OA-10–12 | Keep native RDF/SKOS exchange; add pinned sssom-py TSV boundary; migrate canonical mapping representation. | Add sssom-py exchange, with companion evidence when needed. | Prefer a TSV adapter only when a named recipient consumes it; retain canonical DMW alignment/review records. | Replaces mapping-format mechanics, not semantic judgment. Preserve source/target versions, strength, justification, reviewer and source-trigger links. Round-trip closeMatch and no-match/rejected history; never upgrade to equivalence. Pin format/tool versions; JSON/RDF maturity is dated upstream evidence in N4:81. |
| D-05 Annotation / OA-17–20 | Retain current interaction; simple non-JVM doccano for a simple labeling gap; one INCEpTION evaluation for proven layered comparison/adjudication need. | INCEpTION is strongest new candidate; conditional, despite JVM cost. | Name an observed researcher bottleneck first. No trial or UI deletion solely to adopt the package. At most two focused days if chosen. | May replace generic annotation controls. DMW retains model review, proposal IDs, acceptance and history. Stop on lost Unicode/repeated-span anchors, model identity, rejected/corrected suggestions, alternatives or reasons; no automatic adoption at budget expiry. |
| D-06 PDFs / OA-14,21 | Retain converters; compare Docling on hard PDFs; scholarly-paper-specific GROBID only for that corpus. | Keep existing converters; evaluate Docling for layout/table/OCR gaps. | Require one observed failure and compare identical originals with unchanged downstream model/prompt/review. | Changes one reader/layout backend, not RG grammar or corpus identity. Preserve structured output, hashes/configuration, page/span maps and conversion findings. Qualify code and downloaded model licences separately; stop on worse meaning-changing loss or unverifiable anchors. |
| D-07 Uncertainty / OA-15–19,23 | Use current domain triples with explicit policy; add required interpretation/uncertainty fields/statuses; limit public visibility while retaining authorized audit. | Publish inspectable uncertainty/alternative readings; distinguish source claims, interpretation, proposal, approved and derived assertions. | Agree concrete ambiguous examples and visibility with domain owners first. Inventory existing representations before adding schema or services. | Changes storage contracts, UI, queries and release profiles. Preserve unresolved disagreement, attribution, polarity, time, identity alternatives and derivation premises where relevant. Curator approval remains a methodological decision; repeated AI agreement is not independent adjudication. |
| D-08 Release envelope/deposit / OA-22–24,27,28 | Existing RDF packages only; add RO-Crate around frozen releases; operate a new repository platform. Also choose whether a new release may select an older model. | Add optional ro-crate-py; use an existing institutional repository for deposit/discovery/PIDs/preservation. | Prefer a recipient-agreed released crate profile around current artifacts. Select repository/steward and rights profile before a packaging trial. Decide older-model selection separately from packaging. | Adds linked model/shapes/CQs/mappings/check/run metadata and deposit receipts; preserves original RDF bytes and separate archive digests. Does not transfer assertion approval to a repository, certify reruns or establish community inclusion. Institution owns retention, embargo, withdrawal and PID policy. |
| D-09 Redirects/rights / OA-25,26 | Internal resolution only for now; complete stewarded redirects; public metadata plus controlled evidence; rights-cleared public full-context distribution. | Complete w3id registration; split rights-aware public/restricted distributions. | Verify registration status when chosen, then name target/steward. Have the corpus rights owner specify text/quote permissions per distribution; do not infer absent permission from this register. | Changes what is publicly resolvable/downloadable. Preserve restricted-source identifiers/access conditions, separate profiles/digests and old release bytes. RG-specific permission does not automatically govern other corpora; no observed leak is alleged. |
| D-10 Mapping governance / OA-10,11,28 | Local reviewed mapping publication; submission to named receiving maintainers; universal upper-ontology mandate. | Choose community-relevant targets with domain experts; no universal BFO/DOLCE/CRM imposition. | Prefer one RG/FCO/RGO mapping with Daniel, a domain reader and an ontology engineer; name receiving maintainers and exact targets. | Changes scientific commitments and review/submission responsibility. Review a counterexample, granularity, identity and temporal assumptions; allow unmatched/weaker mappings. Published, submitted and upstream-accepted require separate evidence. DMW cannot grant acceptance by another community. |
| D-11 Licence/distribution / OA-30,35–38 | Disclose MongoDB SSPL/private artifacts and qualify claims; choose strict OSI and plan PostgreSQL migration; resolve public packaging independently. | PostgreSQL for a strict-OSI target; defer migration from the scientific slice. Qualify GTA, connector and private fork distribution. | Make the policy explicit before choosing migration. No all-FOSS claim for the current unqualified assembly; no SQL migration for the demo. Public availability and licence are separate questions. | Changes deployability, maintenance and potentially persistence/search contracts. Preserve actor history, ordered/conditional writes, source/model pins and restores with fictional data. SQLite light search does not remove MongoDB. Dated upstream licence evidence is not a completed transitive legal audit. |
| D-12 GTA/placement / OA-29,31,39,41 | Finish GTA loop convergence; retain temporary duplication with a stated expiry; replace shared GTA through a new shared-owner decision. | Converge on GTA; preserve local authority/journal/payer/MCP scope. Do not choose Strands merely from this report. | Follow Johannes's existing convergence direction (`docs/sources/johannes-intent-2026-10-21.md:214`); queue one parity slice after the demo. Seek formal ADR-0023/requirement reconciliation, not fresh permission for the direction already stated. | Deletes connector loop mechanics only after fake-provider parity on tool errors, bounded rounds, partial tools, cancel, usage/history and ambiguous paid contact. Preserve ACP native-agent capabilities and host consent. Server-as-host is supported by newer intent; ADR remains provisional. |
| D-13 MCP / OA-32,41 | Retain manual endpoint; use official Python MCP SDK for transport; replace domain handlers too. | Adopt SDK at transport seam, retain scoped domain controls. | Prefer the SDK seam after a bounded protocol/security parity check; keep handlers and registry owned by DMW. Exact supported release selection is still required. | Deletes JSON-RPC framing/negotiation/envelopes. Must retain origin/token/body/result limits, active-turn permissions, reference recording, structured errors and SUB A4's bounded rate ownership. Initialization/notifications/bad params/disconnects must interoperate. |
| D-14 HTTP contracts / OA-33 | Extend existing Ajv generation; adopt another single generated client/validator stack; retain handwritten decoders. | Existing generation first, one HTTP family; Orval is an alternative. | Prefer a small existing-schema slice through the web API owner, consolidated with SUB B6 rather than a new per-decoder project. | Removes equivalent manual fields after deliberate wrong-type/missing-field rejection, while retaining session/problem/upload/cancellation behavior and real view-model transformations. No second runtime validator for the same job. |
| D-15 Identity/jobs / OA-34,40 | Keep current owners; use institutional OIDC if available; self-host IAM; adopt one durable engine for a proven gap. | Defer database/IAM/BPM/queue migration from the scientific scenario; prefer existing institutional identity. | Defer. Name the actual credential or unattended-recovery burden before choosing any platform. Do not add IAM and a scheduler to the same trial. | Could remove commodity credential/recovery or dispatch code. Must preserve historical actors, curator authority, revocation semantics, attempt/contact uncertainty and domain review waits. A workflow engine is not exactly-once provider execution or scientific acceptance. |
| D-16 Shared tool reuse / OA-46 | Keep custom behavior with an explicit reason; import the shared ontology processor through reviewed Python tools; consolidate only proven equivalent mechanics. | Reconcile actual current ownership before booking CO-4 savings. | Route to B/shared component owner; inspect the existing approved carry-over decision and one parity fixture, without another broad review. | Could delete duplicate guideline/trigger implementation. Requires the upstream contract, pin/licence and corpus-neutral parameters; package existence does not prove equivalent behavior or authorize an unreviewed move. |

### Decisions DMW cannot make alone

The assessment leaves **corpus policy, upper-ontology commitments, permitted
inference, adjudication and release authority** to responsible owners (N1:134;
N2:135; N4:140–143; N5:164). Johannes can assign responsibilities and accept DMW
architecture; that does not let an agent choose historical interpretation, rights,
institutional stewardship or an upstream community's acceptance process.

NS-1 must name, rather than invent: corpus/languages/scripts and access policy;
research questions and scope; relevant ontology/community owners; who may interpret,
adjudicate, accept mappings and release; which inferences are permitted; treatment of
uncertainty/disagreement; acceptable error budget; rights/licensing steward; destination
and correction/appeal process. Existing role machinery implements authority after
those choices; it does not supply their scientific legitimacy.

## Finite next steps proposed for selection

These are selectable artifacts after the demo, not four automatically commissioned
projects. NS-3 needs the policy answers in NS-1 and the scope facts in NS-2. NS-4 can
be a short docket within NS-1. Stop at an unanswered authority question; do not fill
it with a new default or widen the experiment to another product.

| ID | Artifact / accountable owner | Budget and output | What it would change | Stop conditions |
|---|---|---|---|---|
| NS-1 | Requirement-to-scenario and authority ledger / orchestrator + Johannes + scientific owner | One planning session. Map approved FR/NFR IDs and clarified outcomes to one scenario, supplied assets, permitted manual equivalents, observable evidence, decision owner and unresolved authority. Include separate check names for anchoring, SHACL, logical coverage, CQ expected answers, source fidelity and mapping adequacy. | Settles what counts as equivalent delivery, assigns policy decisions and exposes real requirement gaps before implementation. It can retire redundant scope negotiations; it cannot silently shrink the scientific finish line. | Stop when each scenario row has an owner and acceptance evidence, or list unresolved rows for Johannes. No new requirement, inference policy, merge/release default or extra architecture layer is accepted by this ledger. |
| NS-2 | Imports and CQ-coverage inventory / B ontology/import owner + D checks + domain CQ reviewer | At most one focused day. List exact loaded files/hashes/ontology versions, transitive dependencies, required versus intentionally omitted imports, reference-only graphs, licences, inference/profile/engine coverage, and each migrated CQ's query/expected answer/fixture/reviewer status. Separate the six pending RG questions and missing reviewed shapes from the working engine. | Lets D-02/D-03 choose a bounded scope/fix, and identifies the smallest scientifically meaningful CQ/shape recovery. Prevents complete-closure or CQ-coverage claims from a partial/vacuous check. | Finish at a finite manifest and coverage table with explicit gaps. Stop before acquisition/reasoner implementation if dependency/profile policy or reviewer authority is missing. No automatic remote fetching or general reasoner development. |
| NS-3 | One same-corpus scenario / scientific owner with two independent domain readers; one selected component owner | First agree a fixed run window and error budget in NS-1. Use 12–20 rights-cleared documents/pages from one chosen corpus slice, with difficult cases and an incomplete identified model. One baseline and at most one changed component; record active integration/curator actions/time, failures and supplied assets. Conditional adapter caps: one day for expert editor or mapping/package round-trip; at most two days for annotation. | Determines whether one integration preserves the scientific outcome and removes work or improves assessability. Produces a feasibility/regression result, not corpus-wide accuracy or a historical labor estimate. | Stop immediately on silent version substitution, changed accepted polarity/attribution, false identity merge, lost rejection/alternative history, missing required imports reported as complete, unsafe rights distribution or a second canonical authority. Stop on budget expiry or decisive incompatibility; record retain/defer/reject. No second product contest or simultaneous parser/prompt/model/UI changes. |
| NS-4 | Release-profile/PID/destination docket / D release + rights steward + institutional repository owner | One session, preferably in NS-1. Name public/protected distributions, allowed text/quotes, redirect status/steward, recipient profile, deposit/PID responsibility and submission/acknowledgement states. | Enables a rights-safe D-08/D-09 packaging decision using existing release builders and an existing repository. Distinguishes query delivery from preservation and upstream acceptance. | Stop before public full-context export or submission if rights, release authority or receiving process is unresolved. Do not operate a new repository to avoid an institutional decision. |

NS-3's single journey must contain all of the following, using fictional/rights-cleared
evidence and explicit manual steps where allowed:

1. Start with the identified incomplete model. A missing distinction in a passage
   causes a reviewed model/CQ/shape revision, with a rejected alternative recorded.
2. Include negation/conditional or attributed claims, temporal qualification,
   repeated quotes and uncertain identity. Two domain readers independently assess
   a held-out subset before suggestions; retain disagreement and reasons, including
   unresolved alternatives. AI assistance does not count as independent domain review.
3. Submit a structurally valid but misleading proposal and reject/qualify it despite
   its SHACL pass. Separately exercise a shape violation and a profile-relevant
   logical contradiction, with honest supported/incomplete results and CQ expectations.
4. Change one source qualifier and separately change a relation's meaning without
   changing its label. Old reviews remain historical and cannot approve changed
   meaning. Require reassessment or conservative invalidation; retain old context.
5. If an annotation/editor adapter is the one changed component, round-trip exact
   IDs, bases, Unicode/code-point offsets, repeated spans, model versions and
   rejected/corrected decisions. If conversion is selected, use identical originals
   and measure missing/reordered text, tables/footnotes and source navigation.
6. Review one relevant mapping with a counterexample and versioned targets. Query
   accepted versus proposed/derived assertions separately. Produce a rights-filtered
   package linked to model/mapping/check/evidence identities; preserve old bytes.
   An external correction becomes a proposal, decision and new release. Record the
   intended community handoff; no upload is called upstream acceptance.

Each check retains its own result. Do not combine structural conformance, source
faithfulness, mapping adequacy and curator effort into a single “passed” score.
The tiny sample can expose decisive failures and guide a component choice; it cannot
certify language-wide quality or settle all FAIR obligations.

## Why has it taken so long?

The evidence supports criticism of **documented duplication and sequencing failures**.
Provider logic was ported before reuse was settled; some of that was corrected by
adopting GTA (OA-31), while the remaining tool-loop duplication is concrete (OA-29).
CO-4 still records custom guideline/trigger behavior (OA-46). The v1 retrospective
records duplicate preparation/run paths, contracts and dependency boundaries settled
late, and UI construction before accepted user stories. The process register records
shared-index mistakes and proposed decisions built before acceptance. Today's SUB
adds specific current waste/duplicate-owner candidates and calls for one declared
batch after integrate-8, rather than a builder for every finding.

Those are grounds to improve ownership, reuse and ordering. They are not measured
person-days. The v1 September/October retrospective and v2 requirements agreed on
19 October describe different episodes. Commit dates, line counts, test counts and
number of agent threads do not allocate the reported month between model/method
work, implementation, rework, waiting and coordination. The supplied material has no
labor ledger or equivalent-outcome comparison capable of a one-month verdict.

The evidence also supports a real remaining scientific/integration burden: deciding
appropriate model distinctions from sources; checking quotations in context; retaining
uncertainty, decisions and versions; managing model/source change; and publishing
reusable, rights-safe artifacts through the relevant community. Existing components
can remove mechanics around these jobs. They do not decide the meanings or authority.
A pilot supplied with a finished ontology, reduced assessment or no FAIR/community
obligations changes the task and cannot establish how quickly equivalent DMW could
have been delivered. Conversely, complexity and future scope do not prove every
elapsed hour was necessary. Current migration costs and overlapping hypothetical
savings must remain separate from historical avoided work.

The fair conclusion is specific: there is evidenced avoidable rework and there are
credible narrow reuse opportunities. Neither a month of inefficiency nor a month of
necessary work is established. The next useful evidence is one agreed scenario with
declared assets, independent domain assessment and recorded active effort, followed
by a finite keep/change/stop decision.

## Review and validation record

Reviewed against `AGENTS.md` and the shared design lens
`.claude/skills/architect/references/design-red-flags.md`: one owner per job,
requirements before architecture changes, no competing scientific histories, and
explicit authority before policy. Recommendations remain for Johannes and the
orchestrator to reconcile.

Validation: targeted current-tree reads, source-locator checks, batch-8 path comparison,
review of this docs-only diff and whitespace/link checks. No product tests are required
for this docs-only filing under AGENTS.md. No push. No owned containers or scratch build
outputs were created; reclaimed space: 0 bytes. Status totals: 30 confirmed, 1 stale
since fixed, 5 partly, 3 disputed and 7 not checkable (46 findings). The rows above
are the authoritative register.
