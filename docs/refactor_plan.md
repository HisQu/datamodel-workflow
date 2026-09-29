# DMW Refactor Plan (living intent, updated 2026-09-29)

Status: living product intent; open decisions remain for discussion by ID (`G3`,
`C4`, `D7`, `WP5`). Current delivery evidence is in the
[completion ledger](RefactorCompletionPlan.md); the
[CLI guide](dmw_backend_api_cli_plan.md) documents the implemented commands.

**Completion replanning (2026-09-28).** The
[Refactor completion plan](RefactorCompletionPlan.md) is the single current order
and remaining-work ledger. It groups existing contracts into seven usable
deliveries, beginning with the complete software loop in the maintained frontend.
The existing workpackages remain requirements and evidence; their dated “next”
notes do not create parallel execution priorities. Full canvas authoring remains
last. No additional workpackage or replacement engine is introduced.

**Execution clarification (2026-09-22).** The agreed refactor develops in a separate
worktree while preserving the original checkout. Backend work provides capabilities
and explicit contracts; Patrick owns the continuing frontend direction, with the
authorized [WP9a prototype](Workpackage9a.md) as a shared baseline. Inbox-style agentic
work may intentionally change existing interactions/API shapes, with a documented
migration for active consumers and unfinished user work. Johannes **and historians**
define and approve good results. Current screens, payloads and bugs are evidence to
review, not a permanent compatibility requirement. See [Workpackage1](Workpackage1.md),
its [execution record](workpackage1/README.md), and the
[interface dispositions](workpackage1/InterfaceInventory.md). The original draft
below remains the design reference; these clarifications govern its execution.

**Baseline and scope confirmation (2026-09-23).** Johannes confirms Daniel's six
modules on `HisQu/Ontology-Development/core` as the starting contract. The verified
head is `ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4`, authored by Daniel Motz; development
continues from that branch. Record an exact revision per new run/release as Core
evolves. Selecting this baseline is settled; explicit import resolution remains
technical integration work, not another request to choose an ontology.

Pre-refactor ontology versions and generated-result migration are outside the new
contract. They do not gate WP4/5 or rollout. Preserve the original checkout and data;
this is a scope cut, not deletion authorization. Keep exact source history and
acceptance audit for work created under the new baseline. Compatibility adapters
exist only for an identified active frontend/CLI consumer and have a retirement
condition; do not extend them to support obsolete ontology contracts.

Personal threads remain owner-scoped. A person can review their own draft;
the later CQ collaboration requirement is addressed by deliberately sharing
selected decision evidence through [WP31](Workpackage31.md), without sharing
private conversations or inferring team approval. Reviewer assignment queues,
simultaneous editing and voting are not prerequisites. Revision checks, access
control, interrupted-save recovery and D4's opt-in validated batch acceptance
still apply. See [Workpackage5](Workpackage5.md) and [Workpackage9](Workpackage9.md).

**ODK/contract amendment (2026-09-22).** Sections 3.3, 3.4, 4.1 and the related
check/publish wording below now follow the refined execution packages: reviewed shape
proposals, explicit CQ expected outcomes, and separate source/build identities.
[ODKIntegration](ODKIntegration.md) explains the workflow and optional boundary;
[Workpackage25](Workpackage25.md) specifies a small pilot. It does not add ODK to
the main runtime or make unrelated packages wait for the pilot.

**Intent-led modelling clarification (2026-09-22).** CQs still originate by translating
the user's initial natural-language request. They guide iterative ontology/shape design;
pre-authored questions and reviewed answers are not required to start Mode A. Candidate
questions, executable queries and reviewed regression expectations are distinct. See
[IntentCQWorkflow](IntentCQWorkflow.md). The bounded [Workpackage2](Workpackage2.md)
foundation is now implemented in the refactor branch; see its
[execution record](workpackage2/README.md). This does not implement the modelling stages.

**Delivery alignment (2026-09-24).** [WP11](Workpackage11.md) and the minimum
[WP13](Workpackage13.md) now connect prepared multi-source modelling, actual saved
assistant replies, source evidence, explicit corrections and immutable review
receipts through the existing worker and inbox. This implements the conversation
boundary; it does not establish historian quality or activate the unresolved Core
closure. The next slice is exact contract publication (WP12 with remaining WP13),
then conversation efficiency (WP14) and verified legacy deletion (WP15). Personal
provider setup stays in WP17-19, with explicit Install / Sign in / Update / Recheck
states; it is not a dependency of the source-led modelling/extraction method.
See [delivery evidence and reuse inventory](workpackage11/Implementation.md).

**Corpus scope amendment (2026-09-24).** Source preparation is now part of the product:
users can add and correct source records (including OCR mistakes), refine lemmatised
representations, connect external datasets and bring their own corpus. This supersedes
the blanket ingestion exclusion below; it does not authorize silently replacing source
evidence or building a general OCR engine. [WP26](Workpackage26.md) owns corpus revisions,
[WP27](Workpackage27.md) import/connectors and [WP28](Workpackage28.md) reviewed cleaning and
mapping. Bring forward the generic corpus/configuration slice of [WP16](Workpackage16.md)
in parallel with WP12-15. Existing package numbers and the optional ODK pilot (WP25)
remain unchanged. These additions use the same two-phase research method and one engine.
[WP29](Workpackage29.md) adds the required in-app pipeline/prompt/skill composition;
backend-enforced corpus permissions bound dynamic source access.

**CQ and flow-view continuation (2026-09-25).** [WP30](Workpackage30.md) plans
automatic display and versioned correction of questions at their draft or module
catalogue owner, plus a dedicated **Pipelines** tab over WP29's executable recipe.
The flow viewer/editor comes last, after the immediate workpackages. It replaces
the separate batch interface and makes input/output relationships and result audits
visible while reusing the existing execution services.
The legacy regest CQ list is not a released catalogue. A flow edit creates a
semantic revision only when executable content changes; layout is separate.
Single-document draft trials can precede historical approval, while released
bulk extraction keeps the existing model, validation and acceptance gates.

**CQ consolidation continuation (2026-09-27).** [WP31](Workpackage31.md) adds
revision-bound keep, reword, merge, split and defer decisions whenever research
requires them, including after modelling or extraction. Each decision preserves
its exact source questions, reasons, attribution and resulting revision. A change
of meaning requires fresh query/expected-answer review; it cannot rewrite old
runs, approve a release or add annotation labels. CQ-Manager can supply an explicit
captured review result through an optional adapter, with its provenance limits
recorded. It is not a required service for running DMW pipelines.

The 2026-09-28 implementation records these decisions over saved CQ/plan artifacts
within one private thread and freezes explicitly selected results in new attempts.
Earlier attempts stay unchanged. Initial-intent authoring, cross-thread/catalogue
sources, shared decisions and external capture remain WP31 continuation work.

**How to read this plan.** It fixes goals, ownership, the order of work, and what has to be
decided. Prompt wording, ranking parameters, schemas and endpoint shapes are decided inside the
work packages, with the material in view. The plan only names what those decisions must consider.
Section 12 lists everything proposed for removal and what would be lost. Section 14 records
decisions and explains the open ones.

---

## 0. Goals and non-goals

### Methodological purpose and acceptance

**Confirmed direction, 2026-09-24.** DMW combines hermeneutic interpretation with
computational modelling: researchers develop a datamodel alongside a lemmatised
source corpus, configure workflows for their research questions, and use the
reviewed model to extract information. The corpus adapter supplies existing
documents/segments through the shared source boundary. DMW imports and versions
existing text and structured inputs, supports corrections and keeps prepared
representations traceable (WP26/27). A general OCR/layout recognition engine is
outside this scope; source preparation must not become another modelling engine.

The two phases form a loop:
1. **Design with the sources (Mode A):** ordinary request and source reading →
   proposed CQs → candidate concepts, relationships, shapes and example data →
   checks → historian correction and a revised design. CQs express intent; candidate
   SHACL shapes propose data requirements that need review. Neither substitutes for interpretation.
2. **Extract with the reviewed model (Mode B):** use a fixed released contract on
   further sources, inspect the results and evidence, and bring unresolved cases
   back as linked Mode A proposals. Extraction cannot silently change its release.

“Dynamic workflow” means composing supported stages, prompts, tools and review
policies in versioned configuration. A run freezes its resolved configuration;
later changes create new attempts. The RG annotation recipe is the first consumer,
not a permanent restriction. Reuse one engine and existing review tools; do not
introduce an arbitrary workflow language or a separate chat/task platform.

**Shared domain review rubric:** can the reviewer trace an assertion to the exact
source passage, distinguish explicit evidence from interpretation, see ambiguity
or missing evidence without invented certainty, and understand whether the result
answers the intended question? Record the correction and its rationale. Johannes
can represent both operator and historian; no extra approval hierarchy is implied.
Technical conformance, historical judgment, draft acceptance, catalogue promotion
and extraction release remain distinct.

**Observable success:** start from two source records and an ordinary question with
no prepared CQs; read the complete conversation, correct an interpretation, inspect
the resulting question/model/shape/example revisions and accept reviewed work.
Then approve a tested extraction release, apply it to another record, and return a
source-grounded exception to design without changing previous accepted work.
Automation tests the mechanics; historian review establishes whether the method
helps research. WP1–10 and WP9a alone do not complete this scenario.

### Goals

- **G1: One generation engine instead of OPA and NER.** DMW takes over only the behaviour it
  needs. Annotation and modelling are stages of the same recipe, sharing retrieval, examples,
  validation and feedback (section 6). Prompts are versioned data that users can edit.
- **G2: Clear ownership.** GTA owns everything that talks to a provider. DMW owns everything that
  is stored (section 5). DMW uses GTA, Embedding and MongoDBAPI through small contracts and doesn't
  wrap or patch them. haiu/LightRAG is no longer used (C1).
- **G3: Small, task-specific input at low cost.** Relevance ranking over the datamodel graph
  decides the upfront context, and the model requests more itself, as with a skill catalog
  (section 7). Provider sessions and prefix caching avoid paying twice for the same input (5.1).
- **G4: Inbox workflow like T3 Code, integrated into the existing workspace.** Many threads run in
  parallel. Each signals when it needs review and continues with follow-ups, compaction or a new
  thread. Threads and documents are separate entities, since a thread can reference several
  documents and a document can have several threads. The agreed layout keeps source context
  at left, existing work or conversation in the center, and the thread list at right (9.1).
  A batch lane handles work that needs little review.
- **G5: Less code, each part justified by need.** Every part answers "do we need this, and what do
  we lose without it?" (section 12). Each work package deletes what it replaces and can be
  validated on its own.
- **G6: Domain-neutral platform.** Any document corpus, datamodel and task that needs data
  modelling, with or without annotation, is set up as a project (section 3). RG is the first
  project.
- **G7: Two operating modes on the same machinery:** building datamodels with domain experts in
  the loop (Mode A), and batch extraction into a released datamodel with little oversight (Mode B,
  section 4).
- **G8: Users bring model access; setup works for non-technical users.**
  - **Subscription via a personal runner:** a runner on the user's own PC uses their subscription
    (ChatGPT/Codex, Claude, …) through the provider's own login on that PC. It can be used for
    anything the provider's terms allow.
  - **Personal API key:** the user stores their own key, and the server makes the calls with it.
  - **Instance keys:** the installation's admins configure API keys per project.
  - **Setup:** connecting a subscription is guided step by step in the browser and works for
    historians who rarely install software (10.2).
- **G9: Usage on request, on the profile page.** For their personal connections, each user can
  look up usage and, where the provider exposes it, remaining quota or credits. Only the owner
  sees it (10.4).
- **G10: Minimal load on GitHub and providers.** Everything that can be cached reliably is cached
  by content, with explicit invalidation (section 8).
- **G11: The datamodel carries its own contracts.** Two catalogues evolve with the TBox and are
  versioned with it (3.4):
  - **Competency questions** say what the data must be able to answer. Users state their intent
    before modelling, and CQs are generated from it.
  - **SHACL shapes** (the ABox contract) say what valid data looks like.

  Both are generated alongside the modelling output, reviewed, and checked automatically, so they
  can't silently drift apart from the TBox.

### Non-goals

- **Owning a frontend rewrite.** Patrick owns the continuing interface direction; the authorized
  WP9a inbox baseline is a bounded integration into the existing workspace. Reuse existing
  components where useful, and supply explicit backend capability contracts. Inbox changes
  may intentionally alter interactions/payloads, with tested transition adapters where
  needed and a migration for unfinished work. Integrated rollout requires delivered UX.
- Changing merge review, publishing, GitHub versioning, branch management or the ontology viewer,
  beyond what caching (section 8), datamodel modules (3.3) and the contract catalogues (3.4)
  require.
- Replacing DMW's user authentication. It's extended for provider connections, and later possibly
  for shared login with ResearchSpace (4.3).
- Rewriting GTA, Embedding or MongoDBAPI. Changes are requested as contracts (section 5).
- Building a general PDF/layout/OCR engine. Importing existing text/tabular data, correcting OCR text, versioned corpus preparation and external-source connectors are in scope (section 3.6). Integrate a proven parser/OCR service only when a selected source needs it.
- **Several customers on one installation.** Each customer runs its own installation for its users,
  the way it would run its own ResearchSpace. An installation distinguishes users and projects,
  not customers.
- Hosted runners (runners on the server).

---

## 1. Current state

| Area | Size | Notes |
|---|---|---|
| DMW backend `src/datamodel_workflow` | ~13.4k lines | `routes/ontology.py` 2,559; `routes/e2e.py` 970; `routes/ner.py` 706 |
| DMW tests | ~4.6k lines | ~2.4k of them test wrapper code around OPA/NER |
| Frontend generation, review and batch UI | ~6k lines | kept |
| OPA / NER | ~5.2k / ~2.0k lines | `create_prompt.py` alone is 2,364 lines |
| haiu + lightrag | ~16 MB in the venv | used only through OPA's `rag` mode |

- **Input size drives cost.** One ontology generation sends 87k–760k characters in stage 1 and
  resends all of it in stage 2. The NER prompt is 178k characters for a 173-character regest.
  Fixed instructions are about 5k (7.1).
- **The same lifecycle is written three times** (placeholder lock → worker → persist → finalize →
  rollback, in NER, ontology and e2e). Progress lives in two collections plus browser polling, and
  batch parallelism runs in the browser.
- **No review state.** Generated results go straight into the domain collections. Accepted and
  unreviewed entries look the same.
- **No datamodel contracts yet:**
  - **Competency questions** exist only as a free-text list per regest (`competency_questions` in
    `RG_raw`), editable in the frontend's CQ panel (`CQ.tsx`) and not used by generation.
  - **RG catalogue under review.** The RG catalogue (`docs/references/kompetenzfragen_RG_gesamtkatalog_1.md`,
    version 1.0, 13 Aug 2026) is in a review round with the historians. It has 170 questions:
    - 135 research questions in ten areas, 20 modelling questions, 15 system questions
    - each with origin, example answer, and the UUID from the question database
    - general requirements paired with concrete test cases (for example 1.01 and 1.03)

    It already states the principle of 3.4: every confirmed question becomes a SPARQL test that
    runs on every ontology change.
  - **English core catalogue located (2026-09-22).** The pinned core repository contains
    [factoid_core.md](https://github.com/HisQu/Ontology-Development/blob/ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4/src/cq/factoid_core.md).
    It is candidate input, not an approved executable regression set. Historical import is
    optional and does not gate generating new CQs from the user's request.
  - **Question database.** It holds 113 of the questions with UUIDs, presumably in CQ-Manager
    (CQ-Manager-Backend/Frontend), a separate student tool for team work on CQs.
  - **No SHACL shapes** exist.
- **Caching is scattered.** `requests_cache` expires after 30 minutes and is invalidated by guessed
  URLs. The viewer, merge review and prompt preview each keep their own per-process cache.
- **RG is hard-wired:**
  - "regest" appears 568 times in the backend and 740 times in the frontend.
  - Repository paths are fixed, and storage models are RG-shaped.
  - Embedding builds vector ids from regest ids.
- **New core ontology, clean start.** Patrick's open PR #67 in Ontology-Development replaces the
  monolithic `rg_ontology.ttl` with six modules:
  - The old file (1.17.1) has 6,276 triples and 635 classes. The new modules are `fco`,
    `fco_extraction`, `rgo_core`, `rgo_events`, `rgo_geo` and `rgo_bibliography`, about 1,050
    triples in total. They import PROV-O, Web Annotation and HiCO.
  - Definitions move to `obo:IAO_0000115` and examples to `obo:IAO_0000112`. `stringInRG` no
    longer appears, and guideline labels come from `relevant-labels.md`.
  - Work continues on the core ontology. Existing generated annotations and ontologies aren't
    migrated or used as examples. The old ontology serves only as a reference for building new
    modules (D3).
  - The measurements in this plan come from the old version, so nothing in the design may depend
    on its property names (7.2).

---

See [ArchitectureAlignment](ArchitectureAlignment.md) for the backward code audit, assigned refactorings and proof required before deleting old paths.

## 2. Target architecture

```
Frontend (existing, Patrick): documents/threads panel · generation and review dialogs · datamodel views
  │  capability/thread APIs + selected temporary legacy adapters
DMW backend (owns everything stored: MongoDB, cache)
  projects/     project config, corpus and datamodel adapters, export              sec. 3–4
  threads/      thread store, worker, lanes, compaction, accept, runner gateway    sec. 9–10
  generation/   engine: context, prompt store, stages, parsers, validators         sec. 6
  knowledge/    datamodel index, ranking, short descriptions, request tools        sec. 7
  contracts/    CQ and shape catalogues: generation, consistency checks, tests     sec. 3.4
  cache/        content-addressed sources and derived artefacts                    sec. 8
  │ complete()          │ similar()        │ documents         │ outbound WebSocket
  GTA (owns everything  Embedding          MongoDBAPI          dmw-runner (user's PC)
  that talks to a       index build        (branch-scoped)     runs GTA's CLI providers
  provider; no storage) + query                                with the user's own login
```

| Owner | Owns | Doesn't own |
|---|---|---|
| **DMW** | projects, corpus revisions and import connectors, configurable pipelines and prompt store, generation engine, knowledge index and scoped request tools, contract checks and tests (3.4), threads, transcripts, queue, stored session state, accept semantics, caching, export, runner gateway | provider SDKs and CLIs, provider sessions and formats, transport retries, model tables, vector search internals, custom OCR engines |
| **GTA** | every provider (API keys and CLIs): calls, provider-side sessions and resume, prompt-cache markers, tool-call formats and their text emulation, model capabilities and settings, typed errors, retries, token estimates, concurrency limits, usage and limits | any storage or database, prompts, domain data, where a call runs |
| **dmw-runner** | pairing, the connection to DMW, running GTA's CLI providers for its user | data storage, prompts |
| **Embedding** | index build and similar-document search | Mongo reads in the query path, choosing candidates |
| **MongoDBAPI** | document models and collection access | choosing the branch or collection |
| **Ontology team** | datamodel modules, including the provenance module (`fco_extraction`) and definitions; the accepted content of the CQ and shape catalogues | DMW's retrieval cache; how checks run |
| **Frontend** (Patrick) | UI design, components, UX, how functionality is exposed | backend contracts (agreed through issues) |
| **Document search** (colleague) | document list, search, filters, saved searches | threads |

---

## 3. Platform model

DMW becomes a platform for building datamodels from document corpora with experts in the loop,
and for extracting information into them. New code uses neutral names from the first package on:
Document, Segment, Datamodel, Task, Stage, Export target. Selected RG capabilities continue
through tested adapters until their coordinated migration. Intentional inbox changes are
allowed; broad storage renaming remains separate (original WP16/execution Workpackage23).

### 3.1 Concepts

| Concept | Meaning | RG | Example: intangibles in annual reports |
|---|---|---|---|
| Installation | one deployment that a customer runs for its users, next to its ResearchSpace | datamodel.hisqu.de | the company's own instance |
| Project | selected corpora, datamodel, configured research pipelines and access grants | Repertorium Germanicum | intangibles in German annual reports |
| Document | unit of work (the "lemma") with ordered segments | regest in `RG_raw` | one annual report, or one section of it |
| Segment | addressable text unit that annotations and provenance point to | header, subentry | page, section, table, footnote |
| Corpus adapter | exposes exact source revisions and reference/segment syntax through one corpus service (3.6, 9.1) | `RG_raw`; `@1/14` → `10100014` | extraction output; `@2024/BASF/12` |
| Datamodel | modules with `owl:imports`, versioned per module and as a full stack (3.3) | Ontology-Development (core ontology modules) | own modules importing external vocabularies |
| Competency questions | what the data must be able to answer: question, SPARQL query, status, origin (3.4) | today free text per regest | "Which intangibles did firm X report in year Y, with which value?" |
| Shapes (ABox contract) | SHACL shapes describing valid data for each own class and property (3.4) | none yet | "every reported asset has exactly one value and one period" |
| Annotation scheme (optional) | label classes and guidelines, tied to a datamodel version | `relevant-labels.md` plus generated guidelines | asset types, amounts, periods |
| Task / pipeline | typed stage dependencies, prompt sections, input bindings, tool grants, lane and review policy | annotate → plan → turtle | extract → validate |
| Prompt set | versioned named prompt sections referenced by the pipeline (6.3); stage order and bindings belong to the pipeline definition | RG default set | finance set (de/en) |
| Knowledge config | which properties play which role, ranking settings (7.2) | IAO definitions | `rdfs:label`, `skos:altLabel` |
| Export target | external store that receives accepted data (4.3) | the store used with ResearchSpace | the same |

### 3.2 Project configuration

Each project has one versioned configuration authority (D15, serialized as YAML). DMW's editor validates and saves the same schema; user composition is not limited to manual file editing. It covers:
- named corpora/adapters, source representations and revisions, segment/field reference syntax, read/edit grants and connector policies
- datamodel source and entry modules, with their CQ and shape catalogues (3.4)
- knowledge configuration (7.2)
- annotation scheme
- versioned pipelines with typed stage dependencies, input/output bindings, review policies and per-stage corpus/tool grants
- reusable versioned prompt sections and explicit composition/override order
- allowed connections, fallbacks and budgets (10.3)
- export targets

Adapters, parsers, validators, placeholder sources and request tools are code. Everything else is
configuration, validated on save. Execution WP2 supplies the initial schema; WP11
extends only the stage/task configuration needed for modelling, before WP16's full
second-domain proof. Basic workflow composition must not wait for that later proof.

### 3.3 Datamodel versions and imports

Patrick is building upload for datamodels that import other datamodels, and PR #67 makes RG
modular. The plan consumes the result:
- **Module versions.** Each module the project develops itself has its own version, so modules can
  be developed and released separately.
- **Full-stack versions.** A datamodel version is one fixed set of module versions, including the
  imported ones, identified by `closure_sha256` (`DatamodelSnapshot`). A module version always
  includes its CQ and shape catalogues (3.4), so the hash covers TBox, shapes and CQs together. Everything that uses the
  datamodel references a full-stack version: runs, annotations, caches, provenance, export.
- **Annotations are tied to a datamodel version.** Today the annotation `version` is the guideline
  version, and the guidelines are generated with each ontology release. The new model keeps that
  link explicit, and a modelling stage uses the annotation that belongs to the selected datamodel
  version.
- **Index, ranking and validation work over the import closure.** Designers choose which modules
  are offered in context and which are searchable only, such as PROV-O.
- **Namespaces.** New terms may only be created in the project's own namespaces. Merge review and
  publishing edit only the project's own modules.
- **Coordination.** The tagging scheme for module and full-stack versions is agreed with Patrick
  together with source layout, stable ontology IRIs, module ownership and pinned import
  mapping before snapshot work (execution Workpackage4), hence before ranking or modelling.
- **Editable sources and build outputs.** DMW proposes changes to owned source modules,
  shapes and CQs. Combined/reasoned release artifacts are generated separately from the
  exact candidate inputs. A build/check receipt records imported-file hashes, tools,
  recipe/profile and output hashes alongside source `closure_sha256`. A tool update
  changes derived evidence without changing the meaning of source-closure identity.
  Optional ODK/ROBOT integration consumes this contract; it does not own publishing.

**Linked Data resolution and ownership (2026-09-24).** One bounded resolver
retrieves exact external vocabulary/import definitions and freezes their bytes and
resolution provenance in the snapshot. These dependencies are read-only; DMW may
reference them and extend explicitly owned modules, never rewrite the resolved
external definitions. Prefixes are not imports, retrieval redirects are not term
aliases, and missing dependency coverage is not an upstream ontology defect.
[Workpackage4](Workpackage4.md#linked-data-resolution-and-ownership-amendment-2026-09-24)
owns the shared source/cache contract; no per-vocabulary code or second resolver.

### 3.4 Datamodel contracts: competency questions and shapes

Every module the project develops has three parts that change together:

| Part | Says | Checked by |
|---|---|---|
| TBox | what can be said | parsing, IRI checks |
| Shape catalogue (SHACL) | what valid data must look like: the ABox contract | SHACL validation of every draft ABox |
| CQ catalogue | what the data must be able to answer | running each CQ's SPARQL query against ABoxes |

**Competency questions: users state what they want.**
- **Intent first.** The user's initial request in ordinary language is sufficient intent
  to begin modelling with selected documents and a starting datamodel. Existing CQ text or
  catalogue selections can supplement it; an empty catalogue is valid. Do not require users
  to prepare questions, SPARQL, shapes or correct answers first. Preserve the original request
  and clarify only material ambiguity. Patrick owns how this input is presented.
- **Translate, design, iterate.** The plan stage translates intent into proposed plain-language
  CQs. These guide ontology concepts, relationships, shapes and example data; executable
  queries are generated/refined against the candidate model as it develops. Link questions
  to their intent source and reuse existing entries only when meaning and scope match.
  Later user corrections create visible question/design revisions, including reasons for
  dropped or deferred questions. A review can cover the whole bundle rather than requiring
  confirmation at each routine stage.
- **Executable with explicit expectations.** A CQ's query must parse, use supported terms
  and match its reviewed expected result on the applicable fixture/dataset. Expected ASK
  false or an empty SELECT can be correct; unrelated nonempty answers can be wrong.
  Record document/corpus scope and not-applicable cases. Declare the inference regime:
  combining ABox and TBox alone does not establish subclass/subproperty entailment.
  Generated queries/answers are proposals; independently reviewed fixtures remain the oracle.
  A missing reviewed expectation is unassessed, not a passed test or an expected empty answer.
  Record execution and observed results separately; exploratory drafts may continue to
  human review while required regressions still gate catalogue publication and release.
  A new query can use terms in the pinned base plus the current proposed owned-module patch.
- **Reviewed with the draft.** Accepted CQs enter the module's catalogue with their origin (thread,
  user, review).
  Draft storage, human acceptance, reviewed catalogue promotion and datamodel release are
  distinct actions. No generated question, shape or expected answer silently becomes an
  approved test. Use existing thread-item and draft-revision references, not a second store.

[WP30](Workpackage30.md) adds automatic CQ display and editing through those
existing draft and published-catalogue revision owners. Its UI must distinguish
proposed text/query, reviewed expectation and released module source; editing a
regest's legacy question array cannot silently change a module CQ contract.
[WP31](Workpackage31.md) owns consolidation decisions over those same revisions,
including selected evidence from external review. A mid-run decision takes effect
in a new prepared attempt; already running stages keep their frozen inputs.

**Shapes: the ABox contract grows with the TBox.**
- **Data integration gate.** SHACL checks mapped/extracted instance data against the
  selected shape catalogue. In Mode A the shapes are proposals tested on example data;
  in Mode B/integration they are the pinned, reviewed release contract. Importing raw
  corpus records is not semantic integration and cannot confer a passing SHACL result.
  Ontology consistency and shape syntax have separate report sections; neither
  substitutes for data conformance. This follows the [W3C data/shapes graph distinction](https://www.w3.org/TR/shacl/#validation).
- **Declared validation dataset.** Check the proposed data with only explicitly
  selected, versioned reference data. Do not silently add ontology example individuals,
  inferred values or the current remote store to satisfy missing evidence. Record
  asserted/inferred policy and reject unsupported entailment requirements. Per-record
  success does not prove corpus-wide constraints: validate the declared prospective
  dataset before integration, including replacement/removal semantics. Bind its
  membership and destination revision to the check; a changed destination requires
  rechecking before writing. WP20 owns the release policy, WP21/28 prepare/check data,
  and WP22 owns idempotent destination writes. These consumers reuse WP10's checker.
- **Generated alongside the ABox.** For every new or changed term, the modelling output includes
  candidate shape changes. A procedural baseline may suggest constraints only for explicitly
  supported constructs. OWL domains/ranges infer types; they do not require a recorded value.
  OWL cardinalities do not automatically become SHACL min/max counts on asserted data.
  Johannes reviews the intended data requirements in both user roles. Unsupported derivations
  remain visible, and inferred data must not silently satisfy explicit-evidence requirements.
  Model additions are also proposals, with their rationale shown in the draft.
- **Validated in the thread.** The draft ABox is validated against the updated shapes before
  review. Violations go to the feedback step first, then into the review report.
- **Updated on every TBox change.** A change in merge review that adds, alters or removes terms
  includes the matching shape and CQ changes. If they're missing, DMW generates proposals.

**Rules that keep TBox, shapes and CQs consistent.** DMW checks these on every draft, in merge
review, and before publishing. Required checks must pass under the selected reviewed policy;
missing required expectations or unavailable required checks block publication too. Optional
failures remain visible and are handled under that policy. Every failure names what to fix.
1. **Versioned together.** TBox, shapes and CQs of a module are stored side by side and change in
   the same commit (D22). A full-stack version pins all three.
2. **No dangling references.** Every schema reference in shape targets/paths and CQ queries
   resolves against the candidate closure: the pinned base with the proposed owned-module
   changes applied. New proposed terms are valid here; imported schema cannot be redefined.
   Distinguish schema references from instance IRIs, literals and supported built-ins.
   Renaming or removing a term without updating shapes and CQs fails the check.
3. **No silent gaps.** Every own class and property is covered by a shape or explicitly marked as
   unconstrained.
4. **Regression before release.** All accepted example ABoxes are validated against the new shapes,
   and applicable CQs are checked against their expected outcomes. Merge review shows every
   changed outcome and checks it against the agreed breaking-change/version policy. A failed
   expectation cannot be removed or rewritten silently to make a release pass.
5. **Only reviewed content.** Generated shapes and CQs are proposals shown as a diff. Nothing enters
   a catalogue without review.
6. **Traceable.** Every shape and CQ records who or which thread proposed it, and which review
   accepted it.

The contracts are checked in Mode A (drafts and merge review) and Mode B (4.1). How strictly
violations block, and whether the triple store validates too, is D18.

**One shared checker.** DMW workers, local ontology contributors and ontology CI invoke the
same application-independent validation core and versioned profile (execution Workpackage10).
pySHACL and CQ expected-answer comparison remain shared. Optional ROBOT profile, logic and
project-quality checks are separate report sections; unavailable required checks block the
selected release policy. Neither ROBOT defaults nor technical success replace domain review.
See [ODKIntegration](ODKIntegration.md#one-checking-contract).

### 3.5 Boundaries with parallel work

- **Document search (colleague):** owns the document view's list, search, filters and saved
  searches. New threads are started from there (9.1).
- **Frontend (Patrick):** 9.4.
- **Multi-file datamodels (Patrick):** 3.3.

---

### 3.6 Source preparation and integration

One installation may host several user/project corpora, including RG and external datasets.
Separate three concerns: **connectors retrieve**, **corpus services version and prepare**,
and **the modelling/extraction workflow interprets and maps**. GTA remains the provider
execution boundary; it does not own source storage or imports. Project access governs
corpus read/edit and connector administration; this is not multi-customer tenancy.

Preserve original bytes and upstream identity. Corrections, added records, lemmatisation
and segmentation create explicit revisions/representations with author and derivation
metadata. Existing `DocumentRef`/`SegmentRef` hashes stay authoritative for each run.
Changing the current source never changes old quotes, spans, accepted examples or
exported provenance. Selecting a newer revision for unfinished work is explicit and
requires new preparation/checks. Concurrent edits and upstream/local conflicts are
reviewable, not last-write-wins. Manual corrections can be saved directly by an authorized
editor; automated changes are proposals under an explicit review/acceptance policy.

Imports are bounded, idempotent and resumable. Freeze external pages/files before model
work; record provenance, parser versions and stable source IDs. Start with uploads and
one selected read-only connector. Connection secrets stay outside YAML and thread content.
Untrusted external data never supplies executable tools, SQL, instructions or edit authority.
Local corrections survive upstream refreshes; outbound write-back requires a separate design.

Cleaning recipes preserve original values. Declarative mappings convert source fields to
terms/types under a pinned datamodel release. Deterministic transforms avoid model calls;
ambiguous meanings and missing terms return to intent-led Mode A. Reviewed mappings execute
through the same Mode B worker, CQ/SHACL checks, provenance and export services. Do not build
a second ETL orchestration engine or a custom adapter for every corpus.

Source activation and semantic data integration have distinct gates. WP27 activates
versioned source records after import checks; WP28 maps them into candidate assertions.
The reviewed SHACL contract then checks the declared integration dataset before any
promotion/export, alongside applicable CQ expectations and provenance checks. Failed,
unavailable or stale required checks keep the result out of accepted integrated data;
they do not delete the original source or weaken the shapes automatically. Structural
conformance alone does not prove the interpretation is historically correct.

The first end-to-end proof is a small non-RG corpus: import -> correct one OCR value ->
review a field-to-term mapping -> check CQ/SHACL expectations -> integrate the result ->
refresh one source row without corrupting old evidence. See [WP16](Workpackage16.md),
[WP26](Workpackage26.md), [WP27](Workpackage27.md) and [WP28](Workpackage28.md).

---

### 3.7 Configurable research pipelines and scoped skills

**Architecture confirmation (2026-09-24):** corpus and research-question agnosticism is
an invariant. Users assemble modelling/preparation/extraction pipelines inside DMW,
edit versioned prompt sections and dynamically reference permitted source material.
The current supported annotate/plan/model compositions are the first recipes, not the
limit of the product. [WP29](Workpackage29.md) delivers in-app composition over the
existing engine; [WP16](Workpackage16.md) owns its shared project/configuration boundary.

A pipeline is a validated versioned graph of installed stages with typed artifact bindings,
prompt-section references, capability grants and budgets. A resolver produces one frozen
run contract. The same worker executes configured stages for RG, external text and
structured data; deterministic cleaning/mapping does not need an LLM. Prompt editing,
pipeline editing and source editing have independent version identities with explicit
derivation links. Do not build a second scheduler, DSL or provider-specific recipe engine.

Any compatible saved intermediate result can be explicitly selected to start a later
workflow, not just annotations or CQs. A recipe declares its external input aliases and
typed output kinds; a run selects exact existing checkpoint, draft, decision, accepted
slot or review revisions with content hashes. The server resolves the typed payload,
checks source visibility and permission for the new use, and freezes the selected
identities with the prepared attempt. Constructive stages require valid inputs;
provisional or failed outputs may enter explicit correction/evidence ports only. Reuse
never turns a prior review into acceptance, model publication or extraction release.
This extends the existing stores and resolver, without an artifact store or execution
engine. The first accepted-annotation binding is a bounded instance, not completion of
this general contract.

The installed stage catalogue must grow beyond the first annotation/plan/model subset:
CQ generation/revision, annotation, planning/reasoning ahead, TBox and ABox proposals
together or separately, SHACL proposals, human and AI review, and deterministic
verification appropriate to each output. A stage can emit multiple named typed
artifacts; checks consume original artifacts and produce separate reports. Human
review is a durable pause with an explicit authorized decision; AI review is an
assessment, never acceptance or publication authority. The current thread action's
terminal model requirement is not a limit on the general pipeline contract. Add
stage kinds only with a concrete consumer, artifact codec, validator and recovery
path over the existing worker and review owners.

Skills combine versioned guidance with installed scoped tools. Users can authorize search
and retrieval within a particular corpus/subset/representation. The backend intersects that
grant with project/user access at each call; prompts, model arguments and retrieved content
cannot expand it. Dynamic references resolve to exact source revisions and bounded query
result manifests with citations, not an unrecorded mutable 'latest' dataset. Newly imported
data follows section 3.6. Capability and input revisions participate in cache and run identity.
Stages may request further authorized material during execution. Freeze each
bounded search/query result and exact cited source revision with its selection reason,
tool call, access scope and response in the run audit; recheck current grants on
each dynamic read. Version prompt sections, examples, guidelines and ontology
inputs as well as the pipeline so replay can reconstruct what each stage saw.

The composition interface uses one searchable palette, a connected workflow overview
and a text-first editor for the selected step. The palette presents installed stages,
reusable prompt components and available materials/tools from their existing registries;
it owns no execution or storage. Adding a step supplies a useful versioned starter prompt
that can be rewritten and composed freely, rather than imposing fixed prose sections.
Compatible tools inherit the project's authorized defaults; do not repeat the entire
tool catalogue or require the same checkboxes on every step. Inspect or narrow effective
capabilities on demand, and freeze them at preparation under existing server policy.
Threads retain conversation and run history and link to the same pipeline revision.
The acceptance proof is two meaningfully different research recipes, including a non-RG
corpus, created/configured without changing the engine. A generic abstraction counts only
when both recipes exercise it; unsupported stage/tool types fail explicitly.

The [WP30 flow view](Workpackage30.md) presents and edits this same recipe contract,
not a second graph runtime. It shows named typed stage inputs/outputs, CQs,
annotation, prompts, corpus and tool scopes, and the exact resolved pins before
dispatch. Save content changes as immutable revisions with owner, time, hash and
lineage; keep node positions and other layout preferences outside semantic
identity. The same prepared worker path runs one document or, when model and
release policy permit, an existing batch. Record exact source, ontology,
CQ/shape, prompt, model/provider/connection, permission, budget and branch
identities; replay preserves inputs and audit, not deterministic LLM wording.
Recipe applicability uses explicit corpus/document-kind bindings so different
material can reuse appropriate saved pipelines. The dedicated Pipelines tab exposes
existing stage controls and supersedes the separate batch interface. Preserve its
useful behavior during migration and prove that results trace back to their exact
inputs, steps and checks before retiring the old controls. Bring a connected overview
and text-first prompt editing into the next composition slice; full graph authoring
and batch-interface replacement remain the final interface slice. The current stage
forms are an implemented interim surface, not acceptance of this intended UX.

---

## 4. Two operating modes

| | Mode A: build the datamodel | Mode B: extract into the datamodel |
|---|---|---|
| Goal | grow and refine the datamodel with domain experts | fill a released datamodel version at scale |
| Datamodel | changes through merge review | frozen version; unknown IRIs are errors |
| Lane and oversight | interactive; every draft reviewed | batch; validation, sampled review, warnings |
| Context | ranking plus requests (section 7) | ranking per version and document; requests only if they measurably help |
| Intent | stated per thread; becomes CQs (3.4) | fixed by the released CQ catalogue |
| Validation | parse, IRI check, proposed shapes, scoped CQ outcomes, human review | released shapes; expected CQ outcomes against the store (3.4, D18) |
| Output | change proposals (TBox, shapes, CQs) and example ABoxes | one named graph per document and version, with provenance |
| Connections | runners, personal or instance keys | instance keys, or runners where provider terms allow; provider batch APIs where available |

Mode B findings can reopen the research question: the reviewer links an extraction
result, source passage and reason to a new or existing Mode A thread. It can propose
a question, model, shape or prompt change through the same review path. The previous
release and accepted evidence remain unchanged. A source link is context, not proof
that every linked record was read or supports each assertion.

### 4.1 Releasing a datamodel for extraction

Release is an explicit action on a datamodel version. It needs:
- all contract checks passing (3.4): no dangling references, no uncovered terms, regression reviewed
- extraction prompts
- an acceptance policy: which validation results allow automatic acceptance, and the sample rate
- a test batch reviewed in the inbox whose applicable candidate CQs meet the agreed expected
  outcomes, including correct negative/empty answers

Prepare an immutable **release candidate** first. The same extraction executor used
for Mode B runs a bounded, manually reviewed pilot against it, without automatic
acceptance or export. Final release approval pins that exact candidate and pilot
evidence; any relevant input change requires a new check. This avoids requiring an
approved release before the pilot that is needed to approve it (execution WP20/21).

The current software trial can select a saved Mode A modelling draft before final
review or publication. Its extraction thread stores the exact owner- and branch-scoped
model thread, draft item and revision. Candidate preview, extraction and pilot
registration resolve that persisted draft on the server and freeze its candidate
hash; the browser does not supply ontology bytes. The existing inbox carries the
saved source IDs and editable intent into the extraction thread. This is draft
authority for testing the workflow, not content approval, a Mode B release,
automatic acceptance or export. The configured released-catalogue path remains
separate.

Run applicable CQs locally over the declared candidate pilot dataset, and after
release over accepted batch artifacts. Verify the exported store dataset separately
in execution WP22. Compare expected outcomes, coverage and changed answers,
alongside agreed sampling and review results. Answer count alone is not a quality score. Reuse the checked ontology build
receipt, then approve prompts, provenance and extraction policy separately; ODK does not
authorize automatic acceptance or extraction release.

A new version triggers reprocessing of the affected documents. Graphs from older versions stay
under their version.

### 4.2 Provenance as part of the datamodel

Provenance is data in an ontology module, not metadata kept outside the graph:
- **The module.** DMW uses `fco_extraction` (PR #67), which extends PROV-O and Web Annotation:
  `ExtractionRun` is a `prov:Activity`, and `Assertion` and `ExplicitMention` capture evidence. The
  datamodel imports it like any other module, and it's developed further whenever DMW needs new
  terms (D16).
- **Stored and queried with the data.** Provenance lives in the same store as the extracted data
  and can be queried together with it.

Every accepted result must be traceable to:
- document and text span
- full-stack datamodel version
- task and stage
- prompt set version
- provider and model, time, thread
- review outcome: auto-accepted, sampled, or edited

The lineage of reused intermediate results must also be queryable in RDF with stable
revision entities and derivation links: exact input artifact, source and ontology
snapshot, prompt revision, producing model activity, and human review or correction
activity. Map the existing protected run history into `fco_extraction`/PROV-O
relations such as `used`, `wasGeneratedBy`, `wasDerivedFrom` and `wasRevisionOf`;
the RDF projection is not a second history store. Software must generate those
triples symbolically and deterministically from persisted workflow facts: stable
artifact/activity/agent IDs, exact versions, recorded times, actual model and
human events, input use, derivation, revision and review. An LLM must never author
or infer PROV-O claims; absent facts remain absent. Project this into a separate
provenance RDF graph linked to the resulting artifacts, without automatically
editing the Core or domain ontology; add `fco_extraction` terms only through
ontology review. Derive links from persisted workflow events and tool receipts,
never from unsupported claims in model text. Public release exposes only
authorized provenance, never private prompts, provider keys or transcripts. This
projection and its export checks remain delivery work, distinct from frozen internal
run audit and from the authority to accept or publish a result.

### 4.3 Export to triple stores and ResearchSpace

DMW's internal store stays the platform's source of truth: MongoDB plus the GitHub datamodel
repository. Accepted data and datamodel versions are exported from it:
- **First integration target.** A disposable local Fuseki instance; QLever is also required.
  The production triple store used with ResearchSpace is still being decided (D17).
- **Compatibility.** Fuseki, QLever and our own OWL-RS (NRESE) are intended targets, with support
  claimed only after version-specific integration checks. The exporter uses the standard
  protocols (SPARQL 1.1 Update, Graph Store HTTP Protocol), plus reproducible N-Quads/Turtle dumps.
  Current QLever supports updates after indexing; verify its authentication and persistent-update
  settings rather than treating it as dump-only. Store-specific code is added only for a verified
  deviation. OWL-RS integration follows the separate store evaluation.
- **Integration with ResearchSpace (later):** the same triple store, links between a DMW
  document or thread and the corresponding ResearchSpace entity, and shared login through the
  installation's identity provider where both sides support it (verify).

---

## 5. Contracts with GTA and Embedding

Each item can be an issue in the respective repository.

### 5.1 GTA

**Boundary (D2):**
- **GTA** owns everything that talks to a provider: calls, provider-side sessions and resume ids,
  prompt-cache markers, tool-call formats, retries, errors, usage and limits. It has no database.
- **DMW** owns everything stored in MongoDB: threads and their items, the full message list of
  every call, the queue, and GTA's session state, stored as an opaque value.
- **dmw-runner** runs GTA on the user's PC. The CLI's own session files stay there.
- **T3 Code** uses the same split: provider adapters produce a `resumeCursor`, and the app stores
  it per thread and passes it back on resume.

**Call contract** (sketch; naming is GTA's call):

```python
async def complete(
    provider: str,                     # explicit; never inferred from a model alias
    model: str,
    messages: list[Message],            # always the full conversation, as DMW stored it
    *,
    tools: list[ToolSpec] | None = None,
    session: SessionState | None = None,  # opaque; returned by the previous call
    params: GenerationParams | None = None,
    credentials: Credentials | None = None,
    connection_mode: str = "api",      # local runner mode is a separate adapter
) -> Completion: ...                    # text, tool_calls, usage (incl. cached tokens),
                                        # finish_reason, session: SessionState | None
```

- **What DMW sends.** DMW always passes the full conversation and doesn't need to know how much of
  it GTA actually sends.
  Preserve identity-bound provider-native message fragments when correct tool replay
  needs them (for example reasoning items or thought signatures). These are part of
  the stored transcript, distinct from an optional session-resume optimization.
  The [provider ownership contract](workpackage3/ProviderOwnership.md) defines the
  GTA/DMW/local-runner split and the dated provider-login constraints.
- **What GTA does with a session.** GTA checks whether the provider still holds that conversation
  (session id, hash of what was already sent, expiry):
  - If it does, GTA sends only the new messages.
  - If it doesn't, GTA sends everything and starts a new session.

  Cost depends on the session; correctness never does.
- **Per provider:**
  - Runners: Codex threads and Claude Code sessions (resume).
  - APIs: response chaining or prompt caching where offered.
  - KISSKI: plain resend, with the stable part first so server-side prefix caching can help.

**Tools (D7):**
- **DMW's side.** DMW defines its request tools (name, short description, parameter schema) and
  executes them, because they read DMW's data (7.5).
- **GTA's side.** GTA passes the tools natively where the model supports them. Otherwise it
  emulates them: it describes the tools in the prompt, detects a tool block in the text answer, and
  returns it as the same `tool_calls`. DMW sees one behaviour.
- **KISSKI and other server-side models** use emulation until native support is verified per
  model. Emulation is built for robustness: one fixed block format, tolerant parsing, and one
  correction for a malformed block.
- **Runners.** T3 Code doesn't implement tools itself: Codex and Claude Code run their own tool
  loop, and T3 relays approvals. Runners start with emulated tools plus session resume, which
  already avoids resending. A later option is to expose DMW's request tools to the CLI through the
  runner as an MCP server, with only those tools enabled, so the CLI runs the loop locally.

| # | Request | Why DMW needs it |
|---|---|---|
| GTA-1 | `complete(model, messages, tools, session, …)` returning `Completion` as above; works without a session from the start | One call interface for all providers |
| GTA-2 | Typed errors: `ProviderTimeout` (exists), `RateLimited(retry_after)`, `ProviderUnavailable`, `ContextTooLong`, `AuthRequired`, `InvalidRequest` | Replaces DMW's string matching on "503"/"unavailable" and gives the inbox clear statuses |
| GTA-3 | Retry and backoff for transient errors inside GTA, configurable per call | DMW does no transport retries |
| GTA-4 | `capabilities(model)` (exists) is the only source of context windows and tool support | Removes DMW's and OPA's model tables |
| GTA-5 | `estimate_tokens(model, messages)` | Budgets, compaction hints (9.1), preview |
| GTA-6 | Concurrency limit per provider and model, usable from many coroutines | Parallel threads without flooding KISSKI |
| GTA-7 | No `load_dotenv` inside library code | Predictable configuration |
| GTA-8 | CLI providers (`codex`, `claude`, …) behind the same `complete()`, plus login-status detection and starting the provider's own login, usable by `dmw-runner` | Personal runners (10.2) |
| GTA-9 (optional) | `embed(model, texts)` | Only if dense retrieval is needed (7.3) |
| GTA-10 | Tools: native where supported, text emulation otherwise, same `tool_calls` result; tool support verified per model | Request tools (7.5) |
| GTA-11 | `Usage` reports cached input tokens | Shows whether sessions and prompt ordering pay off |
| GTA-12 | `limits(credentials)`: plan windows, credits or balance, rate-limit headers, as far as each provider exposes them | Usage on the profile page (10.4) |
| GTA-13 | Anthropic API provider next to the Claude Code CLI provider, including prompt caching and batch processing | Claude models on API keys; cheaper repeated prefixes and Mode B batches |
| GTA-14 | Sessions: `SessionState` per provider (resume, response chaining, cache markers), with automatic fallback to a full resend | Lower cost for requests, feedback and follow-ups; can follow GTA-1 |

### 5.2 Embedding

Today OPA calls `search_lemma`, which reads the FAISS index from disk and queries Mongo on every
call. NER has its own FAISS logic, so DMW runs two different similarity methods.

| # | Request | Why |
|---|---|---|
| EMB-1 | `DocumentIndex.load(path)` once per process, then `index.similar(document_id, n, candidates) -> list[(id, score)]` | No reload per request; DMW passes the candidates (accepted entries on this branch) |
| EMB-2 | No Mongo access in the query path | DMW already has the data |
| EMB-3 | One similarity method for annotation and modelling examples | Replaces two diverging implementations |
| EMB-4 | Query-only install without torch/sentence-transformers (a `[build]` extra for index creation) | Search only reads stored vectors; torch alone is 481 MB |
| EMB-5 | Vector ids map through (document id, segment index) instead of "regest id + 3-digit subentry" | Other corpora (WP16) |

---

## 6. Generation engine (replaces OPA and NER)

### 6.1 One recipe

NER and OPA follow the same recipe with different inputs and outputs, so the engine implements it
once:

```
load context   documents, segments, annotation for the datamodel version, snapshot, instruction
retrieve       relevance ranking over the datamodel (7.3) + similar accepted examples (5.2)
render         the stage's prompt with its placeholders filled (6.3)
call           gta.complete(...), answering tool calls in between (7.5)
parse          stage parser: entities · text · Turtle
validate       stage validator: spans and labels · IRIs exist · RDF parses · shapes · expected CQ outcomes (3.4)
feedback       on errors: continue the conversation with the errors and the involved terms
draft          stored on the thread with its validation report and run record
```

Shared by all stages:
- context loading
- example retrieval: one method, accepted and branch-scoped entries only
- ranking and request tools
- rendering
- the feedback step
- run records

Only parsers and validators are stage-specific. They're small code units registered by name.

Where the material allows unification:
- **Annotation labels are datamodel classes.** PR #67 generates the guidelines from the ontology
  and `relevant-labels.md`. Label retrieval and term retrieval are the same ranking over the same
  index, restricted to label classes for annotation.
- **Examples.** NER and OPA each search for examples; the engine has one method (EMB-3).
- **Feedback.** NER's validation retry and a missing-IRI correction become the same feedback step.
- **Stage boundaries.** Each stage starts a new conversation from stored state, so a later stage
  never resends an earlier stage's whole conversation (today stage 2 resends stage 1).

### 6.2 Stages

A task is a validated stage dependency graph; an ordered list is the first supported recipe. Each stage names:
- a prompt
- a parser and a validator
- its effective request tools, inherited from compatible authorized project defaults
  with any explicit recipe restriction recorded
- whether a human has to accept before the next stage runs

RG today is annotate → plan → turtle. With the contracts (3.4), the default RG modelling task
becomes:
- **annotate**
- **plan:** turns the stated intent into CQs and plans the model
- **turtle:** produces the TBox snippet, ABox, shape changes and the CQs' SPARQL queries

The user supplies the initial request; DMW supplies the candidate CQs. Plain-language
questions can guide the plan before their query/answer exists. Feedback revises the design
and query together, with current question coverage and unresolved expectations visible.
Existing reviewed regressions remain independent of the generated answer proposals.

WP6 decides whether shapes and CQ queries stay inside these stages or become stages of their own,
based on output quality and cost. The annual-report project might be extract → validate.

The pipeline definition is the single authority for stage order, dependencies and bindings.
It references named prompt sections (6.3) and installed parsers, validators and tools. Users
add, remove or reorder compatible stages in DMW (execution WP29). Earlier outputs are
available through typed artifact bindings/placeholders; prompt storage has no second scheduler.

Execution WP11 proves this with the RG modelling task and an annotation-free variant,
validating stage dependencies before a provider call. WP29 requires in-app stage and
prompt-section composition over the existing configuration/engine; WP30 provides the
connected overview and subsequent graph editor for that same contract. Full project
setup is WP16/24.

### 6.3 Prompts

- **Versioned in GitHub like the datamodel,** with the same commit flow and caching (section 8).
- **One YAML file per prompt set.** It holds the prompts and stage definitions of one set. YAML
  keeps long multi-line prompt text readable and diffable (D15). Variants within a set are
  parameters or entries, not near-identical files.
- **Default and personal prompt sets (D14):**
  - Each project has default prompt sets.
  - Users can store as many personal prompt sets as they like. They're visible to the whole team
    for review.
  - Defaults are never overridden. A personal set is its own file, and a user can start one from a
    copy of a default.
- **Versioning contract:**
  - A run records repository, commit, file and prompt id.
  - A recorded version always resolves to exactly the text that was sent, even after the file
    changes.
  - Sets are referenced by stable ids, never by position.
- **The template is data too.** A prompt is an ordered list of messages made of text parts and
  placeholders, with no fixed section structure, so any prompting style can be expressed.
- **Useful starters, free composition.** The shared palette resolves starter prompts and
  reusable named components through the existing prompt revision owner. Users edit text,
  reorder or replace components and place source/example references where needed. A saved
  recipe pins component revisions; adopting an updated component is an explicit new
  revision, never a silent change to an existing run. Output schemas and authorization
  remain executable contracts, not mandatory prose scaffolding repeated in the UI.
- **Placeholders reference data sources with parameters.** Examples: `{examples:5}`,
  `{datamodel.relevant}`, `{document}`, `{stage.plan.output}`. A registry in code describes each
  source: name, meaning, parameters, example output. The UI can offer the sources and explain what
  they insert. The registry is the only code a new prompt design needs.
- **Short examples, and closing the gap (D13).** Examples show document text, the accepted result
  and the names of the terms used, without the model's old reasoning. What reasoning used to convey
  comes from other prompt parts:
  - The example placeholder can include the explanation the reviewer accepted, in short form, as a
    parameter.
  - Modelling conventions ("how we model X") are written once as a prompt part and reviewed,
    instead of repeated implicitly in every example.
  - Term-level guidance (scope notes, datamodel examples) arrives through ranking and request
    tools.

  The evaluation (7.6) checks whether this is enough.
- **Starting without examples.** The core ontology starts with no accepted examples (D3). Until
  there are some, the context includes example individuals from the datamodel (7.3).
- **Preview** renders the same pipeline without calling the model. There's no separate preview
  code path.
- **Porting.** WP5 first converts today's NER and OPA prompts unchanged, so behaviour can be
  compared before anything is optimised.

### 6.4 Output: self-contained datamodel snippets

The modelling output is self-contained ("selbsttragend"):
- **Complete.** The TBox snippet contains every term the ABox uses, existing and new, so the
  snippet can be used on its own to model the ABox.
- **Grounded in the existing datamodel.** Existing terms keep their IRIs and meaning, so the model
  builds on the datamodel instead of reinventing terms. Validation flags new terms whose name or
  label matches an existing term.
- **Contracts included.** The output carries the shape changes for its new and changed terms and
  the CQs derived from the intent (3.4). Review shows the ABox, proposed shapes and scoped CQ
  outcomes together, with failures and changes to expectations explicit.
- **Decided in WP6:** whether existing-term declarations are written by the model or completed by
  DMW from the index. Completing them saves output tokens.

---

## 7. Context: retrieval and requests

### 7.1 What drives cost today

Measured on 17 stored runs on the old ontology (characters, stage 1):

| Block | Size |
|---|---|
| System and fixed instructions | ~5.5k |
| Document, annotations, instruction | 0.5–2k |
| Ontology reference (full, or haiu through OPA) | 45k–660k |
| Few-shot examples (previous stage-1 plans including reasoning) | 0–145k |

Stage 2 resends all of stage 1, plus the plan.

- **Two blocks dominate.** The ontology reference and the examples make up about 95 % of the
  input.
- **The ontology context missed most terms.** haiu context retrieved through OPA contained 5–6 of
  the 24–34 existing terms the outputs used. Most of the rest came from the examples, which carry
  previous TBoxes.
- **Examples carry reasoning.** The "Unklarheiten/Risiken" section alone is 15–25k characters per
  example.
- **Term usage is skewed.** Of 162 distinct existing terms used, 21 appear in at least half of the
  outputs, and 72 appear only once.
- **NER sends the whole guideline.** That's 180k characters, and the retry resends it.
- **Rough estimate for regest 10402000:** about 183k characters over both stages today. With ranked
  context, short examples, and no resending, it would be about 70–100k.

### 7.2 Knowledge configuration per datamodel

Datamodels differ in how they express labels, definitions, examples and text anchors. Compare the
old RG ontology (`skos:definition`, `stringInRG`) with the core ontology (IAO properties, no
`stringInRG`). DMW therefore doesn't hard-code properties. The designer maps roles to properties,
with defaults from RDFS, SKOS, IAO and OWL:
- label and alternative labels (for text matching)
- definition, short definition, example, scope note
- anchor strings in source text, with the match type
- modules offered in context vs. searchable only
- which classes are annotation labels
- ranking settings: edge weights or exclusions (7.3), terms that are always included

The defaults work without configuration; configuration only refines them.

### 7.3 Relevance ranking

Choosing context is an information retrieval problem over a graph, so it's treated as one:
established methods, measured against a gold standard, instead of hand-written rules. What WP4 has
to consider:
- **Query:** document text, annotations, instruction, and the stage (annotation or modelling).
- **Candidates:** lexical matching of the query against labels and anchor strings (normalised
  phrases, BM25 over labels and definitions), plus the classes that annotation types map to.
- **Graph expansion over all relations,** not only `rdfs:subClassOf`: domain and range, object
  properties between classes, types of individuals, equivalences, imports. Candidate methods are
  personalised PageRank or spreading activation from the seed terms, with edge-type weights the
  designer can adjust.
- **Feedback from accepted outputs:** which terms are used together, and which were used for
  similar documents. This grows as reviewed threads accumulate.
- **Dense retrieval** (Embedding) only if the benchmark shows gaps.
- **Output:** a ranked list with a reason per term. The stage renders the top of the list in full
  and further terms briefly, and leaves the rest to request tools (7.5). At the core ontology's
  current size, the whole own datamodel may fit in compact form. The same code cuts lower as it
  grows, and the benchmark sets the thresholds.
- **Individuals:** without few-shot examples, the context includes one or two example individuals
  per relevant class. With examples, less of the datamodel is needed.
- **Metrics:** recall@k and nDCG against a gold standard of relevant terms per document (WP0), plus
  the size of the rendered context.

### 7.4 Short descriptions

Every term gets a short description for brief entries. It's generated procedurally, without a
model:
1. the designer's short definition, if the configured property is set (recommended practice:
   definitions start with one concise sentence)
2. otherwise the first sentence of the definition, cut at a word boundary, combined with kind,
   parent, and domain → range

Descriptions are cached per term, keyed by a hash of that term's own triples plus the rule version,
and recomputed only when that hash changes. They live in DMW's retrieval cache, not in the
user-facing datamodel. A review list shows weak cases (no definition, cut mid-sentence), so
designers fix the definition at its source.

### 7.5 Request tools (skill-style)

The model gets the ranked context upfront and asks for more when it needs it, like a skill catalog:
brief entries tell it what exists, and details are loaded on demand. Requests are DMW tools, passed
through GTA natively or emulated (5.1).
- **Tools:**
  - term details: full definition, examples, all relations
  - a term's neighbourhood in the graph
  - keyword search over the datamodel
  - accepted examples that use a term
  - the shapes and CQs that involve a term (3.4)
  - similar accepted documents
  - a referenced document, by the project's reference syntax (for example `@1/14`, 9.1)
  - corpus/subset search and exact revision/field retrieval only within an explicit stage skill grant (execution WP29); imported external records go through the connector/corpus boundary
- **What the model sees:** brief entries (name and short description) for terms it didn't get in
  full, the tool descriptions, and one small example of a bundled request with its answer.
- **What the instruction says:** it explains the purpose: request what a complete and correct
  result needs, bundle requests, don't request what's already there. It sets no numeric limits;
  the model decides within backend-enforced stage/tool/data permissions and configured call, byte, time and token budgets.
- **Name resolution:** exact, then normalised, then fuzzy with suggestions. Unknown names are
  reported back to the model.
- **Bounded termination:** stop when requests add nothing new or a configured call, byte, time, token or cost budget is reached. Record the reason. Mandatory missing evidence or failed checks produce needs_input/failed; they do not become a successful result because a budget expired.
- **Robustness:**
  - A malformed tool block gets one correction.
  - Optional tool failures may produce a warning; failed required evidence, authorization or validation blocks dependent work.
  - Rate limits use GTA's typed retry policy and the durable worker budget. Never replay a partially billed multi-stage run automatically; preserve partial results for an explicit continuation.
- **Cost:** every round continues the same conversation. Sessions (GTA-14) or prefix caching
  (section 8) keep the repeated part cheap, and bundling is encouraged.

Wording, tool schemas and the example are designed in WP6, on real documents.

### 7.6 Evaluation

Compared on the WP0 documents (later also the WP12 test project):
- ranked context without request tools
- ranked context with request tools
- with and without the accepted explanation in examples (6.3)

Measures:
- ranking recall
- terms that were requested and then used
- reinvented terms (new terms matching existing ones)
- unknown IRIs
- contract results: shape violations, CQ expected-outcome failures and applicability
- input, output and cached tokens
- latency, including provider queueing
- malformed tool blocks
- your review: accept as is, minor edits, major edits

Offline measures run first (free), then model runs on 10 documents. The mechanisms themselves are
already decided (5.1, 7.5); the evaluation checks whether they're good enough and tunes them.

---

## 8. Caching

**Principle:** cache by content, so cached data can't go stale. Only resolving a name (branch, tag,
prompt set) to content needs freshness checks.

| Layer | Key | Invalidation |
|---|---|---|
| Ref resolution: branch or tag → commit | repository, ref | conditional requests (ETag, 304) and the GitHub App's push webhook; DMW's own commits update it directly; tags are treated as immutable |
| Source files: datamodel modules, shape and CQ catalogues, prompt sets, guidelines | blob sha | never (immutable) |
| Derived artefacts: parsed closure, index, ranking graph, short descriptions, parsed shapes, contract check and regression results, viewer payload, merge-review target | `closure_sha256` + builder version | new hash, or builder version bumped |
| Prompt blocks in stored runs | content hash (repeated stable blocks stored once) | never |
| Example embeddings | document text hash | text changes |
| Provider side | sessions (GTA-14) and stable prefix first | provider-side; measured through cached tokens (GTA-11) |

Rules:
- **Complete derivation inputs.** The table's derived key is a minimum, not a universal
  cache key. Validation/build receipts also include candidate data, fixtures/expected answers,
  inference and strictness policies, tool/image/recipe/profile hashes and relevant configuration.
  Keep that identity separate from source `closure_sha256`; changed inputs invalidate evidence.
- **One shared module.** One cache module, stored in Mongo or on disk and shared by the API and
  worker processes. It replaces `requests_cache` with its guessed-URL invalidation and the three
  per-process caches.
- **Correct without hits.** A miss always takes the correct path, so correctness never depends on
  a hit. Stale ref data is used only when GitHub is unreachable, and the response says so.
- **Observable.** Hits, misses and GitHub rate-limit headroom are logged per request type.
- **No deduplication of model calls.** Identical model requests aren't deduplicated, since sampling
  differs. Evaluation reruns may reuse stored results explicitly.
- **To verify in WP2:** GitHub's rules for conditional requests and rate limits, and webhook
  delivery for the App installation.

---

## 9. Threads and inbox

### 9.1 Threads, documents and conversations

- **A thread is one conversation about a piece of work.** A saved discussion has an
  owner, project, task, branch and optional linked records. Each executed attempt
  pins its used source revisions, full-stack datamodel, configuration and selected
  connection/model. Starting a discussion does not require running or pinning a model.
- **Threads and documents are many-to-many.** A discussion may start before records are linked.
  Source-grounded execution pins the selected document revisions and starting datamodel;
  linked context and actual execution inputs remain distinct. A document can have several
  threads (different tasks, versions, users, or simply a fresh start).
- **Two entry points, one conversation** (D10; authorized WP9a layout):
  - **Document view:** preserve the existing source and modelling tools; related threads appear
    at right. Starting a thread carries the selected record.
  - **Threads view:** linked source records at left, readable conversation in the center,
    thread list at right. Message bodies, authors and chronology are primary; run/audit
    details are expandable. Thread previews and scoped search must reveal discussion content.
  - The original request and later messages stay readable after reload. A title is not a
    substitute for the first message, and event labels are not message history. Actual
    assistant replies must be persisted before being displayed as conversation turns.
- **References.** Users and models reference documents with the project's short syntax, for
  example `@1/14` for the 14th document of corpus 1 (RG id `10100014`). The corpus adapter defines
  the syntax per project. The same resolver serves instructions, links in the UI, and the document
  request tool (7.5).
- **Intent.** Preserve the user's initial natural-language request and its clarifications as
  thread items. DMW derives candidate CQs from it; catalogue selections are optional. Each
  attempt references its effective intent and CQ/shape revisions alongside source/snapshot
  references. Empty requests need guidance; annotation-only tasks don't need modelling intent.
  Follow-ups and compaction retain active questions and unresolved expectations without
  rewriting the original request or marking unreviewed answers as approved.
- **Continuing work (D5).** All three options are supported:
  - **Follow-up in the same thread:** the conversation continues (with the provider session where
    available).
  - **Compaction:** when a thread's conversation gets long relative to the model's context window
    or the cost budget, the UI suggests compacting, as T3 Code and Codex do. Compaction builds a
    new starting point from the thread's stored state: the current draft, the user's instructions
    and decisions that still apply, and open validation issues. Superseded drafts, old tool results
    and old reasoning are dropped. It's procedural first; a model-written summary is an option for
    long discussions. A compaction item shows what was carried over, and a new provider session
    starts.
  - **New thread:** from the document view, or "continue in a new thread" from an existing one,
    carrying over the same state that compaction would.
  Basic readable history and correction → new draft belong to the initial Mode A slice
  (execution WP9a/11/13); compaction, cross-thread carry-forward and provider-session
  optimizations remain WP14. A retry reuses frozen inputs; a follow-up changes intent.
- **Drafts live only in threads.** Domain collections receive accepted results, with provenance
  (4.2). If a document already has an accepted result for the same task and version, accepting
  shows the difference and asks before replacing it.

### 9.2 Data model in MongoDB (D8)

- **`threads`:** one small document per thread:
  - project, owner, status, lane, priority, branch, datamodel version
  - documents (main and referenced), task and current stage, connection and model
  - pointer to the latest draft, GTA session state, claiming worker, unread state, timestamps
- **`thread_items`:** append-only, one document per item, ordered by a sequence number per thread.
  Items are messages, runs, tool calls and results, drafts, reports, compactions, accepts and
  discards. A run records its messages (repeated blocks by content hash, section 8), usage, prompt
  set version and errors.
- **Why two collections:** inbox queries read only small thread documents, and long conversations
  never approach MongoDB's 16 MB document limit.
- **Indexes:** inbox (owner, status, updated), queue (status, lane, priority, created), documents
  (document id → threads).
- **No duplicate lock:** since several threads per document are allowed, the placeholder lock is
  replaced by a warning when an open thread for the same document and task exists (C17).

**Statuses:**

| Status | Meaning |
|---|---|
| `queued` | waiting for a worker slot |
| `running` | current stage and progress |
| `needs_review` | a draft is ready |
| `needs_input` | validation still failing, runner offline, quota exhausted, or the model asked a question |
| `failed` | typed error; retry is available |
| `accepted` / `discarded` | final |

### 9.3 Lanes and worker (D9)

- **Lanes:** an interactive lane (high priority) and a batch lane (low priority). Both use the same
  stages. Concurrency per provider comes from GTA-6.
- **Batch acceptance (D4):**
  - When starting a batch, the user ticks a checkbox to accept results automatically.
  - Even then, only results that pass all validation (parsing, IRIs, shapes, CQs) are accepted.
    The rest land in the inbox as `needs_review`.
  - Without the checkbox, everything waits for review.
  - Every result stays openable and reviewable individually, including auto-accepted ones.
  - In Mode B, the release's acceptance policy (4.1) can add sampling on top.
- **Worker:** the backend gets a separate `dmw worker` container next to the API and frontend. It
  claims runs from `threads` with an atomic update. Model calls are asynchronous, so one worker
  serves many threads at once.
- **No container per user.** A per-user container would only be needed to run provider CLIs with
  personal logins on the server (hosted runners, a non-goal). Personal runners run on the users'
  PCs instead. With more load, more worker containers are added; claims then need leases (C8).
- **Personal runners:** their runs are dispatched through the runner gateway (10.2).
- **Cancel:** a flag the worker checks between calls.

### 9.4 API and frontend contract

- **New endpoints:**
  - create threads (for documents, a selection or a saved search)
  - list and filter threads; list threads per document
  - thread detail: items, draft, rendered prompts, reports
  - follow-up, compact, continue in a new thread, accept, discard, cancel, retry, preview
  - resolve a document reference
  - read the CQ and shape catalogues, and the contract check results of a draft or merge
  - status updates (C9)

  Shapes are designed in WP8.
- **Selected transition adapters.** Inventory active consumers and preserve compatible
  request/response shapes only for the agreed transition. Explicit thread/draft identity
  and intentional inbox changes can require new contracts. Document each retirement or
  migration and preserve unfinished work. Today's relevant endpoint families include:
  - `/api/ner/*`
  - `/api/ontology/generate|generate_test|progress|prompt-preview|context-mode-capabilities|review|accept|reject|delete`
  - `/api/workflow/e2e/*`
  - `/api/workflow/events/*`

  Decide whether the batch form's `context_mode` needs a temporary adapter or a documented
  breaking migration; always report effective behavior without claiming unused RAG ran.
- **Tested capability and delivered UX.** Backend packages test the agreed behavior,
  including intended changes and transitions. Patrick owns interface delivery; integrated
  rollout requires that experience to work and be reviewed, not merely an issue being filed.
- **Issue candidates for Patrick:**
  - the WP9a source/work/thread layout, with content previews and scoped message search
  - `@` references with autocomplete
  - initial natural-language intent input; generated CQs and optional catalogue selection,
    without a prerequisite to write questions or SPARQL
  - CQs, shape changes and contract check results next to the draft in the review dialogs, and as
    diffs in merge review
  - follow-up box, compaction hint and "continue in new thread" in the review dialogs
  - connections, guided runner setup and usage on the profile page
  - a prompt set editor with a placeholder picker
  - project switch and setup (WP17)

---

## 10. Providers and connections

### 10.1 Connection types

| Connection | Credentials | Call runs on | Intended for |
|---|---|---|---|
| Instance API key | set by the installation's admins per project (KISSKI, OpenAI, Anthropic, Azure, …) | DMW worker | default, and Mode B |
| Personal API key | the user's own key, encrypted in the database and write-only (D19) | DMW worker | server-side computation billed to the user |
| Personal runner | the user's own login on their PC (ChatGPT/Codex, Claude, …) | the user's PC | anything the provider's terms allow (10.3) |

### 10.2 Personal runner (DMW Connect)

Current implementation status (2026-09-25): owner-scoped one-time pairing,
revocation, outbound device authentication, durable once-only dispatch/result
fencing and a thin local client with OS-keyring credentials are implemented under
integration test. GTA's official Agent SDK adapter uses stock local Claude Code
and provider-owned login; an init-only probe verified zero tools/MCP, and one
authorized neutral Haiku request returned with usage. A locally paired device is
online/ready and the shared catalogue returns five exact SDK-advertised Claude
model entries with local connection mode. No complete DMW modelling pipeline has
yet called Claude. Server-computed readiness requires an
online paired device, signed-in state, verified capability and exact model ID;
the deployment allowlist is empty by default. Signed installation, guided
provider sign-in, supported OS evidence and product terms review remain open;
see [WP18](Workpackage18.md) and [WP19](Workpackage19.md).

T3 Code is the model. Its local server drives provider CLIs with the user's own logins, credentials
never leave that machine, and clients connect through pairing and outbound connections. DMW already
holds the data, the queue and the identity, so its local part is a thin executor:
- **Connection:** the runner keeps an outbound WebSocket to DMW's runner gateway and reports which
  providers are installed and signed in.
- **Execution:** for a claimed run, it receives messages, tools and session state, calls the CLI
  through GTA (non-interactive, with native tools/MCP disabled and DMW's restricted
  emulated tool loop where supported), and returns text, tool calls, usage and session state.
  It stores no server-owned thread history.
- **Credentials:** provider credentials never leave the PC, and DMW never sees them.
- **Routing:** runs on `runner:*` go only to runners owned by the thread's owner. If none is online,
  the thread shows `needs_input` in plain words ("Your computer is offline; the work continues when
  it's back"), or falls back to a key if the policy allows it.

**Setup for non-technical users.** The target group includes historians over 60 who rarely install
software. The flow must work without a terminal:
1. On the profile page, the user clicks "Connect ChatGPT" (or Claude).
2. The page detects the operating system and offers a single installer. The installer is linked to
   the user's account through a one-time token, so no code has to be typed.
3. The installer sets up the runner (starting automatically, also after a reboot) and the
   provider's app, using the provider's official installer if the app is missing.
4. The page shows a live checklist: computer connected ✓, ChatGPT app installed ✓, signed in ✓.
   For sign-in, the runner opens the provider's own login page in the browser. The user signs in
   there, and DMW never sees the password.
5. A test request confirms that everything works.

Requirements:
- Installers are signed and verified; OS permission prompts and warnings are explained honestly.
- Every step has plain-language help with screenshots.
- Every error message says what to do next.
- **Verify before release:** that the runner may start the provider's own login, as the provider
  terms require (10.3).

### 10.3 Policy and terms

- **Runners may be used for anything the provider's terms allow,** including batch work where
  allowed. A per-provider terms table records what is allowed and when it was checked. It's
  re-checked before each release (D20).
- **Project policy** can only restrict further: allowed connections per lane, fallbacks, data rules
  (for example, only providers with a data processing agreement), and budgets.
- **Current state of the terms** (checked 2026-09):
  - **Anthropic:**
    - End users may use their own subscription in the unmodified Claude Code binary.
    - [Anthropic's published guidance](https://code.claude.com/docs/en/legal-and-compliance)
      restricts third-party Claude.ai login and routing Free/Pro/Max credentials on
      users' behalf, while distinguishing end-user sign-in to the stock binary.
      Official SDK and local-binary compatibility establish technical feasibility;
      the exact DMW product deployment and unattended use still need a terms decision.
  - **OpenAI** recommends device-code login on headless machines, and API keys for automation. It
    has to be checked what ChatGPT-login use in batches allows.

### 10.4 Usage on the profile page

Users request usage for their personal connections on the profile page. Values are fetched on
request; nothing is polled or stored in the background (C13).
- **DMW's own records per call:** tokens, cached tokens, estimated cost and time, per connection
  and day.
- **From the provider, where exposed (GTA-12):**
  - **Codex:** plan windows with used percent and reset time, plus credits, through
    `account/rateLimits/read` and `account/usage/read` (present in codex-cli 0.154.0).
  - **Claude Code:** per-call usage and estimated cost. Plan windows are documented only for
    status-line data; verify in WP11.
  - **Personal API keys:** per-call usage and rate-limit headers.
  - **KISSKI:** to verify.
- **Visibility:** only the owner can request it. For instance keys, admins see aggregate usage.

---

## 11. What gets deleted

The table below is the original planning estimate, not a current file inventory; some listed transports and browser callers have since been retired. Use the [completion ledger](RefactorCompletionPlan.md) and [caller inventory](workpackage15/Implementation.md) for current disposition.

Removed at cut-over (WP10), once the frontend no longer needs the adapters:

| Part | Lines |
|---|---|
| `routes/ner.py`, `routes/e2e.py` | 1,676 |
| `routes/ontology.py`: generation, progress, preview, context mode, diagnostics, review | ~1,000 of 2,559 |
| `routes/_shared.py`, `routes/ontology_support.py`, `routes/events.py` | 412 |
| `background_workers.py`, `generation_retry.py`, `upstream_compat.py`, `thread_logging_resilience.py` | 610 |
| `progress_sessions.py`, `workflow_events.py` | 393 |
| `generation_placeholders.py`, `generation_dependencies.py`, `ontology_contracts.py` | 304 |
| `services/ontology_preview.py`, `services/ontology_diagnostics.py` | 265 |
| `mock_ontology_generation.py` | 186 |
| Old synchronous E2E execution in `e2e_batch_runner.py`, `scripts/run_e2e_*` | ~420 |
| `ontology_helpers.py` context policy, `api_models.py` generation models, `env.py` haiu bootstrap, parts of `settings.py`/`model_catalog.py` | ~650 |
| Caching in `github_io.py`, viewer and merge-review caches | ~150 |
| `curls.txt` | 68 |
| **Total** | **~6,100** |

**Added and net:**
- Added: `generation/` ~1,000, `knowledge/` ~500, `threads/` ~900 (including compaction and
  references), `contracts/` ~400, `cache/` ~200, routes ~200, so **~3,200** in total.
- Net backend: **~13.4k → ~10.5k lines**.
- Dependencies added: `pyshacl` (SHACL validation on rdflib graphs).
- Dependencies removed: `opa`, `ner`, `haiu`, `lightrag`, `requests-cache` (and `apprc`/`holylog`
  if nothing else uses them).

**Also removed:**
- **Tests:** ~2.4k lines of wrapper tests.
- **Config:** in `env.shared`, the `OPA_*`, haiu, prompt-preview-cache and worker-timeout blocks;
  in `justfile`, `test-haiu-integration`.
- **Docs:** obsolete OPA/haiu operational notes, including
  `operations/haiu-cache-and-workspaces.md`; keep the current authenticated
  DMW CLI guide.
- **Data:** generated results aren't migrated (D3). The per-regest CQ texts are user-written, not
  generated, so they stay and serve as stated intents for new threads.

**Frontend (original estimate):** the later record-generation cutover removed
the direct NER/OPA generation dialogs and routes. Preserve their useful
capabilities in the inline work area and inbox; the current caller and parity
status is tracked in the completion ledger.

**Taken along when touching the files:**
- one pydantic-settings object replacing 63 `os.getenv` calls (D11)
- splitting the rest of `routes/ontology.py` by topic
- moving or deleting `insert_dummy_data.py`

---

## 12. Cut candidates: do we need it?

Each row states what would be lost without the part. Decided rows stay as a record.

| ID | Candidate | Without it we lose | Proposal |
|---|---|---|---|
| C1 | haiu/LightRAG context | graph RAG for concepts without text anchors; covered by ranking over all relations (7.3) and request tools (7.5) | **Decided: remove** |
| C2 | Full-datamodel context mode (`full_ontology`) | a runtime baseline; at the core ontology's size, the ranking can include everything anyway | Remove |
| C3 | A separate "select" call before each stage | a cheap pre-pass with a smaller model; request tools inside the stage need one call fewer | Remove |
| C4 | Delta corrections on annotation retry | fewer output tokens when retrying long documents; regests are short, and full output is simpler to parse | Remove |
| C5 | Turtle prefix repair | silent recovery of outputs with wrong prefixes; DMW supplies the prefixes, and parse errors go to the feedback step | Remove |
| C6 | Test generation (`generate_test`, `mock_ontology_generation.py`) | a UI path without model calls; a mock provider in dev config does the same through the normal path | Remove after its frontend issue |
| C7 | Separate prompt-preview endpoint and cache | nothing; preview is a dry run of the engine | Remove (adapter until switched) |
| C8 | Run leases with automatic resume after a crash | automatic continuation of interrupted runs; instead the worker marks them `failed` on startup, and the user retries | Remove until a second worker container is needed |
| C9 | Two progress mechanisms (progress polling and the workflow event stream) | nothing, if one remains | Keep one status stream (the frontend already reads workflow events), drop progress polling |
| C10 | Frequency-based core pattern plus a curated structure-term file | automatic pinning of the most-used terms; co-usage in the ranking and "always include" in the knowledge config cover it | Remove |
| C11 | NER's guideline section filter (bold-example matching) | label selection tuned to one guideline format; labels use the same ranking as terms (6.1) | Remove |
| C12 | Stage commands in the CLI (`dmw run <stage>`) | validating stages before the thread API exists | Keep until WP9, then remove |
| C13 | Stored provider limit snapshots and background refresh | a history of limits; values are fetched on request (G9) | Remove |
| C14 | Mode B automation: acceptance policy, sampling, quality signals (4.1) | unattended bulk extraction; without it, Mode B runs as a batch reviewed in the inbox | Build in WP14 only when the first extraction project needs it |
| C15 | Customer or organisation model inside one installation | several customers on one server; each customer runs its own installation instead | **Decided: remove** (D21) |
| C16 | Hosted runners | runs for users without their own PC setup | **Decided: remove** (non-goal) |
| C17 | Duplicate-generation lock (placeholder documents, unique open thread per document) | a hard block against accidental duplicate runs; a warning replaces it, since several threads per document are wanted | Remove |
| C18 | Legacy data migration and a "legacy" review state | nothing; there's a clean start on the core ontology | **Decided: remove** (D3) |
| C19 | Ongoing sync with the question database / CQ-Manager (roles, groups, terminology) | its collaboration UI for CQ review rounds; DMW's catalogue with review, versioning and executable queries covers the use in modelling | [Source review completed](workpackage29/BeneficePetitionPipelineExample.md#cq-manager-reuse-inspected-source-and-integration-boundary): reuse its consolidation workspace through an explicit captured-result adapter. Markdown/CSV export omits revision/discussion/consolidation context; API snapshots need immutable capture and project-access checks. Preserve external UUIDs and content hashes as origins; ratings do not establish team approval. Confirm Daniel's intended version before live integration. The reviewed Git catalogue remains the executable release source; no duplicate board or assumed bidirectional sync. |

---

## 13. Work packages

The WP numbers below are the original design decomposition. Execute the separately
numbered [Workpackage1–25 map](ImplementationReview.md#implementation-order) and its
[current delivery order](ParallelImplementation.md#next-methodological-slices).
Their explicit slice gates govern sequencing; numerical order is not product priority.
The methodological acceptance scenario in section 0 applies to both lists.
[WP26-30 continuation](Workpackage26-29-Continuation.md) tracks the later source,
pipeline and CQ interface additions without renumbering the original WP0-17 map.

**Quality gate for every package:**
- **Delete what it replaces.** The PR reports net lines.
- **Explain the flow.** The PR description says in a few sentences what the new code does.
- **Code standards:**
  - ruff and mypy strict on new modules
  - pytest in CI
  - modules below ~400 lines
  - route handlers only translate HTTP
- **Names and configuration:** neutral names in new code; configuration only through the settings
  object.
- **Frontend contract (9.4):** preserve selected transition contracts and supply documented
  intentional changes, migration and acceptance steps. Patrick owns interface implementation;
  backend completion and delivered-UX rollout are tracked separately.
- **Justified parts (G5):** every new part names the need it serves. Cuts decided in section 12
  aren't reintroduced silently.

**Phase A: foundation and coordinated capability migration**

### WP0: Baseline and gold standard
- **Adds:**
  - cost baseline from today's stored runs (old ontology)
  - about 20 documents with relevant core-ontology terms marked by the team (the gold standard for
    ranking; quick at the core ontology's size)
  - for the same documents, a stated intent in plain words and the CQs the team expects (the gold
    standard for CQ generation), taken where possible from the RG catalogue's confirmed questions
  - contract tests pinning the payloads of every endpoint the frontend calls
  - pytest in CI
- **Done when:** the team has marked the documents, and the contract tests pass against today's
  backend.

### WP1: GTA contract (GTA repository)
- **Adds:** GTA-1…7, GTA-10, GTA-11, GTA-13; a release pin in DMW.
- **Done when:**
  - A smoke script calls `complete` on KISSKI, OpenAI, Gemini and Anthropic.
  - Typed errors are returned for a wrong model, a timeout and an invalid key.
  - A tool call round-trips both natively and emulated (at least one KISSKI model emulated).

### WP2: Cache
- **Adds:** `cache/` (section 8): ref resolution with conditional requests and the push webhook, a
  blob store, derived artefacts. The viewer and merge review use it.
- **Removes:** `requests_cache` and its URL-based invalidation; the viewer and merge-review caches.
- **Done when:**
  - After warm-up, opening the viewer and merge review for an unchanged version makes only
    conditional GitHub requests.
  - A commit through DMW, or a push on GitHub, shows up on the next request.
  - Hit rates are logged.

### WP3: Embedding contract and examples
- **Adds:** EMB-1…4; one example retrieval (accepted, branch-scoped; ids first, then N documents
  loaded).
- **Done when:** the index loads once per process, and retrieval returns only accepted entries of
  the current branch.

### WP4: Knowledge index and ranking (no model calls)
- **Adds:** `knowledge/` over the import closure (3.3): knowledge configuration (7.2), ranking
  (7.3), short descriptions (7.4), a benchmark script. The version tagging scheme is agreed with
  Patrick at the start.
- **Done when:** on the core ontology modules, the ranking metrics meet the targets you set after
  the first benchmark run (D6, targets 1–3), and you agree with 3–5 printed contexts.

### WP5: Generation engine with the annotate stage
- **Adds:**
  - `generation/` with the recipe (6.1)
  - the prompt store in GitHub (YAML, default and personal sets, versioning contract) and the
    placeholder registry (6.3)
  - stage definitions
  - the entity parser and span validator
  - the feedback step
  - the NER prompt converted unchanged
  - a dry-run command
- **Done when:** rendered prompts match NER's for the WP0 documents (or the differences are
  reviewed), and you've reviewed a side-by-side run of old and new.

### WP6: Modelling stages and request tools
- **Adds:**
  - plan and turtle stages from OPA's prompts
  - the Turtle parser and IRI validator
  - the self-contained snippet check (6.4)
  - intent as a required input; CQs with SPARQL queries and shape changes as outputs (3.4)
  - the procedural shape baseline from the TBox
  - in-thread validation: pySHACL on the draft ABox, CQ queries on ABox plus TBox
  - request tools including document references, shapes and CQs (7.5)
  - the evaluation script (7.6)
- **Done when:**
  - The 7.6 evaluation has run, and ranking cut-offs and the example format are tuned from it.
  - The ranked context meets D6 target 4: results as good as with the whole datamodel.
  - Outputs parse, and every draft shows its shape validation and CQ answers.
  - Generated CQs cover the team's expected CQs for the WP0 documents to a degree you accept.
  - Input sizes are recorded next to today's.

### WP7: Contract catalogues and checks
- **Adds:**
  - one lightweight shared check/CLI core; optional ROBOT check sections through the bounded
    [Workpackage25](Workpackage25.md) pilot, reusing pySHACL/CQ logic from execution Workpackage10
  - `contracts/`: the shape and CQ catalogue files next to each module in the ontology repository (D22)
  - the consistency rules 1–6 of 3.4
  - regression runs of all accepted example ABoxes against shapes and CQs
  - catalogue diffs and check results in merge review
  - a publish gate that blocks while a check fails
  - the one-time import of the existing CQs, after the historians' review round (C19):
    - confirmed research questions (Teil I) become CQs, with their UUID, origin, example answer and
      test-case pairing kept
    - system questions (Teil III and `factoid_core.md`) become CQs of the provenance module
    - modelling questions (Teil II) aren't CQs; they become design notes for the ontology team
    - the 13 questions from `CQ_RGS_Tübingen.pdf` that aren't worked in yet
- **Removes:** nothing.
- **Done when:**
  - Renaming a term in merge review without updating its shapes and CQs is blocked, with a message
    naming each affected shape and CQ.
  - A TBox change that breaks an accepted example shows up as a breaking change.
  - Publishing a version with all checks passing produces module files where TBox, shapes and CQs
    come from the same commit.

### WP8: Threads backend
- **Adds:**
  - `threads/`: the data model (9.2), worker, lanes, accept with provenance, cancel
  - many-to-many documents and references
  - follow-up, compaction and "continue in a new thread"
  - GTA-14 sessions
  - the thread API and a mock provider
- **Done when:** integration tests cover:
  - create → run → `needs_review` → follow-up → compaction → accept
  - two threads on the same document
  - a thread referencing two documents
  - 20 parallel threads with a limit of 4
  - a worker restart marking interrupted runs
  - fewer input tokens with a session than without, on a provider that supports sessions

### WP9: Frontend compatibility and issues
- **Adds:** selected transition adapters and capability contracts for the 9.4 workflows,
  with explicit migration and independent frontend delivery responsibilities.
- **Done when:** the delivered experience supports generate, review, accept/reject and a
  small batch on two branches using the agreed contracts, reviewed by Johannes in both
  roles. Unchanged old screens or merely accepted issues are not the completion criterion.

### WP10: Cut-over and deletion
- **Removes:** the section 11 parts the frontend no longer calls.
- **Done when:**
  - `pyproject.toml` has no `opa`, `ner`, `haiu`, `lightrag` or `requests-cache`.
  - The app starts, and the tests pass.
  - Line counts are reported before and after.

**Phase B: platform**

### WP11: Personal connections
- **Adds:**
  - GTA-8 and GTA-12
  - `dmw-runner` with signed installers for Windows and macOS
  - the guided setup (10.2)
  - the runner gateway
  - encrypted personal keys
  - the terms table
  - usage on request
  - the profile-page issue
- **Done when:**
  - Two or three non-technical users connect ChatGPT on Windows and macOS without help and run a
    thread.
  - Another user runs one through their own API key.
  - Each sees their own usage, and nobody else does.
  - Revoking takes effect immediately, and an offline runner shows the plain-language status.

### WP12: Project model, with RG first
- **Adds:** the YAML config schema and validation, the adapter registry (including reference
  syntax), the RG project, and a small test project from another domain.
- **Removes:** RG constants in new code; fixed paths in `github_io.py`.
- **Done when:** RG runs from its config, and the test project runs Mode A end to end.

### WP13: Datamodel modules in merge review and publishing (with Patrick)
- **Early prerequisite:** agree layout, permanent IRIs and pinned import mapping before
  execution Workpackage4. The larger module review/publishing changes stay in this package's
  execution mapping (Workpackage12); the optional ODK pilot does not block unrelated work.
- **Adds:** module and full-stack versions (3.3), own-namespace validation, and merge review and
  publishing limited to the project's own modules. The WP7 contract checks work per module and
  across the import closure.
  Editable sources and generated artifacts are distinct. Direct PRs and DMW candidates use
  the same check/build command and profile; one publisher verifies source/output receipts and
  expected branch head before advancing refs. ODK receives no competing publication authority.
- **Done when:** a datamodel with at least two imported modules works in the viewer, in a Mode A run
  and in merge review, and a module can be released on its own with its shapes and CQs.

### WP14: Provenance and Mode B extraction
- **Adds:**
  - provenance with `fco_extraction` (4.2)
  - the extract and validate stages against the released shapes, with strictness per D18
  - local CQ checks over candidate pilot data or released accepted batch artifacts;
    store-side checks follow export (execution WP22)
  - the release action (4.1)

  Automation only as far as C14 decides.
- **Done when:**
  - A 200-document mock/disposable-service batch proves accounting and capacity;
    a separate real pilot meets its recorded source selection and review threshold.
  - Every accepted graph carries provenance that can be queried together with the data.
  - Applicable released CQs meet the agreed expected outcomes on the result.
  - Historical quality is judged with the section 0 rubric and a recorded policy;
    technical validation and mock success do not establish it.

### WP15: Export to triple stores
- **Adds:** one exporter over SPARQL Update and the Graph Store Protocol, file dumps, and the QLever
  path.
- **Done when:** the WP14 graphs, including provenance, can be queried in the store chosen for
  ResearchSpace (D17), in Fuseki and in OWL-RS, a QLever index builds from the dumps, and
  re-exporting the same version gives identical results.

### WP16: Neutral storage and API names
- **Adds:** neutral storage models and routes, coordinated with MongoDBAPI, plus EMB-5.
- **Done when:** the UI works unchanged on the neutral models.

### WP17: Project setup and ResearchSpace integration
- **Adds:** display terms and project list endpoints, setup and connection checks, links and shared
  login with ResearchSpace where supported, and UI issues.
- **When:** once a second real project exists.

**Dependency order:**
- **Phase A:**
  - WP0 comes first.
  - WP1, WP2, WP3 and WP4 can then run in parallel.
  - WP5 needs WP1–WP3. WP6 needs WP4 and WP5.
  - WP7 needs WP2 and WP6.
  - WP8 needs WP5. WP9 needs WP6, WP7 and WP8. WP10 needs WP9.
- **Phase B:**
  - WP11 needs WP8. WP12 needs WP10.
  - WP13 needs WP12 and Patrick's upload work.
  - WP14 needs WP12 and D18. WP15 needs WP14.
  - WP16 needs WP12. WP17 comes last.

---

## 14. Decisions

### 14.1 Decided

| ID | Decision | Where |
|---|---|---|
| D1 | Datamodel versions: each own module is versioned separately; a full-stack version fixes all modules including imports | 3.3 |
| D2 | GTA owns everything that talks to a provider, including sessions; DMW owns everything stored and keeps GTA's session state per thread | 5.1 |
| D3 | Clean start on Daniel's six-module Core branch: no migration or compatibility requirement for pre-refactor ontology versions/results; preserve original data separately. Record exact revisions and audit for new work from this baseline onward | 1, C18, 2026-09-23 clarification |
| D4 | Batch results: a checkbox per batch accepts results automatically; only results that pass all validation are auto-accepted, the rest go to review. Every result can be opened and reviewed individually | 9.3 |
| D5 | Follow-up in the same thread, compaction (suggested when long), and new threads are all supported | 9.1 |
| D7 | Request tools: native where supported, text emulation otherwise (GTA), same behaviour for DMW | 5.1, 7.5 |
| D8 | Threads and queue in MongoDB with a dedicated data model | 9.2 |
| D9 | Separate worker container; no container per user | 9.3 |
| D10 | Existing source/work area is preserved; Threads is another view, with source context at left and the thread list at right. Threads and documents are many-to-many; `@` references use project syntax. WP9a is the authorized interface baseline for Patrick | 9.1 |
| D11 | pydantic-settings | 11 |
| D12 | The annotation used for modelling is the one for the selected datamodel version (already implied by today's version link) | 3.3 |
| D13 | Short examples; reasoning gaps closed through other prompt parts; checked in 7.6 | 6.3 |
| D14 | Prompt sets in GitHub; defaults never overridden; any number of personal sets per user, visible to the team; strict versioning | 6.3 |
| D15 | YAML for new configuration and prompt sets; existing JSON files are checked one by one when touched | 3.2, 6.3 |
| D16 | Provenance with `fco_extraction`, developed further when DMW needs new terms | 4.2 |
| D19 | Personal API keys encrypted in the database | 10.1 |
| D20 | Runners for anything the provider terms allow; one-click guided setup for non-technical users | 10.2, 10.3 |
| D21 | One installation per customer serving its users; distinguishes users and projects, not customers; integrates with ResearchSpace | 0, 4.3 |
| D22 | Shape and CQ catalogues live next to each module in the ontology repository: one commit changes TBox, shapes and CQs together | 3.4, WP7 |
| D23 | User's initial request is translated into proposed CQs that drive ontology/shape design and iteration; queries develop with the candidate model, and reviewed expectations become catalogue/regression tests | 3.4 |
| D24 | Shapes are generated alongside the modelling output, updated with every TBox change, reviewed, versioned per module and validated by DMW (pySHACL) in both modes; consistency rules block publishing | 3.4 |

### 14.2 Open

**D6: When is the context ranking good enough? (recommendation; please confirm)**
Absolute numbers are hard to choose upfront. So the ranking is measured against the simplest safe
option: the whole own datamodel in compact form ("everything"). That's the same ranking code with
no cut-off, so it needs no extra mode (C2). The ranking is good enough when it's clearly smaller
than "everything" without making results worse:
1. **Nothing invisible:** 100 % of the gold terms are at least visible as a brief entry (name and
   short description). A term the model can't see, it can't request.
2. **Most details upfront:** at least 85 % of the gold terms are in the upfront context in full. The
   rest cost one request round, not an error.
3. **Clearly smaller:** the upfront datamodel context is at most a third of "everything" for the
   same document. While "everything" is small anyway (under about 20k characters, likely for the
   core ontology today), the ranking includes everything, and this target doesn't apply.
4. **Results as good (the real check, WP6):** on 10 documents, the ranked context produces no more
   reinvented terms or unknown IRIs, no more failed CQ expectations, and the same review ratings as
   "everything".

Targets 1–3 run offline for free in WP4; target 4 needs model runs in WP6. If the offline numbers
pass but target 4 fails, the ranking is tuned. If target 4 passes with lower offline numbers,
target 4 wins, and the offline targets are adjusted to match.

**D17: Which triple store does ResearchSpace use?**
Johannes selected local Fuseki for the first export test and requires QLever as an additional
target (2026-09-25). The production ResearchSpace choice remains open; it does not block local
implementation. The exporter stays standards-based and consumes the separate OWL-RS evaluation
before claiming compatibility. See execution [Workpackage22](Workpackage22.md) for the versioned
integration evidence and release prerequisites.

**D18: How strict is validation, and does the triple store validate too?**
Already decided: shapes are generated alongside the modelling output and updated with every TBox
change. They're reviewed, versioned per module, and checked by DMW with pySHACL in both modes
(3.4). The team decides the remaining points. The question to send:

> **Topic: How strictly do we enforce our datamodel's rules, and where?**
>
> **What we're doing.** Our datamodel will carry two catalogues next to the TBox of each module:
> - **Competency questions (CQs):** the questions the data must be able to answer, each with a
>   SPARQL query.
> - **SHACL shapes:** rules for what valid data looks like, for example "every petition has
>   exactly one petitioner, and that petitioner is a person".
>
> Both live next to each module in the ontology repository, so one commit changes TBox, shapes
> and CQs together. The datamodel workflow generates proposals for both whenever the TBox changes: a procedural
> baseline from explicitly supported constructs, without automatically converting OWL
> cardinality into required recorded values, plus what the model adds. The proposals are
> reviewed with the change, and TBox, shapes and CQs are versioned together. Every draft is checked
> against the shapes, and applicable CQs are compared with reviewed expected answers, including
> correct empty/negative answers. Publishing is blocked while
> references dangle or terms aren't covered.
>
> **Why it matters.** In extraction mode, most results will be accepted automatically if they pass
> validation, so the shapes decide what reaches the triple store. Parsing and term checks don't
> catch a person without a name, a wrong date format, a missing required place, or a property used
> between the wrong classes. OWL alone doesn't flag these either, because it draws conclusions from
> incomplete data instead of rejecting it.
>
> **Questions for us:**
> 1. **Strictness:** which violations block acceptance, and which are only warnings? SHACL has the
>    severities Violation, Warning and Info. Should every generated shape start as a Warning until
>    it has proven itself on real data?
> 2. **Review:** who reviews shape and CQ changes in merge review? The same people who review the
>    TBox, or someone specific per module?
> 3. **Breaking changes:** when a TBox change makes previously valid example data invalid, or a CQ
>    stops answering, what version bump does that require, and who signs it off?
> 4. **Store-side validation:** DMW validates before writing, so the rules hold for any triple
>    store. Should the triple store also validate, where it can (GraphDB and Apache Jena/Fuseki
>    support SHACL, QLever doesn't as far as we know, OWL-RS to check)? That gives a second safety
>    net, at the cost of keeping two validators in agreement.
>
> **Proposal to discuss:**
> - New generated shapes start as Warnings and are raised to Violations in review.
> - The same reviewers handle TBox, shapes and CQs.
> - A breaking change needs a minor-version bump and explicit sign-off.
> - Validation happens in DMW only, until a customer needs store-side validation.
