# v1 requirements digest

Everything v1 required, in one list with stable IDs, so each item can be adopted into
the requirements (via [notes](../notes/README.md)), reworded, or deliberately left behind.
"Observation" notes record what happened in v1. They are not decisions.

Sources: original plan `legacy/dmw/datamodel-workflow/docs/refactor_plan.md` (draft v5,
2026-09-18, untracked file); binding contracts
`legacy/dmw/datamodel-workflow-refactor/docs/Contracts.md` (2026-10-01); design brief
`legacy/dmw/datamodel-workflow-refactor/docs/design/`; the DMW T3 thread (2026-09-22 to
2026-10-08).

## Goals (refactor plan §0)

| ID | v1 goal | Observation |
|---|---|---|
| V1-G1 | One generation engine replaces OPA and NER; annotation and modelling are stages of one recipe; prompts are versioned, editable data. | Became the "one creator, one runner" rule only on 2026-10-01, after three parallel lifecycles had been built. |
| V1-G2 | Clear ownership: GTA owns provider communication; DMW owns everything stored; GTA, Embedding and MongoDBAPI are used through small contracts. | The GTA boundary had to be re-drawn on 2026-10-02 (timeouts and retries had leaked into DMW). |
| V1-G3 | Small, task-specific model input: graph-based relevance ranking plus model-requested context (skill-style tools); provider sessions and prefix caching. | v1 measured 87k–760k characters per ontology generation and 178k for one NER prompt. |
| V1-G4 | Inbox workflow like T3 Code: many parallel threads, signals when review is needed, follow-up / compaction / new thread; threads and documents are many-to-many. | |
| V1-G5 | Less code; every part justified by need; each work package deletes what it replaces. | Not achieved: PR #183 is +189,743 / −32,328 lines. |
| V1-G6 | Domain-neutral platform: any corpus, data model and task; RG is the first project. | "regest" was hard-wired 568× in the backend and 740× in the frontend at the start. |
| V1-G7 | Two operating modes on one machinery: Mode A build the data model with experts; Mode B batch extraction into a released data model. | |
| V1-G8 | Users bring model access: local runner using their subscription, personal API key, or instance keys; guided setup for non-technical users. | |
| V1-G9 | Usage and remaining quota per personal connection, visible only to the owner. | |
| V1-G10 | Minimal load on GitHub and providers through content-addressed caching. | |
| V1-G11 | The data model carries its own contracts: CQ catalogue and SHACL shapes, generated alongside, reviewed, versioned with the TBox. | |

## Non-goals in v1 (plan §0), to reconsider

| ID | v1 non-goal | Observation |
|---|---|---|
| V1-NG1 | Rebuilding the frontend. | Reversed during v1: a separate `frontend-next` was built, then deleted on 2026-10-07; a full rebuild is now being considered. |
| V1-NG2 | Changing merge review, publishing, branch management or the ontology viewer beyond what is needed. | |
| V1-NG3 | Replacing DMW's own authentication. | |
| V1-NG4 | Rewriting GTA, Embedding or MongoDBAPI. | |
| V1-NG5 | Document ingestion (PDF, OCR, tables): adapters read already-extracted text. | Partly reversed 2026-09-24: correcting OCR errors in sources became in scope. |
| V1-NG6 | Several customers on one installation. | |
| V1-NG7 | Hosted runners on the server. | |

## Decisions (plan §14.1)

| ID | Decision |
|---|---|
| V1-D1 | Each own module versioned separately; a full-stack version fixes all modules including imports. |
| V1-D2 | GTA owns provider communication including sessions; DMW stores GTA's session state per thread. |
| V1-D3 | Clean start on the core ontology: no migration of old results; the old ontology is reference only. |
| V1-D4 | Batch auto-acceptance is a checkbox; only fully valid results are auto-accepted; every result stays individually reviewable. |
| V1-D5 | Follow-up in the same thread, compaction, and new threads are all supported. |
| V1-D7 | Request tools: native where supported, text emulation otherwise (in GTA). |
| V1-D8 / D9 | Threads and queue in MongoDB; separate worker container, not one per user. |
| V1-D10 | Document view and thread view; `@` references using per-project syntax. |
| V1-D12 | Modelling uses the annotation belonging to the selected data model version. |
| V1-D14 / D15 | Prompt sets in Git, YAML; defaults never overridden; personal sets visible to the team; strict versioning. |
| V1-D16 | Provenance modelled with `fco_extraction` (extends PROV-O and Web Annotation). |
| V1-D19 | Personal API keys encrypted in the database. |
| V1-D20 | Local runners for anything provider terms allow; one-click guided setup. |
| V1-D21 | One installation per customer; integrates with ResearchSpace. |
| V1-D22 | Shape and CQ catalogues next to each module in the ontology repo; one commit changes TBox, shapes and CQs. |
| V1-D23 | Users state an intent before modelling; CQs with SPARQL are generated, reviewed, catalogued, executed as tests. |
| V1-D24 | Shapes generated alongside modelling output, updated with every TBox change, validated in both modes; consistency rules block publishing. |
| V1-D-open | D6 context-ranking quality targets; D17 which triplestore; D18 validation strictness and store-side validation. |

## Binding contract rules (Contracts.md, 2026-10-01)

| ID | Rule |
|---|---|
| V1-K1 | One pipeline creator and one runner. Every workflow is a recipe with an automation level; no code branches on workflow names; no second runner, batch engine or artifact store. |
| V1-K2 | A step is anything that produces a typed result: AI, computed or human. Every step has declared inputs, a typed result and provenance. Human actions (review, edit, decide, accept) are steps. |
| V1-K3 | A batch is the same recipe over many documents; each document is an ordinary run. |
| V1-K4 | Step registry: adding a step kind is one module plus one registry entry; the UI palette is generated from it. |
| V1-K5 | Prepared run: preview and run use the identical frozen preparation; a resumed run never repeats a completed AI call; limits are never exceeded; every model exchange is recorded. |
| V1-K6 | Any stored result of type T can feed any input accepting T; reuse never implies approval. |
| V1-K7 | Source revisions are immutable; corrections create new revisions; reads are permission-checked. |
| V1-K8 | Snapshot closure hash identifies identical module bytes including imports; external documents fetched from public addresses only, then frozen. |
| V1-K9 | Validation decides technical validity only, never historical correctness; a check that cannot run never passes; runs sandboxed and bounded. |
| V1-K10 | Provenance is deterministic PROV-O built from recorded facts only, never authored by AI; unknown stays unknown. |
| V1-K11 | Export only accepted, released results; repeatable and resumable. |
| V1-K12 | Publication: one Git commit plus tag, never force-updated, recoverable after a crash. |
| V1-K13 | Connections: keys encrypted and owner-bound; usage reserved before and settled after every call; unknown cost stays unknown, never 0; a run stores which connection, never a key. |
| V1-K14 | Threads private per owner, append-only, compare-and-set on revision. |
| V1-K15 | After a crash, interrupted runs are marked failed; paid work is never repeated automatically. |
| V1-K16 | Acceptance policy per result type; no acceptance without a passing check. |
| V1-K17 | Triplestore behind a capability contract (`dmw-store-check/1`); missing capability or credential blocks, no silent offline fallback. |
| V1-K18 | Project settings have a validated save API; roles reader, researcher, reviewer, curator, admin with task permissions; the last admin cannot be removed. |

## Late scope additions (from the DMW thread)

| ID | Date | Addition |
|---|---|---|
| V1-S1 | 09-24 | Source corpus can be cleaned, extended and corrected (e.g. OCR mistakes). |
| V1-S2 | 09-24 | Connecting external data sources; users can connect their own corpus; data cleaning to fit the data model for corpora outside RG. |
| V1-S3 | 09-24 | Workflows are stitched together inside DMW; prompt parts are written and rewritten there; models get explicit permission to search a given corpus. |
| V1-S4 | 09-25 | Pipelines shown and edited as a node flow (later: React Flow); supersedes the batch processor; one view for single and batch runs; a "lab notebook" of past runs. |
| V1-S5 | 09-25 | Prompts composed as text with `@` references and autocomplete, and placeholders like `{annotationexamples:n}` with selectable versions. |
| V1-S6 | 09-25 | NER & OPA available as a named recipe reproducing the old flow; plus one modern recipe with CQs and SHACL. |
| V1-S7 | 09-25 | Pipeline step types include CQ creation, annotation, planning, TBox/ABox (together or separately), SHACL, human review, AI review, verification, and the model requesting more material. |
| V1-S8 | 09-25 | CQ consolidation step (possibly via Daniel Motz's CQ-Manager) with provenance. |
| V1-S9 | 09-25 | Collaboration: capture modelling discussions and decisions in provenance rather than losing them in meetings. |
| V1-S10 | 09-29 | Any intermediate result can start a workflow; provenance must be digestible into the ontology; FAIR. |
| V1-S11 | 10-02 | DMW does not embed a triplestore; it depends on a general-purpose store through a contract. |
| V1-S12 | 10-03 | User management panel: admins switch roles and permissions per task. |
| V1-S13 | 10-03 | Mono and split view; per-pane category picker (Document, Ontology, Pipeline, Thread); T3-style thread bar; links open in the other pane. |
| V1-S14 | 10-08 | Pipeline graph shows ordered execution plus all data connections; no parallel or conditional execution yet. |
| V1-S15 | 10-08 | Thread is a category selectable in either pane; a pinned pane is preserved, offering "Open here" or "Replace pinned view". |
| V1-S16 | 10-08 | 16 pipeline/workspace user stories (W1–W4, P1–P12), awaiting review: `legacy/dmw/datamodel-workflow-refactor/docs/design/Pipeline-User-Stories.md` (uncommitted). |
