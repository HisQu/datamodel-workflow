# MVP 3 · Scope and acceptance

Status: proposed, 2026-10-20, for Johannes's sign-off · Source: Johannes's definition
([johannes-intent-2026-10-20.md, "MVP 3"](../sources/johannes-intent-2026-10-20.md#mvp-3-reference-branches-and-the-full-app-same-day-verbatim)):
"MVP 3 means the Research space and soruce connections so it works all the way en to end".
Earlier, for the full app: "full integration, including the backward direction (FR-DATA-5,
K-8) and source updates" ([roadmap inputs](../roadmap-inputs.md#answers-and-scope-from-johannes-2026-10-20)).
Build plan: [build-plan.md](build-plan.md). Trial evidence:
[researchspace-trial.md](../research/researchspace-trial.md) (in progress; facts it has not
settled are marked *pending the trial (RS-n)*).

## In one paragraph

MVP 3 closes the loop on one real corpus, the Repertorium Germanicum (RG). A Git source
(RG_data) is connected to the project. A new upstream version arrives as a reviewed corpus
change set, and everything anchored to changed text is flagged for re-review. Knowledge is
extracted and released as an immutable dataset version, exported to the graph store, and
shown in ResearchSpace. A historian corrects something there. DMW reads the correction back,
turns it into a proposal with provenance, a curator merges it, and the next release goes
out. Nothing in the server, connector or web app becomes specific to RG or to ResearchSpace:
both are data and configuration (FR-CORPUS-1, FR-DATA-6's constraint).

## The round trip

```mermaid
flowchart LR
  S[RG_data on GitHub<br/>new commit] -->|S3-1 detect, pull| C[Corpus change set<br/>S3-2 review + impact]
  C -->|merge| V[Corpus version n+1]
  V -->|S3-3 flagged items| RR[Re-review / re-run]
  V --> X[Extraction Workflow<br/>S3-4]
  RR --> X
  X -->|accept| R[Dataset version k<br/>S3-5]
  R -->|export| G[(Graph store)]
  G --> RS[ResearchSpace<br/>S3-6 entity pages]
  RS -->|historian edits| G
  G -->|S3-7 reconcile| P[Imported revision<br/>proposed]
  P -->|curator accepts| R2[Dataset version k+1]
  R2 -->|export| G
```

## The six steps: what exists, what is designed, what is new

### 1 · Source connection

| | |
|---|---|
| **Exists** | The RG converter `tools/rg` (`dmw_rg`): prepare, convert, dry run, upload; its manifest carries the RG_data `source_commit`, per-file SHA-256 and the converter version (`tools/rg/dmw_rg/provenance.py`, `c452746e`, `50c1076d`). `just seed-rg` converts a local clone. Ingestion as a process: "Ingest text documents" (`server/seed/text-corpus/items/workflows/ingest-text-documents.json`, `5e19a152`) and the annual-reports converter run as reviewed Python tools on the host's connector and propose a corpus change set ([processes.md, As built MVP 2](../components/processes.md#as-built-python-tools-workspace-files-and-corpus-imports-mvp-2-2026-10-19)). |
| **Designed, not built** | A `workspace_folder` value kind whose files the connector hashes ([Q-97](../open-questions.md#q-97--a-workspace-folder-as-a-tool-input), open). |
| **New** | A record that a corpus *is connected to* a source: remote, branch, converter tool, segmentation, last imported commit. A way to see that upstream moved, and to pull it. The connector reports the Git commit and clean state of the workspace folder it read, so provenance names the exact upstream version as a recorded fact, not as text a tool wrote. The RG converter becomes a reviewed tool item like the annual-reports one. No declaration grants an item tool network access, and review is the boundary ([processes.md P-4 and the Node runtime](../components/processes.md#p-4--where-tools-run)), so fetching should not hide inside a converter ([Q-114](../open-questions.md#q-114--how-a-new-upstream-source-version-is-detected-and-pulled)). |

### 2 · Re-import through review

| | |
|---|---|
| **Exists** | Corpus change sets (Q-30 decided): an import is planned on `main`, committed on a branch, merged by a corpus curator; it merges only onto the version it was planned on (`server/src/dmw/content/services/corpus_change_sets.py`, `3aafe913`; review naming `6955e063`; [content.md, As built](../components/content.md#as-built-corpus-change-sets-q-30)). Unchanged documents keep their blob, so `ID @ version` stays equal (content D-2). Measured on the full RG update: 72,070 → 72,696 documents, 626 added, 57,326 modified, all 14,744 unchanged blobs identical ([RG walkthrough](../demo/rg/README.md#reviewed-source-update-fr-corpus-3)). Segment subjects pin `<item>@<blob>#path`, so a re-import never changes what a running or past Thread read ([content.md](../components/content.md#as-built-segment-subjects-and-annotation-offsets-2026-10-20)). The saved-run importer refuses a run whose document text changed ([rg-source-update.md, Saved runs](../research/rg-source-update.md#saved-runs)). |
| **Designed, not built** | D-4: bringing a change set up to date is itself a Workflow ([roadmap inputs §5](../roadmap-inputs.md#5-processes-and-skills)). |
| **New** | The review lists documents, not segments, and shows no text diff (walkthrough: "without an inline old/new text diff"). The conflict check (reviews R-5) connects items to **terms**, not to **source text**: nothing today tells a curator that an accepted annotation, a few-shot example's `source` or an extraction result rests on a segment the import changes. MVP 3 adds a segment-level change list and an **impact report**: every item and result anchored to a changed or removed segment, classified (unchanged text, moved, changed, removed), with a decision per group ([Q-115](../open-questions.md#q-115--results-anchored-to-a-changed-source-text)). |

### 3 · Extraction and release

| | |
|---|---|
| **Exists** | Extraction mode ("Extract knowledge from the entry", `server/seed/library/items/workflows/extraction-mode-extract-knowledge.json`, `6f9c74f3`) writes annotations to module D. Provenance from recorded facts, curation, immutable dataset versions with byte-stable packages, Graph Store and directory export (`server/src/dmw/data/knowledge/`, `a76640c9`); the Data view (`frontend/src/features/data/`). Real QLever and NRESE pass the forward exchange, restart and replacement (`e5f50823`, [exchange evidence](../demo/2026-10-21/exchange.md)). IRIs resolve at `/id` (`4540a7ab`). |
| **Designed, not built** | Ontology module export as named graphs; the graph name is fixed ([identifiers.md ID-3](../components/identifiers.md)). |
| **New** | A release today holds **Web Annotations**: spans classified with labels and class IRIs. It names no individuals, carries no class definitions and does not describe its source segments. A viewer can show "this span is classified as `rg:Petition`", but no entity page for a petition, a person or a benefice. v1's extraction produced instance data (an ABox) and v1 linked accepted entities to ResearchSpace (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/export/projection.py`, `…/export/researchspace.py`). MVP 3 adds (a) an **instance-data** extraction output whose every statement names its evidence span, if Johannes chooses it ([Q-113](../open-questions.md#q-113--what-researchspace-shows-annotations-or-instance-data)); (b) the release's **model graphs** (the ontology modules it was extracted with) and **source graphs** (document and segment versions with key and path; text only as [Q-119](../open-questions.md#q-119--rg-text-and-data-in-researchspace) allows); (c) an **export guard**: a push refuses to overwrite a target graph whose digest differs from the last receipt until its changes are read back (see step 5). |

### 4 · ResearchSpace

| | |
|---|---|
| **Exists** | Nothing in v2. v1 had entity links and a connection check, no real store adapter (`…/export/researchspace.py`; W24-AC1 in `legacy/dmw/datamodel-workflow-refactor/docs/Workpackage24.md`). |
| **Trial so far** | Release v4.1.0 (2025-05-21), image `researchspace/platform-ci` by digest, Jetty on Java 11; the official compose adds Blazegraph (unmaintained) with `-Xmx3276m` each (RS-1). ResearchSpace keeps its own configuration, ontologies and form data in the same `default` repository as the data, so that store must accept SPARQL Update (RS-2). Whether QLever works as that store is *pending the trial (RS-2)*; memory *pending (RS-7)*; loading DMW's named graphs *pending (RS-3)*. |
| **New** | An opt-in local ResearchSpace stack beside the exchange targets (outside `just check`, like `just qlever-up`); its store configured as an export target; entity pages for the RG classes and individuals, generated from the ontology as data, not hand-written per class; a link from DMW's Data view to the entity page and from the page back to the DMW IRI (`/id`). |

### 5 · The backward direction (K-8)

| | |
|---|---|
| **Designed, not built** | [K-8](../components/knowledge-data.md#k-8--the-backward-direction-designed-not-built-fr-data-5) and ADR-0014: a `DatasetImporter` reads back the graphs an export receipt names, diffs them against the exported quads, and stages each changed graph as a new result (`generation: imported`, `prov:wasRevisionOf` the exported one, state `proposed`). "Statements a target added outside DMW's graphs are listed, never merged." |
| **What the trial changes** | ResearchSpace forms **insert** into their own graph (`http://www.researchspace.org/resource/g/data`) and **delete without a GRAPH clause**, so a delete hits DMW's named graph directly. Updates run one by one, without a transaction, and record no provenance; only form patterns that use `?__useruri__` name the user (RS-4, source evidence; runtime *pending*). So K-8 as written would see only the deletion, and would list the corrected value as "outside DMW's graphs, never merged". The design must read both places. |
| **New** | The importer port and its reconcile: for each released graph, the deleted quads, plus the statements in the configured edit graphs whose subject is an IRI the release issued; grouped into one proposed revision per affected result, with provenance (target, export record, observed interval, importing user, and the editor if known). A curator accepts or rejects it in the Data view. The next dataset version takes the accepted revision instead of the original. Statements about IRIs DMW never issued stay listed, never merged. Two shapes are compared below ([Q-116](../open-questions.md#q-116--the-unit-of-the-backward-direction)). |

### 6 · Login

| | |
|---|---|
| **Exists** | DMW's own accounts; an `IdentityProvider` port with OIDC named for later ([accounts.md](../components/accounts.md)). Q-9 answered: own accounts always, shared OIDC as an option, provider choice deferred. A-6: check that ResearchSpace supports OIDC. |
| **Pending** | ResearchSpace's login options *pending the trial (RS-5)*. |
| **New** | Whatever answers "who made this edit": an account link from a ResearchSpace user IRI to a DMW user, or shared login ([Q-117](../open-questions.md#q-117--who-made-an-edit-in-researchspace-and-shared-login)). No user name or e-mail enters a graph (knowledge-data invariant 7), so an unlinked editor is an opaque external agent. |

## Candidate shapes

Two whole shapes differ in where an edit made in ResearchSpace lives before DMW takes it.

| | **Shape A · The store is the meeting point** (recommended) | **Shape B · ResearchSpace writes change records** |
|---|---|---|
| Forward | DMW pushes release, model and source graphs into the store ResearchSpace uses as `default` (as built, plus the new graphs). | Same. |
| Editing | ResearchSpace's own forms, unchanged; they edit in place (RS-4). | DMW generates forms per class that never touch DMW's graphs; each save writes a change record (subject, property, old value, new value, `?__useruri__`, time) into a proposal graph. |
| Backward | Reconcile: DMW's graphs (deletions) plus configured edit graphs (insertions about DMW-issued IRIs). | Read the proposal graph; each record becomes a proposal. |
| Who and when | Who only if the form pattern names the user; when bounded by export and import times. | Recorded per edit by the form. |
| Product-specific code | None: edit graphs are target configuration. | A form generator for ResearchSpace templates. |
| Risk | A DMW push could overwrite an unread edit (the export guard prevents it); a half-applied form update (no transaction) shows as a partial change in review. | Departs from ResearchSpace's normal editing; every new class needs a generated form; the released graphs are never edited, so ResearchSpace pages show the old value until DMW releases again. |
| Fits | ADR-0014 (store-based exchange, configuration not code), K-8's reconcile with one rule changed. | Needs a new ADR beside ADR-0014. |

**Rejected:** ResearchSpace's `default` repository pointed at a DMW SPARQL proxy that turns
updates into proposals. It captures every edit with its user, but puts DMW in ResearchSpace's
read path and makes DMW the writer of ResearchSpace's own configuration (RS-2).

**Why A:** it keeps ResearchSpace as its users know it, adds no product code, and stays within
the accepted ADR-0014. Its weak point is attribution; Q-117 and a form pattern with
`?__useruri__` (*pending RS-4 runtime*) address it. If the trial shows that in-place deletes
corrupt DMW's graphs in ways reconcile cannot read, B is the fallback.

The source side has a smaller choice of its own, in [Q-114](../open-questions.md#q-114--how-a-new-upstream-source-version-is-detected-and-pulled):
the connector updates and reads a clone in the host's workspace (recommended: no new server
access to Git remotes, ADR-0015's rule that tools run on the host), or the server mirrors the
remote itself.

## In scope

| ID | Item | Milestone |
|---|---|---|
| S3-1 | A corpus connected to a Git source; upstream movement shown; a reviewed "Update the source" Workflow pulls, converts and proposes; the connector reports the checkout's commit as a fact | M3-1 |
| S3-2 | Corpus change sets list changed segments and show a text diff per segment | M3-2 |
| S3-3 | An impact report on every corpus change set: annotation sets, few-shot examples, extraction results and Threads anchored to changed segments, classified; decisions recorded; nothing silently kept or dropped | M3-3 |
| S3-4 | Instance-data extraction with evidence per statement, if Q-113 chooses it; otherwise annotations only | M3-4 |
| S3-5 | Releases carry model and source graphs; stable IRIs for extracted individuals across revisions (Q-118); the export guard | M3-5 |
| S3-6 | A local ResearchSpace stack; the store as an export target; generated entity pages; links both ways | M3-6 |
| S3-7 | The backward reconcile, imported revisions, curation, and the next release | M3-7 |
| S3-8 | Who made an edit: account link or shared login, per Q-117 | M3-8 |
| S3-9 | An opt-in round-trip acceptance test on fictional data, and a click path on a local RG sample | M3-9 |

## Out of scope

- Shared login across apps (FR-ACCESS-2) unless Johannes picks Q-117 (c).
- ResearchSpace on the hosted server; publishing RG data anywhere outside the local stack
  (Q-119; `server/seed/rg/README.md`: RG-derived data needs DHI permission before
  publication).
- Model changes made in ResearchSpace becoming change sets (Q-121 proposes: listed only).
- Entity resolution across documents (one person in two regests as one individual).
- Scheduled or webhook-driven source checks; private remotes with credentials on the server.
- The orchestrated corpus-wide extraction (FR-DATA-2): MVP 3 extracts a handful of entries.
- FactGrid (FR-DATA-6); NRESE as ResearchSpace's store unless the trial shows it works.
- Migrating v1 data (Q-10 answered: fresh start).

## Acceptance

MVP 3 is accepted when, on a local stack:

| ID | Criterion |
|---|---|
| A3-1 | A corpus is connected to a Git source. After an upstream commit, the project shows that the source moved, and "Update the source" proposes a corpus change set whose provenance names the old and new commit as recorded facts. |
| A3-2 | The change set lists added, changed and removed documents and segments, with a text diff per changed segment. Unchanged documents keep their `ID @ version`, checked against the corpus Git store. |
| A3-3 | The impact report lists every annotation set, few-shot example, extraction result and Thread anchored to a changed or removed segment, and none anchored only to unchanged ones. Each listed item ends in a recorded decision (carried forward, re-run, kept as historical, or withdrawn). The merge waits for an acknowledgement, as conflict findings do (reviews R-3). |
| A3-4 | An extraction on the new version is accepted and released; the package keeps its digest on every read; it loads into the store with its provenance. |
| A3-5 | ResearchSpace shows an entity page for an RG class and for an extracted individual (or, under Q-113 (a), for an annotated segment), with a link back to its DMW IRI and its provenance. |
| A3-6 | A statement edited in ResearchSpace comes back as one proposed revision, with the target, export record, time interval, importing user, editor (or opaque agent), and `prov:wasRevisionOf` the exported result. Statements about IRIs DMW never issued are listed, not merged. A DMW push before the read-back is refused. |
| A3-7 | A curator accepts the revision; the next dataset version holds it instead of the original; after export, ResearchSpace shows the corrected value, and a new read-back finds no change. Earlier dataset versions are byte-identical to before. |
| A3-8 | Nothing in the server, connector or web app names RG or ResearchSpace; both are seeds and configuration. |

The test and the click path are in [build-plan.md](build-plan.md#acceptance-scenario).

## Risks

| Risk | Mitigation |
|---|---|
| ResearchSpace and Blazegraph each want about 3.2 GB of heap (RS-1), against "no Java, low RAM" | ResearchSpace is an external target named in the requirements, not a DMW dependency; opt-in stack, stopped after use; try QLever or NRESE as its store (*pending RS-2, RS-7*) |
| ResearchSpace's in-place deletes change DMW's released graphs in the store | Releases in DMW stay immutable (NFR-4); the store is a copy; the export guard refuses to overwrite unread changes; reconcile reads them first |
| Form updates without a transaction leave half an edit | Reconcile shows what it found; the curator rejects a partial change |
| Edits carry no editor (RS-4) | Form patterns with `?__useruri__`; Q-117's account link; otherwise "unknown editor" is recorded honestly, never guessed |
| ResearchSpace's default configuration is CIDOC CRM; RG uses the HisQu core | Entity pages generated from DMW's own ontology graphs (*pending RS-3*) |
| A full RG re-import takes minutes (proposal 442 s) and the impact report scans every reference | The report is a pure function over reference indexes per document item; bounded lists with complete counts, like R-5 |
| Extracted individuals change IRIs between runs, so edits attach to vanished IRIs | Q-118: a revision keeps the IRIs of what it revises |
| RG text in screenshots or a store outside the PC | Local stack only; fictional data in the automated test; sanitized screenshots (Q-119) |
| The upstream ResearchSpace moves (images pushed almost daily, RS-1) | Pin the release build by digest, as for QLever |

## Pending the trial

| Fact | Trial section | What depends on it |
|---|---|---|
| Whether QLever (or NRESE) works as ResearchSpace's `default` store | RS-2 | Q-120; M3-6 |
| How ResearchSpace loads and shows DMW's named graphs (union default graph or not) | RS-3 | M3-5 graph policy; M3-6 templates; Q-79's open part |
| What a form edit does to a DMW graph at runtime | RS-4 | Q-116; M3-7 |
| Login options, OIDC | RS-5 | Q-117; M3-8 |
| Licence and maintenance | RS-6 | Q-120 |
| Memory of the stack | RS-7 | Q-120; risks |

## Decisions for Johannes

[Q-113](../open-questions.md#q-113--what-researchspace-shows-annotations-or-instance-data)
(annotations or instance data), [Q-114](../open-questions.md#q-114--how-a-new-upstream-source-version-is-detected-and-pulled)
(detect and pull), [Q-115](../open-questions.md#q-115--results-anchored-to-a-changed-source-text)
(results on changed text), [Q-116](../open-questions.md#q-116--the-unit-of-the-backward-direction)
(Shape A or B), [Q-117](../open-questions.md#q-117--who-made-an-edit-in-researchspace-and-shared-login)
(editor identity and login), [Q-118](../open-questions.md#q-118--stable-iris-for-extracted-individuals)
(individual IRIs), [Q-119](../open-questions.md#q-119--rg-text-and-data-in-researchspace)
(RG text in ResearchSpace), [Q-120](../open-questions.md#q-120--which-store-researchspace-uses-in-mvp-3)
(store), [Q-121](../open-questions.md#q-121--what-an-edit-in-researchspace-may-change)
(what an edit may change). Hard-to-reverse outcomes get proposed ADRs after sign-off
([build-plan.md](build-plan.md#adrs-to-propose)). Until answered, nothing is built.
