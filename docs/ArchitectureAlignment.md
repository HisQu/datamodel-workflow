# Architecture alignment: configurable research over versioned corpora

**Current execution:** the [completion plan](RefactorCompletionPlan.md) owns delivery order and remaining-work status. This document owns the module contracts and architecture review.

Decision date: 2026-09-24. This is the implementation traceability for the user's confirmed architecture, not a claim that every capability is delivered.

DMW is a research workbench: import/prepare material, compose a pipeline and prompt sections, grant scoped skills, generate CQs/proposals from intent, review meaning, and extract/integrate under a checked datamodel. RG is a configured adapter/recipe. Original sources, corrected representations, interpretation and accepted outputs have separate authority and immutable references.

## Module contracts and independent use

Clarified 2026-09-25: functional design means a capability can be used through its
explicit contract without starting DMW, creating a database connection or loading
installation credentials. Pure transformations are part of that design, not a
substitute for it. Keep one modular application with replaceable adapters; no
microservice or generic plugin framework is needed to establish these boundaries.

| Owner | Contract and purpose | Effects and dependencies |
| --- | --- | --- |
| [RDF primitives](../src/datamodel_workflow/rdf.py) | Exact content inputs, canonical graphs, parsing and schema references | RDFlib and supplied bytes; no project configuration, snapshots, checker, storage or provider |
| [Snapshot builder](../src/datamodel_workflow/datamodel_snapshots/builder.py) | Source/module requests and bytes → immutable manifest and closure identity | Pure assembly; Git/HTTP retrieval and Mongo cache remain separate adapters in the snapshot package |
| [Corpus](../src/datamodel_workflow/corpus) | Original/current revisions, exact source references and scoped edits/imports | Parsing and revision models are reusable independently; repositories/connectors own database effects |
| [Corpus imports](../src/datamodel_workflow/corpus/imports) | Bounded capture, immutable page evidence, generation review and explicit activation | Reuses corpus revisions for text; generation members contain references. A transaction changes the published pointer and receipt together. Connector paging does not publish data. |
| [Knowledge](../src/datamodel_workflow/knowledge) | Fixed ontology graphs and ownership → index and selected context | Index/ranking are independent of application storage; loading binds supplied snapshot inputs |
| [Generation](../src/datamodel_workflow/generation) | Validated prompt/stage inputs → proposal, evidence, usage and checks | One completion loop through GTA; server preparation supplies authorized material and credentials |
| [Personal connections](../src/datamodel_workflow/connections) | Owner-scoped connection metadata, encrypted secrets and explicit revocation | Mongo and keyring are adapters; prepared work stores only the connection identity. Runtime resolves credentials after claiming work, without silently switching to an installation key. |
| [Validation](../src/datamodel_workflow/validation) | `ValidationInput` → `ValidationReport`; prospective dataset → checked composition | Offline bounded execution; owns CQ/SHACL policy and results, never acceptance or publication |
| [Publication](../src/datamodel_workflow/publishing) | `PublicationCandidate` → checked evidence → recoverable Git publication | Core uses `GitPublisher` and `PublicationOperations` protocols; GitHub, Mongo and thread preparation are separate adapters |
| [Extraction](../src/datamodel_workflow/extraction) | Frozen candidate + exact document + run settings → sourced instance-data draft | Reuses generation and validation; cannot change schema or confer release/acceptance authority |
| [Corpus mapping](../src/datamodel_workflow/corpus/mapping.py) | Explicit field/segment mapping + exact source → sourced instance-data proposal | Pure deterministic transformation; shares the extraction proposal and checker, with no provider or prompt |
| [Accepted extraction](../src/datamodel_workflow/threads/acceptance/extraction.py) | Reviewed release + reviewed draft → checked prospective corpus revision | Reuses the acceptance journal and revision checks. Dataset heads and document slots hold immutable operation references; source grants are checked before visibility. |
| [Export](../src/datamodel_workflow/export) | Exact accepted revision → reproducible archive or immutable named graphs | Uses the acceptance loader, shared RDF/CQ rules and one HTTP Graph Store adapter for Fuseki/QLever; it cannot grant acceptance or promote an unchecked live dataset |
| [Threads](../src/datamodel_workflow/threads) | Scoped commands, frozen attempts, ordered history and review | Owns durable scheduling/recovery and the current annotation acceptance store; it is not a second generation engine |
| [Application runtime](../src/datamodel_workflow/runtime) and routes | Authorize requests, load configured adapters, call the module contracts | HTTP/authentication/environment access belongs here, not in reusable algorithms; shared snapshot artifacts and source segmentation have one runtime owner |

Dependencies point toward these contracts. Snapshot building and checking share
RDF primitives; they no longer depend on each other's implementation. Prompt and
snapshot request types do not import database adapters. Small public package
exports are intentional APIs, not wrappers preserving every incidental import.
Contracts keep exact source identities and explicit failure results; mutable state
and I/O stay at their owning adapters.

The [fresh-process boundary tests](../tests/application/test_module_boundaries.py)
reject application/storage imports from the reusable entry points. Domain tests
and their resource tiers are documented in [tests/README](../tests/README.md).
Every new cross-module dependency must have a current consumer and a contract
test; a new folder or shorter file does not establish independence by itself.

Resource choices are explicit policy inputs. `DatasetLimits` owns composition
membership/change/byte/triple/time budgets, and `check_dataset` also respects the
checker policy. A library caller can supply validated settings; this does not yet
expose a user-controlled server setting. Physical storage limits and strict wire
format constraints remain enforced invariants. Do not add an environment variable
that no runtime consumer actually reads.

## Architecture review: fixes and retained migration boundaries

The 2026-09-25 review consolidated CQ catalogue encoding/decoding, canonical RDF
union construction and dataset hashing at their shared owners. It separated the
publication adapters, removed proven unused ontology helpers and a stale worker
alias, grouped tests by domain and moved reusable setup out of collected suites.
Code documentation describes purpose and constraints; workpackage status belongs
in the implementation records. Scripts remain developer entry points, described
in [scripts/README](../scripts/README.md), not another application layer.

Repository and Docker ignore rules now exclude local state, private environment
variants, PEM keys, test environments and generated caches/reports. Deliberate
fixtures, lockfiles and public pinned ontology bytes remain versioned. The local
Mongo compose file has a purpose-based name; its existing project/volume identity
is retained so current local data is not orphaned. The deployment compose file
still describes backend/frontend and the optional durable worker.

The following cannot be resolved by deleting files or renaming modules:

- **Retained historical callers:** NER/OPA/haiu execution and the synchronous
  E2E executor were retired at `f185d5a`; `cadb03d` removed confirmed no-caller
  remnants. Historical read/copy/review/edit/merge adapters retain their distinct
  storage and authority. The [deletion inventory](workpackage1/DeletionInventory.md)
  names current owners; full semantic parity and production acceptance remain open.
  Pre-refactor ontology/result migration is outside the agreed new contract.
- **Extraction activation:** server-authorized candidate selection, queued drafts
  and correction/review now use the existing thread workspace. A reviewed real
  Core pilot and an approved immutable extraction release remain necessary.
  A modelling review or publication preparation cannot substitute for release.
- **Packaging:** isolated APIs now have enforceable application/storage boundaries;
  DMW is still one distribution. Publishing these as separately versioned Python
  packages requires a dependency/versioning decision and separate build tests.
- **Frontend size:** the 2026-09-25 audit found ten legacy components above the
  maintainability warning threshold; that count predates later caller removal.
  Refine current owners without copying flows or splitting markup arbitrarily.

These are engineering and acceptance work, not reasons to request another ontology
baseline or halt independent implementation. No claim of zero remaining technical
debt or complete end-user acceptance follows from this review.

## Shared implementation patterns

Each rule has one named owner. Adapters translate inputs and outputs; they do not
reimplement the rule. Validate untrusted input at entry, retain the resulting typed
value within the operation, and recheck only when crossing a new boundary or when
concurrent state can have changed. Authorization, content integrity, resource
policy and storage concurrency are different responsibilities, not one generic
"safety" layer.

Extract shared mechanisms when existing callers demonstrate the same semantic
operation with clean inputs. Keep domain policy in those inputs/callers, not a
collection of workflow flags. More than two levels of control-flow nesting is a
review trigger: identify a meaningful named step with a clear owner. Avoid helper
fragmentation that only hides indentation. A use-case function should read as its
own short sequence of meaningful steps, with unrelated work behind explicit APIs.
Operational limits belong to the use-case policy supplied by the caller. Lower
layers consume that policy without competing defaults or hidden clamps; fixed
wire-format and storage constraints remain the responsibility of their adapters.

| Concern | Supported owner/pattern |
| --- | --- |
| Provider work and retry budgets | GTA transport through the shared generation executor and `RunBudget` |
| Connection routing and aggregate usage | [Routing policy](../src/datamodel_workflow/generation/connection_policy.py) permits explicit connection choices; [usage reservations](../src/datamodel_workflow/connections/usage.py) atomically charge connection/project/thread/batch scopes for the same transport attempt. There is no implicit billing fallback. |
| Durable work and browser batches | [Shared worker scheduler](../src/datamodel_workflow/runtime/work_scheduler.py) bounds thread and installed-source scan claims in one lifecycle; thread/batch and import manifests keep their own durable state, while the browser submits and displays work |
| Exact content and source identity | Content-hash/RDF primitives, snapshot manifests and corpus revision contracts |
| Data and question checking | Validation checker; interpretation/release decisions remain with review/publication |
| CQ decisions | [CQ contract and decision command](../src/datamodel_workflow/threads/cq/__init__.py) resolve exact selected questions, use the [pure transform](../src/datamodel_workflow/threads/cq/transform.py), and append evidence through the existing thread repository. Generation consumes an explicitly selected frozen result through its typed artifact input; neither path grants review or publication authority. |
| Saved intermediate results | [Verified saved-artifact loading](../src/datamodel_workflow/threads/saved_artifacts.py) owns original identity and current source access. Ordinary workflow reuse additionally requires its exact input scope; CQ consolidation preserves original evidence across scopes without inheriting approval. |
| Isolated offline computation | [run_bounded](../src/datamodel_workflow/bounded_execution.py) executes an ordinary function with the caller's timeout; eight parsing/checking/building callers reuse its process lifetime, network restriction and error transport |
| Database effects | Explicit adapter inputs; publication journal and branch registry use the same injected database |
| Tests | The current capability contract; retire obsolete endpoint/mechanism tests with their implementation |

Worker outcome commits share one claim-aware retry for concurrent audit appends.
The existing queue retries only after a revision advances with the same live
attempt/token; it retains the outcome identity and never repeats provider work.
This permits notes and CQ decisions during a run without adding workflow-specific
locks or discarding a completed response. Cancellation and lost claims still
prevent stale outcomes from taking effect.

The browser's old E2E scheduler, start/progress/config endpoints and synchronous
E2E executor are removed. Thread/cohort execution and the authenticated DMW CLI
own current work; the Batch action opens the annotation batch panel explicitly.
Ordinary conversations remain collapsed. Preserve original data and new-format
unfinished work during rollout. Execution/dependency cutover is software verified;
full semantic parity, second-project and production acceptance remain open.

The audit also removed repeated candidate verification after validated loading,
replaced a validation roundtrip with a detached copy, reused parsed manifests and
catalogue decisions within checking/publication, and removed the publication
adapter's implicit global database lookup. Revision checks at commit, persisted
input verification and live provider budgets remain at their owning boundaries.
The shared isolated-call API removes each caller's pipe protocol and worker wrapper;
the domain functions return ordinary results. Invalid extracted data and failed
SHACL execution retain their distinct domain outcomes. Candidate construction and
shape-union checks now use the supplied validation timeout instead of a second
hardcoded limit.
Extraction configuration and stored attempts share one limits contract; execution
consumes the prepared attempt directly. The same input fingerprint binds execution,
stored output and human review, including source, intent, provider and budgets.
The application adapters now live together under `runtime`; their old root-level
modules were removed, with imports migrated rather than compatibility wrappers.
New slices must migrate a real caller and remove its superseded path and tests
where possible, rather than defer all deletion until the final workpackage.

Import implementation now lives under `corpus/imports`; the former flat modules
were removed and callers migrated. Staged revisions remain in the existing corpus
revision store. Generation membership, manual corrections and source identity have
separate owners: one published generation pointer replaces per-record head writes,
while manual edits remain explicit overlays. Missing records in a live Mongo scan
are uncertain observations, not deletion instructions. Durable bounded traversal
and reasoned keep/exclude decisions now have software proof; full original-source
capture and historian review remain open in D3.
Review rows use the same ordered membership query for the first and subsequent
pages. Their cursor is checked against the source pointer and corpus visibility
version; historical receipts derive statuses from their frozen pre-activation
references. They do not reinterpret an old review against today's source text.

Personal provider selection reuses the catalogue and prepared-attempt contract.
Revocation before dispatch yields a request for a new selection. A newly prepared
attempt and a retry of frozen inputs are explicit separate operations sharing the
same queue write. The profile only reports discovery status/count; model options
remain owned by the catalogue. Connection tests use the existing disposable Mongo
fixture instead of another database imitation.

`BatchService` now commits a compact manifest, ready child threads and their audit
items atomically. Prepared input remains in the existing child work/attempt history;
the root no longer copies it. Single and batch creation reuse document, attempt,
queue and BSON-budget functions. The partial-scheduling reconciler, repair route,
UI and obsolete tests are removed. Tests prove rollback, visibility before commit,
lost-response replay and aggregate inputs above the former parent limit. This
requires the replica-set Mongo already used by corpus publication. The local
refactor database had no old batch rows at migration; any other deployment must
check for pre-migration partial batches before cutover.

Draft extraction pilots pin a source cohort and candidate, then project existing
attempt/draft/review evidence. They do not infer release authority from a thread's
status. The input hash has one implementation for execution and projected review.
Generation page journals likewise store references rather than a growing root
array or another copy of source text.

## Backward audit and assigned refactoring

Implementation descriptions in the table are traceability snapshots, not a
current status ledger. See the [completion plan](RefactorCompletionPlan.md) for
current delivery order and remaining work.

| Existing boundary | Keep and reuse | Refactoring required and owning package | Proof before removing old code |
|---|---|---|---|
| [Project config](../src/datamodel_workflow/projects/config.py), [source identities](../src/datamodel_workflow/text_references.py) (WP2) | Project/corpus/document/revision/hash, exact Unicode spans | WP16/26 now install RG and a versioned non-RG store with project/corpus read/edit policy. WP27 manifests must cite those same revisions rather than creating source-record storage. This is not full corpus onboarding; a project ID alone is not authorization. | Two corpora with identical local IDs and distinct permissions; edit/import/refresh use one corpus read API and cannot alter old evidence. |
| [Snapshot cache](../src/datamodel_workflow/datamodel_snapshots), [knowledge](../src/datamodel_workflow/knowledge) (WP4/7) | Content-addressed ontology/import identity and index | WP26/29: source representation, pipeline, prompt and tool-grant identities must participate in derived-cache identity; keep corpus caching distinct from ontology ownership. | Edited source/prompt or revoked grant cannot reuse an incompatible result. |
| [Corpus source boundary](../src/datamodel_workflow/projects/corpus_sources.py), [versioned store](../src/datamodel_workflow/corpus/repository.py) (WP16/26) | One batched service for selected sources, linked records and accepted-example eligibility; exact text hashes and pinned revisions | WP26 now persists scoped manual corrections, original/current pointers, history and read/edit policy; first RG reads capture the baseline. A configured non-RG versioned adapter can add records. WP27 still owns uploads/connectors and original input provenance; WP29 owns tool grants. The record thread caller uses managed source revisions; original `RG_raw` remains historical source data, not a workflow-execution authority. | One read preserves selection order, old references remain exact, stale examples are excluded, conflicting edits are retained for review and a failed save cannot advance the head alone. Local browser/API checks passed; historian review and full cutover remain open. |
| [Prompt service](../src/datamodel_workflow/generation/prompts.py), [prompt routes](../src/datamodel_workflow/routes/prompts.py) (WP8) | Revision/hash, validated rendering, explicit personal overrides | WP29 edits stage messages and validates typed annotation/CQ/plan/model compositions in the existing generation panels. Annotation and modelling share exact personal-revision selection and source-resolved previews. PromptSet remains the only stage-order authority. Independent artifact consumers, reusable prompt blocks and bounded scoped corpus search are delivered. | Validate/save one section, bind the chosen commit to a new attempt and retain the old frozen attempt. Acceptance must prove the agreed NER/OPA user capabilities through modular recipes and owners; current status is in the completion plan. Missing write configuration remains explicit. |
| [Annotation engine](../src/datamodel_workflow/generation/engine.py), [modelling](../src/datamodel_workflow/generation/modelling.py), [executor](../src/datamodel_workflow/generation/execution.py) (WP8/11) | Explicit stage functions and single GTA completion/retry/tool loop | WP29 has a typed resolver and installed starters; CQ-only, independent model parts, verification/assessment and durable stage review have bounded D2 proof. Row 17 extends exact saved-artifact inputs through those owners; WP28 mapping remains on the same execution path. | Two materially different user-composed recipes use the same worker/executor; invalid graphs fail before calls. |
| [Request tools](../src/datamodel_workflow/generation/request_tools.py), [modelling preparation](../src/datamodel_workflow/runtime/modelling.py) (WP11) | Closed tools and frozen selected-source context | WP27/29: corpus-scoped search/retrieval skill grants intersect actual access at every call; external I/O only through connector service. Revocation stops new reads and blocks unpublished output reuse/publication pending explicit review, while protected audit remains. Current selected sources do not imply access to a whole corpus. | Forged corpus IDs, prompt injection and revoked access cannot broaden search or cache reuse; each result cites its exact revision. |
| [Threads](../src/datamodel_workflow/threads), [batches](../src/datamodel_workflow/threads/batches.py) (WP5/9/13/14) | One audit, queue, owner scope, bounded worker and idempotent commands | WP16/29: typed supported task dispatch, frozen pipeline/source selection; no separate job system per corpus. Annotation and draft-extraction batches exist. The same-recipe datamodel cohort has CQ-only browser proof and a 7/7 full NER & OPA starter integration composition check; other output-specific browser proof remains open. | Browser close/restart/retry does not duplicate jobs; carry-forward retains selected decisions and exact sources, not implicit extra access. |
| [Checker](../src/datamodel_workflow/validation), [publisher](../src/datamodel_workflow/publishing/core.py) (WP10/12) | One CQ/SHACL authority and exact reviewed candidate; SHACL checks instance data, with named-class hierarchy only from the pinned schema | WP20/21/28 bind mapping/provenance and prospective integration dataset to the report; WP22 enforces its destination revision at promotion. Raw corpus activation is not semantic integration. | Ontology individuals cannot supply missing evidence or become unintended data targets; subclass requirements still apply; unsupported required shape execution fails. Record-only conformance cannot approve cross-record integration. |
| [Legacy routes](../src/datamodel_workflow/routes/ontology.py), [RG routes](../src/datamodel_workflow/routes/regests.py) (WP15) | Source viewer/auth, historical data and useful mature review capabilities | The direct record Generate routes/dialogs are retired, but route parity alone is insufficient. Track remaining semantic parity through the current modular DMW owners and the completion ledger; the synchronous E2E executor is retired. Keep RG-specific behavior in its adapter. Historical read/review compatibility must not keep NER/OPA executors alive. | Prove each retained semantic capability in the inline frontend or CLI, including failure/retry and unfinished work, before deleting its last old caller. Clean install needs no NER/OPA/haiu executor/import/dependency; rollback preserves history and source data. |
| WP17-19/22/24 | Provider adapters, secrets, export, onboarding have separate owners | Corpus credentials and AI connections may share secret primitives but not authority or fallback. Onboarding consumes WP26-29; outbound export does not become an import path. | Changing a source or provider connection cannot silently change billed party, corpus access or publication destination. |

## Execution follows complete user outcomes

Use [RefactorCompletionPlan](RefactorCompletionPlan.md) for the current order.
D1 proves the complete existing draft journey; D2 extends the executable artifact
contract before new presentation; D3 owns source preparation and draft mapping;
D4 distinguishes model publication, extraction release and accepted export.
Provider setup can proceed independently. Migrate and remove replaced callers
throughout; final visual authoring stays last. Do not start another architecture
or postpone every deletion to a final cleanup package.

## Completion rule

The [2026-09-24 reuse audit](CleanupAudit-2026-09-24.md) records corrected duplicate
ownership and deliberately retained boundaries. Subsequent changes must name the
existing owner/callers before introducing another service, credential or check.
Annotation, modelling and thread-link preparation now consume the same
[workflow input boundary](../src/datamodel_workflow/runtime/inputs.py); neither
runtime imports the other to obtain source or example loading.

Each touched package needs a named current consumer, an explicitly owned contract and a behavior test. No RG-specific conditionals in generic stages, no competing source/prompt/pipeline stores, no user-defined executable plugins, no permission escalation through prompt text, and no duplicate provider loops. A file-size or line-count reduction alone is not acceptance. This audit records deferred refactoring honestly rather than claiming configuration agnosticism from renamed types.

## Resolver correction (2026-09-24)

The earlier Core audit confused missing dependency coverage with invalid terms.
WP4 now owns [bounded Linked Data resolution](Workpackage4.md#linked-data-resolution-and-ownership-amendment-2026-09-24)
and immutable read-only schema dependencies. WP10 owns offline checking and corpus
instance isolation. Runtime consumers reuse that manifest; they must never grant
external documents target-module ownership. Reaudit unchanged Core after these
software corrections, then propose only demonstrated source defects upstream.
