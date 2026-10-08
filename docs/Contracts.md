# DMW contracts

**Binding. Decided by Johannes on 2026-10-01.**

This document says what each part of DMW must be. [WorkOrder.md](WorkOrder.md) says in
which order to get there. If code and this document disagree, the code is wrong. If you
think this document is wrong, write a proposal (section 9). Do not change the code in
silence.

---

## 1. The central rule

**There is one pipeline creator and one pipeline runner.** Every workflow is the same
workflow with a different **recipe** and a different **automation level**.

- **A recipe** is an ordered list of steps. Each step names its kind, which earlier
  results it takes as inputs, and its prompts if it is an AI step.
- **A step** is anything that produces a result, whoever does it:
  - **AI steps:** `annotate`, `cq`, `plan`, `tbox`, `abox`, `shacl`, `model`, `extract`,
    `ai_review`
  - **Computed steps** (no AI): `verify_abox`, `map`
  - **Human steps** (a person, or the agent acting on a person's behalf): `review`,
    `edit`, `decide`, `accept`

  Every step has declared inputs, a typed result and provenance.
- **The automation level** is a setting of the recipe and the run, never separate code.
  It decides:
  - which steps are human steps
  - where the run pauses
  - whether results that pass every check are accepted automatically (a checkbox per
    batch; only fully valid results are accepted automatically)
- **A batch** is the same recipe applied to many documents. Each document becomes an
  ordinary run. Batches have no type of their own.
- **The named workflows are only recipes:**

  | Workflow | Recipe |
  |---|---|
  | Annotation only | `annotate` → `review` |
  | NER & OPA | `annotate` → `plan` → `model` → `review` |
  | CQ & SHACL | `cq` → `plan` → `tbox` → `abox` → `shacl` → `verify_abox` → `model` → `review` |
  | Extraction (Mode B) | `extract` → `verify_abox` → `accept`, under a released model |
  | Rule-based integration | `map` → `accept` |
  | Re-processing | the same recipe, run again on new source or model versions |

**Forbidden:**
- code that branches on a workflow or task name (`annotation | datamodel | extraction`)
- a second runner, batch engine, scheduler or artifact store
- per-workflow copies of prepare, run, store, accept or provenance code

---

## 2. Layers

```
core          shared basic types, references, reports, errors, hashing, diagnostics
capabilities  rdf · datamodel/{snapshots, sources, views, validation,
              design, merge, publish} · knowledge · corpus model · provenance core · export
steps         step registry: one definition per step kind
pipeline      recipe resolver · context providers · the single run loop
orchestration threads: commands, queue, worker, batches, acceptance policies
composition   runtime: Mongo, GitHub, GTA, settings adapters; wires everything together
transport     HTTP routes, worker entry point, CLI
```

- **Imports only point down.** A layer never imports a layer above it. CI enforces this
  with an import-contract checker.
- **Capabilities and steps are pure:** data in, result out. They reach storage, network,
  settings or AI providers only through small interfaces (ports) that `runtime` passes
  in.
- **`runtime` is the only place** that knows Mongo, GitHub, GTA and the settings. Mongo
  deployment checks live in `runtime/mongo_topology.py`.

---

## 3. Core (shared basic types)

**For:** the vocabulary every other part uses. Imports nothing from the project.

**Contains exactly one definition of each:**
- `FrozenModel`
- identities and scopes: project, owner, `DocumentRef`, `SegmentRef`, `ArtifactRef`
- `SourceDocument`
- `Issue` and `StageReport` (the report a step gives about its own result)
- the error types `InvalidRequest`, `ResourceNotFound` and `IntegrityViolation`, each
  with a stable rule code
- the hashing helpers (`json_sha256`, `utf8_sha256`)
- bounded exception diagnostics (`core/diagnostics.py`)

**Must hold:** no duplicates; no imports from any other DMW package.

---

## 4. Capabilities

Each capability is a set of pure functions. The lines below give the main contract as
`input → output`.

Ontology code has one `datamodel/` owner: `sources` owns ontology file identity and
references, `snapshots` owns frozen closures, `views` owns read projections, `validation`
owns technical checking, `design` owns candidate rules, `merge` owns contract-aware merge
review, and `publish` owns publication contracts. Storage and network adapters, Mongo
deployment checks and local validation input loading stay in `runtime`.

### 4.1 RDF (`rdf/graphs.py`)

- **Contracts:**
  - RDF bytes → parsed graph, within size limits
  - graph → canonical Turtle or N-Triples plus hash
  - graph → the schema terms it declares or uses
- **Must hold:** the same bytes always give the same canonical form.

### 4.2 Text references (`core/text_references.py`)

- **Contracts:**
  - (project, corpus, document, revision, text) → `DocumentRef` with text hash
  - span → `SegmentRef`, with UTF-8/UTF-16 offset conversion
- **Must hold:** a reference identifies one exact text; a mismatch is an error.

### 4.3 Datamodel snapshots (`datamodel/snapshots/`)

- **Contracts:**
  - module files (repository, commit, path, bytes) + root modules → manifest + closure
    hash, a fingerprint of the whole ontology stack including its imports
  - snapshot request → snapshot, through the ports `SourceReader` (Git),
    `LinkedDataReader` (HTTP) and `ContentStore` (blobs and refs)
- **Must hold:**
  - the same closure hash means identical module bytes
  - external documents are fetched only from public addresses and are frozen
- **Adapters:** the Mongo and HTTP adapters live in `runtime`. The package `__init__`
  re-exports nothing heavy. Ontology source identity and file manifests live in
  `datamodel/sources/`; RDF viewer projections live in `datamodel/views/`.

### 4.4 Knowledge (`knowledge/`)

- **Contracts:**
  - snapshot graphs + knowledge configuration → term index
  - (index, query, token budget, `full | ranked`) → context text plus the terms it
    contains
  - term → short description
- **Must hold:** pure. It takes snapshot *data*, not a resolver.

### 4.5 Validation (`datamodel/validation/`)

- **Contracts:**
  - `ValidationInput` → `DatasetCheckReport`, which reports syntax, vocabulary, SHACL,
    CQ results against expected answers, catalogue consistency, regressions on accepted
    examples and shape suggestions
  - (accepted dataset + proposed changes) → composed dataset + report
- **Must hold:**
  - a check that cannot run never passes
  - runs sandboxed and bounded
  - decides technical validity only, never historical correctness
- **Note:** `DatasetCheckReport` is today's `datamodel.validation.models.ValidationReport`,
  renamed so it is not confused with `StageReport`.
- **Ownership:** local validation inputs are read by `runtime/validation_inputs.py`;
  the shared checker and its result contracts stay in `datamodel/validation/`.

### 4.6 Corpus (`corpus/`)

- **Contracts:**
  - `SourceRevision{document, sections, parent, author, reason}` is immutable
  - correction (document, expected revision, new sections, reason) → new revision; a
    stale expected revision → conflict
  - (revision, segmentation recipe) → derived representation, linked to its parent
  - import: raw input + import recipe → staged batch → review (including decisions on
    missing records) → atomic activation
  - (query, policy) → ranked current documents with exact references
- **Must hold:**
  - original evidence is never overwritten
  - reads are permission-checked
- **Adapters:** the import worker and its runtime glue live in `runtime`.
  Missing-record decision identities, counter transitions and stale-evidence checks
  belong to `corpus/imports`; runtime supplies exact fenced observations/timestamps
  and persists the resulting events through its existing transactions and replay.
- **Mapping:** rule-based mapping is the `map` step kind (section 5), not part of corpus.

### 4.7 Provenance core (`provenance.py`)

- **Contract:** recorded events (who, what, when, which inputs, derived from what) →
  PROV-O graph.
- **Must hold:**
  - deterministic
  - built from recorded facts only; never authored by an AI
  - unknown facts stay unknown
  - recipes appear as plans
- **Mapping:** the mapping from each step kind and result type to events comes from the
  step registry. The namespace and FCO terms are agreed later with Lotta.

### 4.8 Export (`export/`)

- **Contract:** an accepted extraction under a release → named graphs + provenance graph
  + CQ view → a download, or a write to a triple store through the `ExportDestination`
  port. CQs are re-run on the store.
- **Must hold:**
  - only accepted, released results are exported
  - a repeated export gives identical results
  - an interrupted export can be resumed
- **Conditional live promotion:** requires a backend-declared native atomic
  expected-revision and operation-replay port. DMW checks the complete prospective
  dataset and verifies the identity-bound promotion receipt; it never emulates the
  store transaction. The port is tested with mocks; a real-store adapter and evidence
  remain pending.

### 4.9 Publication (`datamodel/publish/`)

- **Contracts:**
  - reviewed model candidate (TBox + shapes + CQs) → evidence → one Git commit + tag
  - Git and the operation journal are reached through ports
- **Must hold:**
  - everything lands in one commit
  - the branch is never force-updated
  - the tag points to the exact commit
  - recoverable after a crash
- **Adapters:** the preparation that reads threads lives in orchestration, not in
  `datamodel/publish`.

### 4.10 Connections and usage (`connections/`, `runners/`)

- **Contracts:**
  - personal API keys are encrypted and bound to their owner
  - usage is reserved before every call and settled after; limits apply per connection,
    project, thread and batch
  - the Connect runner is paired per user; requests are routed to that user's PC
  - exchanging a pairing code creates a pending device; the authenticated owner must
    confirm its challenge before it can connect or receive work
- **Must hold:**
  - a run stores which connection to use, never a key
  - unknown cost or quota stays unknown, never 0
  - the billing party never changes silently

---

## 5. Steps: the step registry

**For:** one place that defines each step kind. Nothing else in the code knows step
kinds.

**Each step kind is one module, registered once:**

```
StepSpec
  kind      e.g. "tbox"
  mode      ai | computed | human
  inputs    {port name -> (accepted result type, required?)}
  needs     the context it reads (sources, ontology context, examples, guidelines, ...)
  output    result type (with its storage codec and provenance entity)
  render    inputs + context -> messages                     (AI steps)
  parse     model answer -> result or issues                 (AI steps)
  produce   inputs + context -> result or issues             (computed steps)
  await     what the person must provide; the result is that decision or edit  (human steps)
  check     result + inputs -> StageReport
```

**Step kinds:**

| Kind | Mode | Inputs | Result | Checked by |
|---|---|---|---|---|
| `annotate` | ai | – | Annotations (labelled spans) | spans exact in the text, labels allowed, sections complete |
| `cq` | ai | earlier CQs?, earlier model? | CQs | unique, meaningful questions |
| `plan` | ai | annotations?, CQs?, earlier model? | Plan | structure, links to the CQs |
| `tbox` | ai | plan?, earlier model? | TBox | parses; terms known or in own namespace |
| `abox` | ai | plan?, TBox?, earlier model? | ABox + evidence | as `tbox`; quotes match the source exactly |
| `shacl` | ai | plan?, TBox?, ABox?, earlier model? | Shapes | parses; targets exist |
| `model` | ai | plan (required); TBox/ABox/shapes (all or none); verification?, assessment? | Model (TBox, ABox, shapes, SPARQL per CQ, evidence) | the full validation (4.5) |
| `verify_abox` | computed | TBox, ABox, shapes (all required) | Verification report | – |
| `ai_review` | ai | exactly one target; verification? | Assessment (findings with citations) | citations point to real content; never an approval |
| `extract` | ai | released or draft model, document | Extraction (ABox + evidence) | against the frozen model contract |
| `map` | computed | mapping recipe, document | Extraction | as `extract` |
| `review` | human | any result | Decision (accept / change / reject + reason) | – |
| `edit` | human | any editable result | a new revision of that result | the result type's own check |
| `decide` | human | selected CQs/plans and frozen catalogue CQs | CQ decision (keep, reword, merge, split, defer) with exact source lineage | source identities and lineage match the selection |
| `accept` | human or automatic | a reviewed or fully valid result | accepted record | the result type's acceptance policy (section 7) |

**Must hold:**
- adding a step kind means one new module plus one registry entry
- the step catalogue shown in the UI is generated from the registry
- no `if kind == …` outside the registry
- the existing parse and check functions (`generation/stages/*`, `verification.py`,
  `artifact_checks.py`) are reused as the registry's implementations; they are not
  rewritten

**Old behaviour that must be kept (no regression from NER and OPA):**
- **Annotation:** labels taken verbatim from the guidelines; values exact from the
  source; complete header and subentry output.
- **Plan and model:** existing-terms-only versus extend-own-namespace policy; the
  interpretation policy; regeneration from historian corrections.
- **Annotation accounting:** when annotations are supplied, the plan checker requires
  each annotation exactly once, used or omitted with a reason.
- **Feedback:** a bounded correction loop with the issues sent back to the model.
- **Examples:** from **accepted** results only, same snapshot, ranked by similarity.
  Annotation examples retain their producing guideline revision. Missing query or
  candidate vectors remain explicit selection warnings, including when another
  document has usable ranked examples.

---

## 6. Pipeline

### 6.1 Recipe (`generation/prompts.py`)

- **Contract:** a YAML file in Git, pinned by commit. It contains:
  - steps: id, kind, input bindings, allowed tools, messages with placeholders,
    correction and finish messages
  - shared text blocks, pinned by hash
  - materials (exact documents)
  - external inputs (saved results)
  - the automation policy
- **Resolve:** `resolve(recipe) → ordered steps`. It checks that every input gets the
  right result type, every producer comes before its consumer, and every step's result
  is used.
- **Must hold:** a recorded recipe hash reproduces the exact messages.

### 6.2 Context providers

- **Providers:** one per kind of context: sources, ontology context, examples per task,
  guidelines and labels, CQ catalogue, materials, tools (term lookup, corpus search, …).
- **Contract:** each step receives **only the context it declares in `needs`**. The
  resolved context is frozen into the prepared run.
- **Replaces:** today's 41-field `ModellingInput`.

### 6.3 Prepare and run

- **Prepare:** `prepare(recipe, documents, bound inputs, automation policy) →
  PreparedRun`. A `PreparedRun` holds the recipe hash, the resolved steps, the frozen
  inputs per step, the limits (`RunLimits`) and an input hash.
- **Run:** `run(PreparedRun, ports, resume) → RunResult | Paused`.
- **The one loop.** For each step:
  1. take the bound input results
  2. produce the step's result:
     - **AI step:** render → `run_stage` → parse
     - **computed step:** produce
     - **human step:** pause and wait
  3. check the result
  4. save a checkpoint
- **`run_stage`** (`generation/execution.py`) stays the only code that talks to a
  provider through GTA. It covers tools, correction rounds, budgets, deadline and access
  re-checks.
- **Must hold:**
  - preview and run use the identical `PreparedRun`
  - a resumed run never repeats a completed AI call
  - limits are never exceeded
  - every model exchange is recorded

### 6.4 Results and reuse

- **Result type:** schema + storage codec + provenance entity.
- **`ArtifactRef`:** type, hash, origin.
- **One resolver:** (`ArtifactRef`, scope) → result, which re-checks source access and
  the snapshot.
- **Must hold:** any stored result of type T can feed any input that accepts T; reuse
  never implies approval.

---

## 7. Orchestration (`threads/`)

### 7.1 Threads

- **Thread:** owner, project, branch, linked documents, recipe reference, status, revision.
- **Items:** append-only items with **typed bodies**, one model per item kind.
- **Commands:**
  - create a thread
  - prepare and run
  - cancel, retry
  - continue: in the same thread, compacted, or in a new thread
  - human step input: review, edit, decide
  - accept
  - select results for reuse
- **Must hold:**
  - every change is a compare-and-set on the thread revision
  - threads are private per owner
  - history is never rewritten
  - continuation carries selected exact results, reports and decisions into the next
    preparation only after source access is rechecked; reuse confers no approval

### 7.2 Queue and worker

- **Contract:**
  - a single worker claims runs atomically and runs any `PreparedRun`
  - it saves a checkpoint after each step and pauses at human steps
- **Must hold:** after a crash, interrupted runs are marked failed; paid work is never
  repeated automatically.

### 7.3 Batches

- **Contract:** `start_batch(recipe, documents, automation policy)` creates one ordinary
  run per document, all at once. Saved-result and CQ-decision selections can be bound
  per document; preview and start use the same resolved member inputs.
- **Must hold:** a batch has no task type, and no code differs between running one
  document and running many.

### 7.4 Acceptance and release policies

- **Contract:** one policy per **result type**:
  - **annotation:** the current accepted version per document
  - **model:** shareable example; publication goes through 4.9
  - **CQs:** shared decision
  - **extraction:** dataset check, then accepted record
- **Extraction release:** an immutable bundle of published model + acceptance policy +
  provenance mapping + reviewed pilot results. Preparation, pilot approval and
  acceptance verify its frozen recipe and execution policies against the exact
  recorded extraction; a matching model alone is insufficient.
- **Must hold:**
  - repeatable by operation id
  - recoverable
  - no acceptance without a passing check
  - automatic acceptance only for fully valid results, and only where the automation
    policy allows it

---

## 8. Composition, transport and frontend

- **`runtime`:** builds all adapters and ports and hands them to the services. Nothing
  imports `runtime` except transport.
- **HTTP (`routes/`):**
  - the generated OpenAPI schema is the frontend's contract
  - endpoints are grouped by resource: sources, recipes, threads, runs, results, steps,
    releases, exports, connections
  - one endpoint prepares and runs a recipe; one starts a batch
  - old endpoints stay only while a current frontend caller uses them
  - retained direct saved-result mutation endpoints reject with HTTP 409 and
    `result.recorded_action_required`; edits, review and acceptance use recorded
    pipeline human actions
- **Frontend (Johannes, 2026-10-08):**
  - one application in `frontend/`, based on Patrick's working frontend; the separate
    `frontend-next` UI is removed
  - keep the familiar navigation, ontology/annotation/merge viewers and editors,
    branch/profile controls and central themes
  - integrate Thread and Pipeline views in that app against the generated API;
    recipes, human actions and batches use the existing single backend runner
  - fictional fixtures are an isolated test-data profile, not a separate UI
  - Johannes and Patrick review the user stories and visual acceptance

---

### API map for frontend design

`/openapi.json` defines the exact request/response schemas. `{id}` below means a
thread identity unless stated otherwise. The new workspace uses neutral resources;
the existing harness aliases remain until its replacement covers their callers.

| Resource | Main mounted endpoints | Screen responsibility |
|---|---|---|
| Project administration | `GET/PUT /api/projects/{project_id}/settings`; `GET /settings/history`, `/members`, `/members/candidates`, `/permissions`; `PUT/DELETE /members/{user_id}` | Project settings and administrator-managed task roles; validated, auditable changes |
| Project branches | `GET/POST /api/projects/{project_id}/branches`; `POST /branches/import` | List registered branches; create from an exact registered head or explicitly register an existing head; selecting a branch does not activate another source snapshot |
| Corpus | `GET /api/corpus/documents`, `/documents/{document_key}/results`; `/api/corpus/history`, `/revisions`, `/records/search`; `/api/corpus/imports/upload`, `/imports/{import_id}/activate`, `/derivatives`, `/derivative`; `POST /api/corpus/captures/cq-manager` | Exact neutral document reads, accepted results by type, source correction, import and explicit project-shared evidence capture |
| Recipes | `/api/prompt-sets/default`, `/starters`, `/stage-types`, personal recipe reads/writes and preview; `GET /api/recipes/{recipe_id}/graph`, `POST /validate`, `GET/PUT /layout` | Choose/edit versioned recipes, validate typed bindings without running, save presentation separately |
| Steps | `GET /api/steps` | Registry-derived step palette |
| Threads | `/api/threads`, `/{id}`, `/{id}/items`, `/events`, `/continue`, `/continue-in-new-thread`, `/send-to-design` | Inbox, history and continuation |
| Runs | `POST /api/runs`, `/runs/preview`; `GET /api/runs/{id}`, `/{id}/recording`, `/{id}/nodes`; `POST /api/runs/{id}/cancel` | Prepare, inspect exact renderable messages without calls, start, track node progress and audit one recipe |
| Batches | `POST /api/batches`; `/api/thread-batches` list/create, preview and `/{batch_id}` | Apply the same recipe to many documents |
| Human input | `POST /api/runs/{id}/human-input`; thread review/accept and CQ decisions | Submit recorded review, edits, decisions and acceptance |
| Results | `/api/threads/{id}/items`, `/saved-artifacts`, `/drafts/{draft_item_id}/provenance`; `POST /api/results/lineage`, `/history`, `/read`, `/model-review`, `/model-review/preview`, `/diff`, `/grants`, `/grants/{grant_id}/revoke` | Inspect/reuse exact results and provenance; model review resolves frozen owned files and patches without row/version aliases; preview merge decisions against the exact review hash before submitting an ordinary checked human edit; compare identifiable CQ/plan revisions; explicit grants share one recorded result and keep producer history private |
| Releases | `/api/threads/extraction-releases/prepare`, `/pilots`, `/approve`, `/{release_sha256}`; thread publication readiness/prepare/publish | Review pilots and publish/release the model |
| Exports | `/api/threads/extraction-exports`, `/download`, `/{operation_id}`, `/{operation_id}/retry` | Download or resume accepted-data export |
| ResearchSpace | `GET /api/projects/{project_id}/researchspace/entity-link`, `/connection` | Scoped accepted-entity links and safe, recoverable connection status; real store adapter is separate |
| Connections | `/api/connections`, `/{connection_id}/test`, `/{connection_id}/usage`, `/{connection_id}/usage-policy` | Personal encrypted keys and usage guards |
| Runners | `/api/runners`, pairing operations, `/{device_id}`; websocket `/api/runners/connect` | Pair, inspect and revoke a local provider device |

Harness aliases: `/api/threads/{id}/run`, `/model`, `/extract` and their previews
translate old screen commands to recipes; `/api/threads/{id}/human-input` aliases
run human input. `task` fields on retained harness requests select a recipe only;
the stored run/batch has no task family. `/api/batches` and `/api/thread-batches`
share one batch service. Publication, release and export are capabilities, not
alternate workflow engines. Authentication uses `/auth/login` and `/auth/me`.

Project branch registration uses the configured publication repository and operation
replay, with exact expected heads and no source or historical-result copying. Reads
do not initialize Git branches. Tagged publication metadata is not an approved
extraction release. The permission response includes the current caller's
`granted_permissions`, computed by the same rule used to enforce commands; it does
not disclose other users' memberships or private work.

An exact saved result can seed the ordinary Pipeline surface. Its optional
`context_reference` selects recorded producing context through the existing result
resolver, including contexts inherited by completed computed/human steps. Missing
facts are never reconstructed from current data. Instructions and model selection
remain explicit; current grants, source access and stricter project requirements
still apply. Candidate/release bindings retain their existing authority and are not
combined with another historical context selector. Reuse never grants approval.
Exact-result workspace pins use that same grant-aware resolver; direct thread pins
remain private. URL/preferences restoration preserves the exact result reference.
Internal links follow UX Foundation §8.5: plain click/Enter opens the other side,
Ctrl/middle opens the source side. This resolves the earlier general link wording
in favour of the later, specific thread-bar rule; commands and external links keep
their existing behavior.

Release preparation returns an exact, unapproved `candidate` result reference.
Pilots consume that authority through the existing external model binding and runner;
only recorded owner reviews can support explicit release approval. Dataset acceptance
requires the resulting approved release. Preview projections are HTTP views, not a
second stored preparation, and unavailable intermediate outputs are never invented.

`python scripts/generate_thread_api.py --inventory` prints the actual mounted
method/path owners, located frontend/tool/Connect requests, named request-test
references, schema references and explicit scan/coverage gaps. It uses default
offline settings without starting services. Static references and generated schema
types do not certify behavior or decide which harness aliases should survive.

### Project settings and task permissions

The installed project has a read/save contract, not just a YAML file. Saves reuse
`ProjectConfig` validation and installation ceilings. Project identity and installed
network/credential choices remain deployment-owned; API keys are never project
settings. Administrators can reduce limits, select installed options and configure
source paths, namespaces and task permissions. Invalid changes do not become active.

`projects/` owns permission decisions, configuration constraints and the revisioned
administration service. `runtime/project_settings.py` owns Mongo persistence and
current policy lookup; `routes/project_settings.py` translates HTTP. Configuration
and membership share one atomic revision, with expected revision, operation ID,
actor, timestamp, reason and content hash. Retries preserve the original revision;
conflicting edits return 409. Historical revisions remain immutable.

Roles are reader, researcher, reviewer, curator and admin. Non-admin roles can use
explicit task permissions for corpus reading/editing, workflow execution, reviewing,
accepting and publishing. Admins alone manage project settings/membership; the last
admin cannot be removed. Site activation and global privileges remain separate.
An installation root can bootstrap administration; existing activated accounts
retain their prior rights as curators, including installed edit restrictions, until
an admin deliberately narrows them. Inactive accounts cannot gain task privileges
through a project role. Membership does not expose other users' private threads.

API factories resolve saved policy per request. Every new preparation pins the exact
project configuration bytes by reference in the existing content store, including
the installed baseline at revision 0, and binds that reference to its input hash.
Resumes retain those settings, while access/task permissions are checked against
current membership before sensitive work. Fresh installation
ceilings can block a retired endpoint or unsafe policy; they never silently rewrite
a run. The administration read API remains available to authorized admins to repair
configuration that no longer fits installation policy. Without saved project policy,
the existing installed configuration remains the baseline.

---

## 8a. Owners outside DMW

**Decided by Johannes on 2026-10-02.** Some concerns belong to a separately owned
project. DMW states what it needs and uses that project's interface. It does not
re-implement, hard-code or work around the other project's mechanics.

| Owner | Owns | DMW owns |
|---|---|---|
| **GTA** (model providers) | provider adapters and choosing the adapter for a provider; transport policy: per-attempt timeouts, retries and backoff on transient errors, rate-limit handling, concurrency; model facts: capabilities, context and output limits, recommended sampling, latency class; typed provider errors | budgets: run and stage deadlines, call and token limits; requested generation settings, such as temperature for a structured-output step; how a typed provider error changes the run |
| **External triplestore (capability-based)** | SHACL, query and reasoning execution; accepted-graph storage | frozen inputs, reviewed-answer comparison, decisions and provenance (see the store boundary in WorkOrder §9) |
| **DMW Connect** (in this repository) | dispatch to a user's local runner and its completion deadline | (DMW is the owner) |

**The GTA interface (updated by Johannes's GTA continuation, 2026-10-02):**
- API connections use `create_api_completion_service(provider, wrap=...)`. DMW keeps
  the returned service; the wrapper adds usage metering and access checks during
  construction and delegates adapter closure. GTA shares its API limiter per event loop.
- GTA owns the API service's policy and limiter. DMW passes no `policy`,
  `client_timeout_seconds` or `deadline_seconds` override for now.
- The run loop retains DMW's stage/run deadline backstop. Local Connect dispatch
  remains DMW-owned and keeps its own completion deadline.
- Settings that change a run's result (model, requested temperature, output cap) are
  frozen into the prepared run. Transport settings are not part of its identity.
- When a setting is left open, GTA applies its model default and reports the actual
  sampling settings. Every successful response records the reported settings in its
  checkpoint; absent values remain unknown. Repeating inputs and settings does not
  guarantee an identical model output.

**Must hold:**
- no concrete API adapter selection or provider transport policy in DMW;
  retries, backoff, rate handling and API concurrency belong to GTA
- metering and source-access checks surround every actual provider attempt
- DMW never retries transport failures itself; the worker may retry a whole run.
  A typed pre-generation rejection of an expired retained session permits one full
  transcript replay through the same call limits, reservations and access checks.
  Generic invalid requests and ambiguous outcomes do not permit replay.
- when GTA lacks something DMW needs, record the requirement under WorkOrder
  section 9 and use GTA's interface when delivered; do not patch around it in DMW

**Known follow-ups:**
- Schema-constrained structured output belongs in GTA; do not repair model JSON in DMW.
- Run/stage call caps currently count logical completions, while GTA can retry them.
  Enforcing actual-attempt caps requires the GTA per-completion hook proposed in
  WorkOrder section 9; the cap contract remains open until a new dependency pin.
- The pinned GTA exposes no typed expired-session rejection. DMW's bounded replay
  port is tested; mapping a real provider's expiry to it awaits that upstream signal.

The store interface is backend-agnostic: NRESE is one possible implementation, not a
prerequisite. Define the API contract and test it with mock replies before end-to-end
store integration. A backend must declare and satisfy the capabilities a run requires.
`datamodel/validation/store_execution.py` defines the isolated draft-check port and mock-tested
selection contract: operation, project/owner, frozen input hashes, build, semantics,
profile and resource limits must match terminal, complete replies. The shared checker
keeps its existing answer comparator; missing or incomplete required checks block.
`runtime/store_check.py` supplies the HTTP adapter for `dmw-store-check/1`.
**NRESE implements this protocol at `/api/v1/draft-check`**, with capability
discovery at `/api/v1/draft-check/capabilities` (OWL-RS branch
`feature/dmw-draft-check`). Its `shacl_meta_validated` flag means the shapes were
well-formed when compiled; it does **not** mean SHACL-SHACL validation. DMW retains
a separate bounded local SHACL-SHACL check before remote conformance execution.

An optional `project.store_check` selects a store for pipeline validation:

```yaml
project:
  store_check:
    url: http://127.0.0.1:7878
    profile: owl2-rl
    require_reasoning: true
    bearer_token_env: STORE_CHECK_TOKEN
```

The URL and profile above are examples; the configured backend must declare the
profile and operations. Omit `bearer_token_env` for an endpoint without bearer
authentication. Only the variable **name** is configuration; its value stays
in the worker environment. A configured missing credential or unavailable store
blocks the run; there is no silent offline fallback.

Runtime builds one selection when the worker starts or resumes a run and passes it
through `StepServices` to model, extraction and ABox verification, including the
ontology-design full checks and checks after human edits. Checks within that
execution share the declared build, semantics and profile; returned check reports
bind exact input identity and effective limits. Shared step results and checkpoints
retain rich `DatasetCheckReport` evidence for model, extraction, verification and
checks after edits. Recorded provenance preserves that evidence and its store
identity; it is not reduced to validity and issues alone.
A resume rediscovers the declaration; completed steps are retained, and their
recorded evidence is not replaced. Requests respect
both DMW's limits and the store's declared maximum duration. Without this setting,
validation remains entirely offline. Publication and accepted-dataset rechecks
retain their existing local checker; accepted writes still use `ExportDestination`.

---

## 9. Changing these contracts

You may find a better design. Write it as a short proposal: what changes, why, and what
it deletes. Put it in `docs/WorkOrder.md` under "Proposals". Only Johannes approves it.
Until then, follow this document.
