# Refactor completion plan

Updated 2026-09-29 after the bounded D2 CQ, example and record-generation
caller slices, D4a checker/viewer slices and bounded same-owner saved-stage
input proof on `refactor/datamodel-workflow`.
This is the **single current delivery order and remaining-work ledger**. The
[overall plan](../refactor_plan.md) defines product intent; existing Workpackage1–31
and Workpackage9a retain their detailed contracts and acceptance criteria.
This document groups their unfinished work into usable deliveries. It does not
create another set of workpackages or claim that existing slices close a package.

**Session handoff (2026-09-29):** the shared checkout is
`C:\Users\Johannes\Documents\MEPHISTO\datamodel-workflow-refactor` on
`refactor/datamodel-workflow`. Verified code checkpoint `b20b99d` follows
NER/OPA cutover `f185d5a` and draft-PROV-O commit `0763032`; documentation
checkpoint `c948700` records that handoff and [local acceptance](RefactorLocalAcceptance-2026-09-30.md).
Bounded no-caller cleanup `cadb03d` has offline/fresh-install/frontend proof;
the [deletion inventory](../workpackage1/DeletionInventory.md) names its retained
owners. The accompanying documentation records the verified cleanup and
remaining work. A full local disposable-service integration rerun was not
performed for that cleanup. On 2026-09-29, [CI run 36556222226](https://github.com/HisQu/datamodel-workflow/actions/runs/36556222226)
passed all four jobs at `84000587658e58926d6b21f1bb723fa60dcf8686`.
That baseline result does not cover the later saved-input slice; subsequent CI
is tracked on [PR #183](https://github.com/HisQu/datamodel-workflow/pull/183/checks).
The owned main UI is at `http://127.0.0.1:3012/app`, with the isolated scripted
trial at `http://127.0.0.1:3013/app`. The [cutover](RefactorLocalAcceptance-2026-09-30.md#ner-and-opa-execution-cutover-checks)
and [provenance](RefactorLocalAcceptance-2026-09-30.md#saved-model-draft-provenance-rdf)
records give repeatable evidence; the latter made no new provider call (2/2
scripted calls remained), and neither used paid calls. D2–D7 below remain open.
The active bounded D2 input task is row 17: added
[shared saved bindings](../../src/datamodel_workflow/generation/saved_artifacts.py),
[owner/source resolution](../../src/datamodel_workflow/threads/saved_artifacts.py) and
[maintained picker](../../frontend/src/components/threads/SavedArtifactPicker.tsx)
reuse existing [artifact references](../../src/datamodel_workflow/generation/stages/assessments.py),
[saved-draft verification](../../src/datamodel_workflow/threads/modelling_drafts.py),
CQ/acceptance source authorities and the current recipe resolver for typed
external inputs; do not add a store or runner. Preserve original producer
identities in verification/assessment artifact references: a new input alias
must not rewrite their provenance. Resolve a selected model's plan through the
same binding owner for execution, human edits, publishing and extraction.
[PR #183](https://github.com/HisQu/datamodel-workflow/pull/183) retains the pushed
baseline checks; no secret values belong in this handoff.

The user requested a tidy checkpoint before changing sessions, with the larger
architecture/sorting audit after functional completion. A read-only size audit
at pushed checkpoint `798eca9` confirmed **+114,007/-12,136**: roughly 45,000
production-code additions, 44,000 test additions and 15,000 documentation
additions. No tracked local secrets, caches, build outputs or runtime logs were
found in those paths. This is a size inventory, not a completed redundancy audit.
The later local slice through `b20b99d` was **+3,866/-8,713**; it does not describe
the whole PR. Keep reviewing ownership and removals during remaining work.

## Purpose and working rules

DMW must let researchers develop a datamodel with their source material, revise
their interpretation, and apply a reproducible extraction workflow. Johannes
represents both operator and historian; Patrick owns the continuing interface
direction. Keep the existing source/ontology work area and integrate the research
conversation and pipeline controls around it.

The implementation has reusable foundations, but progress has been scattered:
several packages describe partial capabilities, multiple documents prescribe
different next steps, and replacement/deletion has lagged feature additions.
The remedy is to finish observable user journeys through the existing owners.
Do not restart the architecture or keep every workpackage active at once.

- **One primary delivery**, plus at most one independent delivery or prerequisite
  lane. More Sol agents may split its owners, tests and review; they must not each
  invent a new feature direction. [ParallelImplementation](../ParallelImplementation.md)
  defines handoffs and integration ownership.
- Finish each change through backend, maintained UI/CLI consumer, persistence,
  failure behaviour, tests and removal of the replaced path. No backend-only
  completion claim for a user-facing requirement.
- Record software verification separately from live-provider evidence, historian
  acceptance and production readiness. Pending historical review does not block
  fixture-based software development; a fixture cannot approve a real release.
- Keep one coherent DMW refactor PR with logical commits and a short delivered/open
  checklist. Dependency-repository changes stay in their existing coordinated PRs.
- **No knowingly introduced debt:** no unused extension hooks, speculative stores,
  duplicate authority, placeholder success or permanently unowned compatibility
  code. This is a review rule, not a promise that tests prove perfect software.

## Starting point: reuse, do not rebuild

| Working capability | Evidence and current limit |
| --- | --- |
| Scoped source revisions, corrections, uploads and resumable Mongo capture | [WP26–29 handoff](../Workpackage26-29-Continuation.md); complete source preparation, reconciliation and semantic mapping remain open. |
| Core/import snapshots, examples, ontology context and shared checks | [Architecture contracts](../ArchitectureAlignment.md#module-contracts-and-independent-use); annotation and bounded model research-example sharing are software verified, while ranked quality, other example producers and official release acceptance have remaining gates. |
| Private conversations, frozen attempts, one worker, draft review and recovery | [Thread repository](../../src/datamodel_workflow/threads/repository.py), [queue](../../src/datamodel_workflow/threads/queue.py); maintain one durable run history. |
| Saved annotation/CQ/plan/model recipes, palette, preview and graph overview | [WP29](../Workpackage29.md); CQ-only, independent ontology artifacts, verification, assessment, durable in-pipeline human stage review, named prompt blocks, exact material references, accepted annotation examples and bounded scoped search are saved and reviewable. NER/OPA execution is cut over; full semantic capability parity remains open. |
| Manual CQ decisions and explicit use in the next attempt | [CQ walkthrough](RefactorLocalAcceptance-2026-09-30.md#question-only-workflow): saved initial intent, same-thread drafts and decisions; question-only generation/review uses the same runner. Questions remain unassessed. |
| Draft extraction, correction, pilot membership and return to modelling | [WP20/21 evidence](../workpackage20/Implementation.md); private saved-model-draft PROV-O projection has bounded proof, while extraction provenance, real release and accepted export remain open. |
| Personal encrypted API connections, usage guards and local Claude transport | [WP17](../Workpackage17.md), [WP18](../Workpackage18.md); do not rebuild existing counters/reservations. Other local adapters, guided setup and deployment acceptance remain open. |

At the starting code baseline `83b9fc5`, 1,026 offline backend, 206 Mongo integration
and 262 frontend tests passed; two unconfigured Fuseki tests skipped. Those browser
trials proved separate parts of the workflow. D1 now proves the connected software
journey; domain quality, all local providers and production rollout remain open.

## Delivery order and status

D1 has passed its software exit. D2–D7 remain **open**. “Active” identifies the next
engineering focus, not acceptance. Update this table when evidence changes; dated
package records are supporting evidence rather than additional scheduling authorities.

| Delivery | User outcome | Current state | Prerequisite |
| --- | --- | --- | --- |
| D1 | Complete the existing research loop in the current frontend | **Software verified**: complete deterministic browser journey, reviewed corrections and private-user isolation; historian/live-release acceptance remains separate | Existing foundation |
| D2 | Compose and revise the full research workflow | **Active**: CQ-only, independent TBox/ABox/SHACL, composed model, deterministic verification, cited AI assessment, durable human stage review, exact prompt material/accepted annotation example composition, same-recipe CQ cohort, scoped managed-corpus search, bounded NER & OPA/CQ & SHACL starter paths, same-thread multi-source CQ merge, one-question pinned-catalogue adaptation, same-owner cross-thread CQ preview, one-primary reviewed model research-example sharing/reuse, published accepted annotation input, bounded same-owner saved-stage reuse, inline RDF correction and both record callers are software verified. NER/OPA execution and dependency cutover has clean-suite proof. General saved-artifact reuse, historical input adoption, RDF merge, cross-owner/collaborative CQ sharing, full catalogue/question-set review, other example producers and full semantic capability parity remain open | D1 complete; extend the same artifact/continuation contract |
| D3 | Prepare and integrate a corpus through that workflow | Partial: revisions/imports, reviewed named line segmentation and reasoned missing-row decisions are browser verified; linguistic lemma scope, full-source acceptance and semantic mapping remain | D1 source contract; D2 for integrated mapping stages |
| D4 | Release, batch-extract and export checked results | Partial drafts/publication; reviewed current-sample CQ expectations remain separate from catalogue and accepted-fixture answers in thread publication. The read-only Core viewer uses the pinned closure and exact module bytes. Owner-only deterministic PROV-O for saved model drafts has bounded browser/test proof. The developer-PR checker job, complete provenance, real model review, extraction release and accepted export remain open | D4a model publication can follow D1 immediately; D4b extraction release uses its model receipt and reviewed pilot; D4c export uses the extraction release. D2/D3 required only for newly composed/mapped paths. |
| D5 | Connect personal models without developer assistance | Partial API/Claude paths | Existing GTA/DMW boundary; can run alongside D1–D4 |
| D6 | Finish generic project support and retire replaced code | NER/OPA/haiu execution and dependency cutover software verified at `f185d5a`; second-project generalization, new-format unfinished-work/rollback and production acceptance remain open | Migrate continuously in D1–D5; finish after retained callers have replacements |
| D7 | Use a visual, searchable pipeline research notebook | Compact thread overview only | Proven recipe/artifact/cohort APIs from D2/D4; full canvas remains the final interface slice. Unrelated provider/ResearchSpace acceptance does not block it. |

Latest bounded cleanup `cadb03d` passed 1,110 offline tests (292 integration
deselected), 58 focused checks in a fresh installation without the removed
dependency families, and 404 frontend tests across 77 suites plus TypeScript
and production build. No full integration rerun is claimed for that cleanup.
[Local acceptance](RefactorLocalAcceptance-2026-09-30.md) retains earlier cutover/provenance
receipts and exact limits. These checks do not establish historian or production
acceptance.

D3 source/import work and D5 providers can proceed independently of D2 execution
changes. D4 exporter development can use exact fixture releases before a real
historian-approved release exists. A complete original-Mongo scan, ResearchSpace
deployment or optional ODK pilot is not a prerequisite for D1. Do not serialize
independent engineering behind external acceptance, or start all lanes together.
D3 closes source preparation and draft mapping; production semantic integration
is activated only at D4's approved-release/destination gate. D6 closes backend and
CLI cutover; the remaining separate Batch presentation is deliberately replaced
in D7. These handoffs prevent circular “finish everything first” dependencies.
In particular, **model publication → draft mapping/pilot → extraction release →
accepted export** are different authorities. D4a reuses the already implemented
WP12 model publisher and can proceed after D1; it does not wait for D3. D3 may use
an exact fixture release for software proof while real model review is pending.

### Next implementation batches

These are bounded changes within the deliveries, not new workpackages. Rows
1–16 have software evidence for their bounded slices. D2 as a whole
remains open.

| Order | Named change and owner | Completion evidence |
| --- | --- | --- |
| 1 | D1 orchestrator: connect the existing fixture, current browser controls and exact record/thread references into the full draft journey | **Passed:** [repeatable local walkthrough](RefactorLocalAcceptance-2026-09-30.md#repeatable-research-loop-without-api-charges), current app/worker/checker, scripted provider and real local Git prompt adapter |
| 2 | D1 affected module owners: fix only gaps found, consolidate duplicate transition logic, migrate any replaced caller | **Passed:** saved-attempt handoff defaults replace mutable-message/link fallbacks; automatic example selection replaces the unconditional maximum; full journey and focused failure/isolation checks pass |
| 3 | D2 generation + thread owners: enable CQ-only terminal execution and initial-intent decisions, consuming the existing CQ artifact/parser and decision service | **Passed:** author from saved intent, select a versioned recipe, generate/review/revise questions, preserve drafts and verify private access. Browser, regression and boundary checks passed; [evidence](RefactorLocalAcceptance-2026-09-30.md#question-only-workflow) |
| 4 | D2 generation + checker owners: separate TBox/ABox/SHACL outputs, then add typed verification and AI assessment | **Passed:** independent artifacts and composed model retained exact identities and scoped review; deterministic ABox verification and cited AI assessment saved separate reviewed reports. The later trial used 9/9 scripted replies and no paid calls; [artifact evidence](RefactorLocalAcceptance-2026-09-30.md#independent-model-parts-and-composed-workflow), [report evidence](RefactorLocalAcceptance-2026-09-30.md#offline-verification-cited-assessment-and-reviewed-source-segments) |
| 5 | D2 thread owner: add durable human review continuation over those artifacts | **Passed for the current saved recipe:** the browser paused on a plan checkpoint, resumed the same attempt after a worker restart without replaying completed provider work, and required a separate terminal-draft review. Changes requested and a second account were exercised separately. Checkpoint and stale-review/cancel regressions preserve the distinction from model approval; no paid calls. [Trial evidence](RefactorLocalAcceptance-2026-09-30.md#paused-workflow-review-and-installed-source-absence-decisions) |
| 6 | D2 prompt/tool owners: reusable prompt components, compatible accepted annotation examples and exact material references | **Passed for the current slice:** the maintained UI saved an ordered-role recipe with a reusable block, exact historical material and accepted Ada annotation example; six scripted provider replies checked the rendered plan/model without paid calls. A second owner received only public accepted output, could not read the producer thread, and exclusion blocked a new preview while the old frozen run stayed readable. Focused tests cover old JSON identity, example validation, changed grants and source exclusion before later provider/tool work. [Repeatable trial](RefactorLocalAcceptance-2026-09-30.md#ordered-prompts-historical-material-and-accepted-examples). Scoped search is tracked in row 8; other accepted-example producers and full NER/OPA replacement remain open. |
| 7 | D2 batch/thread owners: preview one selected recipe as separately frozen per-document runs, then publish ordinary child threads atomically | **Passed for the CQ-only slice:** changing the saved recipe rejected the old aggregate hash before creating children. A fresh two-record cohort created two owner-scoped children; both paused at separate CQ review gates, survived reload, continued independently and saved reviewed CQ drafts. A second account could not read them. The trial used 2/2 scripted replies, with no paid calls or sibling replay; [receipt](RefactorLocalAcceptance-2026-09-30.md#same-recipe-datamodel-cohort). Extraction and annotation batches keep their existing contracts. |
| 8 | D2 corpus/runtime/generation owners: let a selected model stage request additional managed corpus material through one bounded scoped search tool | **Software verified for this bounded slice:** one corpus-owned native text index searches effective-current managed revisions under a visibility-version fence, with no separate store or raw-Mongo search. The installed `workflow.modelling.corpus_search` policy and current grant bound each call. Receipts freeze literal query, ranked exact revision/section evidence, caps and incomplete reasons; `candidate_count` counts effective-current matches within the raw candidate cap. Discovered evidence is cite-only; primary targets stay fixed. Completed stages retain paired calls/replies in their normal transcript/checkpoint; interrupted in-flight work has no automatic replay. Owner audit remains readable, but new use/promotion rechecks access. The maintained-browser citation/reload/privacy trial used 3/3 scripted replies; affected backend and integration checks passed; [acceptance record](RefactorLocalAcceptance-2026-09-30.md#scoped-managed-corpus-search). |
| 9 | D2 CQ/thread/UI owners: consolidate selected questions from multiple exact proposals in one owner thread | **Software verified for this bounded slice:** one ordered `source_selections` contract and pure transform retain unselected base questions, use only selected later-source questions, and record `source_selection_index` links even when both sources use `q1`. A fresh merged ID remains unassessed; old single-source history stays readable. The maintained-browser trial saved/reopened the merge, froze it in a new plan/model attempt without changing the earlier CQ attempt, reviewed the resulting draft and denied a second owner. It used 4/4 scripted replies with no browser errors; 51 affected nonintegration and 45 integration tests passed. [Acceptance record](RefactorLocalAcceptance-2026-09-30.md#same-thread-multi-source-cq-merge). Cross-thread/catalogue sharing and historian meaning remain open. |
| 10 | D2 starter/prompt owners: retain the installed NER and OPA instructions in their composed starter | **Browser verified for this bounded correction:** the pinned NER & OPA recipe ran annotation for two sources → pinned plan → pinned full Mode-A model; CQ & SHACL retained decomposed plan → TBox → ABox → SHACL → model completion. Both exact saved recipes survived reload and produced valid, reviewed drafts through the ordinary worker. The maintained-browser trial used 9/9 scripted replies and no paid calls; [receipt](RefactorLocalAcceptance-2026-09-30.md#pinned-ner-and-opa-and-decomposed-cq-and-shacl-starters). Model-example reuse has its separate proof in row 11; historian quality and legacy NER/OPA dialog cutover remain open. |
| 11 | D2 example/release/runtime/UI owners: share one exact reviewed, valid one-primary full-model research result and reuse accepted examples in the NER and OPA starter | **Software verified for this bounded slice:** explicit owner Share binds the reviewed output hash through the existing accepted slot, CAS and recovery, exposing plan explanation, TBox and ABox while keeping producer history private. The NER & OPA v2 starter freezes separate `{examples.annotation:N}` and `{examples.datamodel:N}` groups and exact accepted/source identities; example sharing grants no model-publication authority. Unit/integration checks cover a later Share from immutable reviewed history with a new hash and auxiliary-evidence checks at Share, recovery, reuse and dispatch. The maintained browser reviewed producer and consumer drafts, proved second-owner thread denial and exact group binding, then excluded Dora's **primary** source: fresh preview omitted the model example while old history stayed readable; the exact source was restored. A fixture-only legacy-text assertion failed after three replies; the failed attempt remained and an explicit retry reached a reviewed draft with three further scripted replies, six total and no paid calls. [Acceptance record](RefactorLocalAcceptance-2026-09-30.md#accepted-model-examples-in-one-ner-and-opa-starter). Cross-thread/catalogue CQ sharing, historian acceptance and full NER/OPA replacement remain open. |
| 12 | D2 CQ catalogue/thread/UI owners: adapt one exact pinned module question as a local, unassessed proposal before first generation | **Software verified for this bounded slice:** the pinned-closure menu supplies one exact catalogue row; the owner-scoped decision retains its original query, expectation and origin as evidence, derives a local proposal ID and source-qualified lineage, and leaves the reworded result unassessed. In the maintained-browser fictional HYP-001 trial, the decision was saved before generation, reopened after reload, explicitly selected in a pinned recipe preview, frozen in a new attempt and followed by a reviewed model draft; a second owner could not read it. Two harness interruptions before generation preserved the same decision and provider cursor; the completed run used 2/2 scripted replies, no paid calls or browser errors. Focused CQ/runtime, Mongo, tooling, boundary and frontend checks passed. [Acceptance record](RefactorLocalAcceptance-2026-09-30.md#one-pinned-catalogue-cq-adapted-before-generation). This one-question trial does not approve the full HYP-001 comparison, catalogue edits, cross-thread sharing or historian meaning. |
| 13 | D2/WP13/WP15 frontend owners: route individual annotation Generate from the record to the existing thread composer and retire the direct NER generation UI path | **Software verified for this bounded browser caller cutover:** the record's Generate action opens the existing annotation thread composer with its source preselected. The direct NER form, session poller/progress UI, route pair, request/timeout configuration and unused locale strings were removed; a legacy `ner-generate` URL redirects into the thread path. The maintained browser used one scripted reply to create, review and accept a draft, then rediscovered it after reload from the record's threads while historical Copy remained visible. A fixture-only assertion interruption after the valid draft was corrected; the same draft was resumed without replay or provider reset. Focused backend, Mongo, tooling, frontend, TypeScript and build checks passed, including historical Copy/Retry preservation. [Acceptance record](RefactorLocalAcceptance-2026-09-30.md#individual-record-annotation-generate-in-threads). At that checkpoint, synchronous E2E/OPA and historical copy/review remained; the later execution cutover below supersedes that status. |
| 14 | D2 CQ/thread/UI owners: select an exact decision from another datamodel thread owned by the same person as a source for one local CQ decision | **Software verified for this bounded preview slice:** `thread_decision(thread_id,item_id)` resolves one immutable collection and source hash, checks relative ancestry and current grants, and stays within the same owner/project/branch. The explicit picker reuses paginated thread listing and filtered items; the existing transform/store/CAS/lineage save a local unassessed decision. In the maintained browser, one owner reworded the exact HYP donor decision in a separate Bob thread, reopened its provenance, selected it in a pinned recipe preview and left the donor unchanged. A second owner could neither read nor reuse it. The trial made **zero provider calls and no generation attempt**; source/permission tests and frontend checks passed. [Acceptance record](RefactorLocalAcceptance-2026-09-30.md#same-owner-cq-decision-from-another-thread). This is not collaborative sharing, a new store, historian approval or the full HYP-001 comparison. |
| 15 | D2/D6/WP13/WP15 owners: route individual record Ontology Generate into the existing datamodel thread composer | **Software verified for this bounded caller cutover.** The record action opened a source-prefilled datamodel thread, restored its saved recipe after same-tab reload, froze an exact plan/model preview, reviewed the draft and rediscovered it from the record after reload. The trial used 2/2 scripted replies; a cold-entry bug was fixed before any provider call. A final zero-provider probe verified both legacy bookmarks, one-shot URL consumption and Back/Forward behavior; main HTTP/page smoke passed. The direct form, session poller/progress UI, old workflow SSE/ACK and exclusive generation routes are removed; historical review/edit/merge and CLI preview/synchronous E2E remained at that checkpoint (the latter is now retired). [Acceptance record](RefactorLocalAcceptance-2026-09-30.md#individual-record-ontology-generate-in-threads). New drafts have no publication authority or legacy ontology-version identity. Full OPA parity, historian acceptance and production cutover remain open. |
| 16 | D2 source/acceptance/runtime/UI owners: bind an exact accepted annotation for the selected source as a versioned datamodel pipeline input | **Bounded software proof passed:** the maintained browser selected a published annotation for the exact source/snapshot/accepted revision/content hash, restored the pinned recipe after reload, previewed and reviewed a datamodel attempt with 2 scripted provider replies and no annotation-generation call. A second authorized owner could reuse the published content while the producer's private thread remained denied. The normal `annotations` input port, current source access and frozen attempt identity remain the boundary; few-shot examples are separate. [Acceptance record](RefactorLocalAcceptance-2026-09-30.md#accepted-source-annotation-in-a-datamodel-attempt). General saved-artifact reuse, historical annotation adoption, real historian acceptance and full NER/OPA cutover remain open. |
| 17 | D2 generation/thread/source owners: start a compatible workflow from any selected saved intermediate artifact | **Bounded software proof passed; general row remains open:** successful same-owner datamodel outputs from exact drafts/checkpoints bind typed external recipe aliases through the existing resolver/worker, freezing actual producer identities and inherited exact source/access evidence. Tests cover revocation, model-bound plan editing/extraction and symbolic PROV lineage. The maintained browser proved selection/preview, immutable original evidence, Clear/reload invalidation and owner denial with zero new provider calls; it did not generate a new recipient result. [Acceptance record](RefactorLocalAcceptance-2026-09-30.md#same-owner-saved-stage-inputs). Generic cross-owner/private-output sharing, provisional/failed evidence use, historical adoption and broader artifact kinds remain open; published accepted annotation/CQ contracts remain distinct. No second artifact store or runner. |

D3 and D5 tasks may run beside these when they do not edit the same contract.
Before starting a later delivery, split its steps to this same size, with a named
input/output, real consumer and exit proof. Do not distribute a whole open WP to
an agent with instructions to “complete everything”.

## D1 — Close the current research loop

**Software exit passed, 2026-09-28.** The fresh browser trial followed all steps
below, including an intentionally incomplete extraction, its saved correction,
reviewed single-record pilot and return to modelling. Its CQ remains unassessed;
the trial grants no release authority. The [acceptance record](RefactorLocalAcceptance-2026-09-30.md#research-loop-evidence)
contains exact local thread/prompt identities, test evidence and repeat commands.

Two real product gaps were fixed at their existing owners: extraction handoff now
uses the selected model attempt's intent and source ID defaults; shared preparation
uses the existing automatic example policy instead of imposing a positive count on
recipes that request no examples. The unsafe fallbacks and their old expectation
were replaced. No production executor, persistence service or checker was added.
The developer fixture reuses process/keyring helpers and groups local Git/provider
I/O under [one trial package](../../scripts/research_trial).

**Outcome:** a researcher can use the current interface to inspect sources, save
intent, generate/revise a question and model proposal, try draft extraction,
inspect/correct the result and return evidence to modelling without losing history.
This first delivery used complete model recipes. Independent question-only
execution was subsequently added by the first D2 batch below.

1. Turn the existing [modelling](../../tests/threads/test_thread_modelling_routes.py),
   [CQ selection](../../tests/threads/cq/test_selection.py),
   [draft extraction](../../tests/threads/test_thread_extraction_routes.py) and
   [handoff](../../tests/extraction/test_modelling_handoff.py) proofs into one repeatable
   local browser journey. Reuse support fixtures; deterministic replies belong in
   test/developer setup, not a production branch that reports fictional success.
2. From Sources/Regest and Threads, exercise intent → current recipe → proposal →
   CQ decision → explicit next-attempt selection → revised draft → **Try extraction
   with this draft** → draft review/pilot → **Discuss model**. Include reload and
   reopen from the originating record. Preserve the existing many-to-many links.
3. Fix only demonstrated missing transitions, incompatible inputs or misleading
   controls at their owning boundary. Remove duplicate entry/lookup/render logic
   when migrating the real consumer. List any retained legacy capability explicitly.
4. Refresh the single [local acceptance entry point](RefactorLocalAcceptance-2026-09-30.md)
   with this path, exact test data, expected screens and whether an action costs
   provider tokens. Leave paid execution deliberate.

**Owners:** [runtime inputs](../../src/datamodel_workflow/runtime/inputs.py) prepare
sources; [generation](../../src/datamodel_workflow/generation) executes;
[thread modelling](../../src/datamodel_workflow/threads/modelling.py),
[extraction](../../src/datamodel_workflow/extraction) and
[ThreadDetail](../../frontend/src/components/threads/ThreadDetail.tsx) join existing
commands. Reuse the [draft-pilot contract](../workpackage20/Implementation.md).

**Exit proof:** one clean local account completes that journey without direct DB
editing during the test; a second account cannot read its private work; stale
revision, changed source, cancelled run and retry do not overwrite or duplicate
evidence. Preview and run use identical frozen inputs. D1's software exit is the
deterministic browser journey; record live-provider evidence separately, with a
new paid trial deliberate rather than a prerequisite. Johannes can repeat the software
walkthrough before approving any historical interpretation or real ontology change.

## D2 — Finish the executable workflow contract

**Outcome:** CQ generation/consolidation, annotation, planning, independent or
combined TBox/ABox, SHACL, AI review, human review and output-specific verification
can be composed through the same workflow, with editable versioned prompts.

**First batch software verified:** the bundled **Propose questions** starter runs and
revises a CQ-only proposal through the existing worker. Researchers may first
author a CQ decision from the exact saved initial request, then explicitly bind
it to that run. A question review is recorded separately from model review and
grants no extraction or publication authority. The [browser trial](RefactorLocalAcceptance-2026-09-30.md#question-only-workflow)
proved two attempts, preserved drafts, exact preview identities and private access.
Generated proposals require selected source material; manual authoring can precede
source selection. Broader shared/catalogue sources and optional CQ-Manager capture
remain open. Personal recipe choices now survive a page reload within the browser
session and restore their exact Git commit through the existing prompt service.
Unavailable or mismatched saved revisions block generation until an explicit
choice; later recipe edits do not silently select a newer revision.

**Independent artifacts browser verified:** separate TBox, ABox and SHACL starters
run through the same worker, parser and bounded checks. A complete model recipe
binds those exact outputs and supplies only the remaining summary and queries;
it does not ask a provider to regenerate the RDF. Shared owned-patch builders
serve partial and complete checks. Each partial review binds the exact draft and
stage, without model publication or extraction authority. The deterministic
browser trial used two fictional records and eight scripted provider responses;
it checked all four saved recipes, reload, preview/run identity, review, source
links and private access. This establishes software behaviour, not historical
quality. Model-to-partial revisions and invalid-draft continuation are covered by
regressions at the shared output/context owners.

**Verification and assessment browser verified:** the same worker saved a
deterministic ABox report over exact TBox/ABox/SHACL producers, then a cited AI
assessment over its bound artifact and report. Both have separate review receipts;
neither approves the model or releases extraction. The isolated trial consumed
9/9 scripted replies with no paid calls, preserved preview hashes and private
history, and demonstrated a SHACL violation. See the
[reviewed report and source trial](RefactorLocalAcceptance-2026-09-30.md#offline-verification-cited-assessment-and-reviewed-source-segments).

**Human stage review browser verified:** `review_after` saves a completed stage
checkpoint and pauses the same attempt for an owner decision. The browser trial
resumed after a worker restart from the saved plan checkpoint without repeating
its provider call, then paused at the terminal stage. Continuing that gate
created a separately reviewable draft; it did not approve a model or release
extraction. A second thread exercised changes requested and private access.
The scripted trial used 6/6 responses and no paid calls. Exact prefix, budget,
stale gate and cancellation behaviour also passed focused regressions.

**Prompt, material and example composition browser verified:** the maintained UI
saved ordered role messages and a reusable text block in an exact Git recipe
revision. A model thread used Alice and Bob as primary sources, pinned Bea's
earlier source revision as historical material, and included Ada's accepted
annotation output. Its preview matched the frozen run; all six scripted replies
were consumed without paid calls. Excluding Bea from current corpus membership
blocked a new preview before provider work while the completed attempt remained
readable; a reviewed fictional capture restored membership. A second owner could
preview Ada's public accepted output without access to her private producer
thread or turns. The [local trial](RefactorLocalAcceptance-2026-09-30.md#ordered-prompts-historical-material-and-accepted-examples)
records exact identities and the restored fixture. This establishes scoped
software behavior, not historical quality or release authority.

**Same-recipe cohort browser verified for CQ-only output:** the existing
batch service prepares one exact datamodel run per selected source, hashes the
ordered preview, rejects a changed recipe before creating children, and commits
ordinary owner-scoped threads atomically. The maintained UI can preview and
start this cohort. The fictional Alice/Bob run paused at two saved CQ review
gates, survived reload, continued each child separately and saved two reviewed
CQ drafts. The second account was denied; 2/2 scripted replies were consumed
without paid calls or replay. [Local proof](RefactorLocalAcceptance-2026-09-30.md#same-recipe-datamodel-cohort)
records its frozen hashes. This does not authorize extraction release or make
the final Pipelines workspace complete.

Version 2 currently has one selected terminal output. Every executed stage must
feed that output, so a disconnected step cannot quietly spend tokens on unused
work. Use a separate question-only recipe to explore alternatives; any future
multi-output execution needs explicit selected outputs and review semantics.

1. Continue using [PromptSet](../../src/datamodel_workflow/generation/prompts.py)
   and the [stage catalogue/resolver](../../src/datamodel_workflow/generation/pipelines.py)
   for typed named inputs/outputs and explicit artifact consumers. The terminal
   model requirement now belongs to model consumers; CQ, ontology parts and reports
   have independent saved outcomes. Add any further output only with persistence,
   display, validation and a real caller; do not introduce a parallel registry or engine.
2. Continue the delivered durable stage-review path at the thread repository/queue
   owner. Each completed source or stage is an exact checkpoint; an owner decision
   names its attempt, stage and checkpoint hash. Continue resumes the frozen suffix
   within the same attempt and budget, while changes requested closes that paused
   attempt. New upstream content needs a new prepared attempt; stale decisions and
   cancellation cannot approve changed content. A partial checkpoint grants no
   model publication or extraction authority, and AI assessment has no human
   approval authority.
3. Extend the delivered named prompt blocks, ordered messages, exact `@` source
   references and accepted annotation examples through the existing prompt
   repository and shared source picker. Bounded dynamic scoped search with
   query/result provenance and citations has software evidence; other
   example types need a real accepted-output producer. Grant checks belong to
   runtime/tool access, never prompt text or a browser flag.
   Generalize row 16's accepted-annotation input through typed recipe external
   aliases and exact saved-artifact references at these same resolver/source
   owners. A saved intermediate can seed a compatible workflow without a new
   store; its revision, producer, source, prompt/model and review derivations
   remain frozen, access is checked for the new use, and reuse grants no approval.
4. Complete CQ authoring from saved intent, decisions across explicitly authorized
   thread/catalogue sources, and deliberately shared decision/discussion evidence.
   Preserve private threads. Released catalogue changes use Git review; initial
   questions and decisions do not create annotation labels or inherit query approval.
5. Both **NER & OPA** and **CQ & SHACL** starters now have controlled browser
   runs through the real worker for their distinct bounded stage paths. Run the
   CQ-first benefice example and remaining NER/OPA capabilities before declaring
   legacy parity. Add optional CQ-Manager capture only through the
   access/provenance boundary in [WP31](../Workpackage31.md).

   Former generation-dialog controls are a minimum-functionality checklist;
   generation belongs in the inline parallel work area and inbox, without new
   popups. [Thread composition](../../frontend/src/components/threads/ThreadComposer.tsx)
   binds source and intent; [model selection](../../frontend/src/components/threads/GenerationModelPicker.tsx),
   [recipe selection](../../frontend/src/components/threads/RecipeControl.tsx)
   and [workflow preparation](../../frontend/src/components/threads/WorkflowPreparation.tsx)
   expose the model, full/ranked context, interpretation, existing-schema-term
   and example choices; [resolved preview](../../frontend/src/components/threads/WorkflowPreviewDetails.tsx)
   shows exact inputs and token estimates; [thread history](../../frontend/src/components/threads/ThreadDetail.tsx)
   carries progress, recovery and review. The old per-request ontology tag is
   deliberately replaced by the pinned Core baseline; its literal selector is
   not a parity requirement. The old chosen `annotation_version` was not passed
   to OPA, which read the latest annotation, so row 16 supplies a new exact
   accepted-input contract rather than restoring a working old binding.
   Historical annotation/example adoption still needs a reviewed adapter:
   legacy version records have no trustworthy reviewed flag, while new accepted
   results live in a separate published slot. Do not dual-write them or expose
   private producer history. The old minimum example-version control and test
   fixture are not proven equivalent to snapshot-scoped examples and the current
   reviewable test provider; migrate historical examples by explicit eligibility.

   Inline RDF correction now has [maintained-browser proof](RefactorLocalAcceptance-2026-09-30.md#inline-model-rdf-correction-and-review):
   an accepted model draft continued to an invalid human revision with a real
   checker issue and blocked review, survived reload, then a repaired revision
   required fresh review. The original draft and its provider attempt stayed
   frozen, with no new provider call. Focused checks cover failed datamodel
   Retry, saved annotation download and exact producing-attempt display; these
   were not steps in that browser trial. Multi-version model RDF merge and its
   conflict semantics remain open; the cutover's broad checks passed. Historical
   review/edit/merge dialogs are
   transitional consumers, not a modal layout to preserve. Verify each purpose
   through its current UI and backend owner before removing another old path;
   a working record entry alone does not prove full NER/OPA parity.
6. Continue the delivered datamodel cohort path through the existing batch
   preparation/child dispatch. It already reuses atomic membership, immutable
   child inputs, exact preview hashes and retry identities for the current
   selected recipe. CQ-only terminal review passed the browser; extend
   saved run discovery and other approved recipe outputs only with their own
   proof. The existing engine now passes a 7/7 integration composition check for
   a full NER & OPA starter cohort with independent child review and replay;
   maintained-browser acceptance for that output is still pending. D7 supplies
   the final canvas. Do not add another batch engine.

**Owners:** generation owns artifact computation and binding; threads own pauses,
decisions and persistence; validation owns check results; frontend controls edit
the same recipe. [run_stage](../../src/datamodel_workflow/generation/execution.py)
and GTA retain the only provider loop and request budgets.

**Exit proof:** a CQ-only run and two materially different complete starter workflows save useful
outputs; each listed stage has a consumer and output-specific tests; reload/resume
does not replay completed paid work; stale/inaccessible references fail before new
calls; preview/history expose exact prompt, examples, tools, source and artifact
revisions. The same selected recipe runs once or over a frozen cohort using the
existing [batch service](../../src/datamodel_workflow/threads/batches.py).

## D3 — Complete source preparation and semantic integration

**Outcome:** the existing Mongo corpus and an uploaded non-RG corpus can be
corrected/prepared and produce checked mapping proposals for a chosen datamodel
without RG assumptions in the algorithms. D3 does not activate accepted semantic
integration or grant export authority.

1. Define the remaining linguistic lemma scope beside the delivered named
   exact-line segmentation, retaining recipe/version/parent references at the
   source revision owner. Original text, corrected text and derived material
   remain distinguishable; earlier spans stay exact. The segmentation path
   has a reviewed store and maintained Sources
   panel. The browser trial saved/reloaded a derivative, corrected its source,
   showed the older derivative as stale and readable, and rejected a stale save;
   the original remained unchanged. RG's existing “lemma” names a record
   or subentry, not a linguistic lemmatization algorithm. Legacy abbreviation
   expansions lack exact parent/process identities: treat them as review candidates,
   not automatically trusted derivatives. Do not introduce an NLP engine merely
   to satisfy ambiguous terminology.
2. Continue whole-source review, interrupted capture and connector administration
   through the existing import generation journal. Sealed installed-source scans
   now require an explicit reasoned keep/exclude decision for each missing prior
   member before activation. The decision pins the reviewed current revision or
   absence, preserves prior evidence, and is fenced by the preview and corpus
   visibility version. A fictional browser scan proved keep and exclude, a stale
   preview rejection, activation and private access; [trial evidence](RefactorLocalAcceptance-2026-09-30.md#paused-workflow-review-and-installed-source-absence-decisions)
   records the exact hashes. The full original-Mongo scan and human review
   remain. An observed absence is not automatic deletion;
   upstream Mongo remains read-only.
3. Implement deterministic cleaning/mapping as configured functions consumed by
   D2 stages. Ambiguous interpretation becomes a reviewable proposal, not hidden
   cleaning. Reuse the prospective dataset checker for additions/replacements/
   removals and bind the proposed result to the exact destination revision. D4
   owns the later approved-release/destination check at activation/export.
4. Test source refresh and example eligibility together. Share source access with
   generation and scoped tools; do not add another upload or search store just
   for threads. Index the authoritative revision collection at the corpus owner
   when bounded search needs it. Coordinate neutral IDs with D6 before
   persisting new forms.

**Owners:** [corpus service/repository](../../src/datamodel_workflow/corpus),
[imports](../../src/datamodel_workflow/corpus/imports), project source adapters and
the [WP28 mapping boundary](../Workpackage28.md). Source activation does not approve
semantic integration. Validation and publication retain that separate authority.

**Exit proof:** RG and a non-RG fixture with colliding local IDs remain isolated;
restart/replay yields the same import receipt; edits/derivatives preserve original
evidence; a changed destination invalidates mapping approval; SHACL detects
cross-record violations in the prospective dataset. Run the full chosen Mongo
capture as separate acceptance evidence before production connector release.

## D4 — Release, extract in batches and export

**Outcome:** reviewed model/shape/CQ and prompt/provenance contracts can be released,
applied to a cohort, and exported with an auditable link back to sources and review.

1. **D4a — Model publication.** After D1, reuse WP12 to publish the exact reviewed
   model/shape/CQ bundle. Its authenticated synthetic staging replay already passed.
   Real publication needs the actual source interpretation, CQ expectations and
   SHACL requirements reviewed by Johannes; engineering uses exact fixture releases
   meanwhile. This supplies the model receipt for later mapping and extraction.
2. Close WP12's remaining developer-PR checker wiring and legacy upload/merge
   bypass inventory before real release. The atomic publisher, its UI and
   authenticated synthetic staging replay already exist; extend their coverage
   rather than implement publication again. The read-only Core viewer now resolves
   the same pinned 15-module closure as generation and loads the selected module's
   exact bytes without a separate source configuration. The local browser switched
   from combined to `rgo_core`, kept closure `e2779fd365dc41dafbf4058ea639f42df45f20c5be780c75d60054da7bb8b5d7`
   across reload, showed Raw/Structured and collapsed warnings, and reported no
   page errors. This viewer proof has no release authority.
   The reviewed [thread publication preparation](../../src/datamodel_workflow/publishing/preparation.py)
   now supplies separate current-sample answers for applicable CQ IDs to the
   [release check](../../src/datamodel_workflow/publishing/core.py), preserving pinned
   catalogue and accepted-fixture answers. A changed or empty current answer
   cannot inherit the base example's expectation; missing or failed current
   reviews block that thread release, while out-of-scope CQs do not require a
   sample answer. Focused [publication tests](../../tests/publishing/test_publish_atomicity.py)
   cover the boundary. The separate developer-PR checker job still needs a
   trusted strict policy and current-sample answer input from the pinned review
   source. This software fix does not provide Johannes's real reviewed answers
   or authorize a real publication.
3. **D4b — Extraction release.** Complete provenance RDF mapping and the explicit immutable extraction release,
   reusing [candidate preparation](../../src/datamodel_workflow/extraction/candidate.py),
   [publication](../../src/datamodel_workflow/publishing) and existing pilot membership.
   Draft trials remain usable before release; they cannot become accepted exports.
   A real extraction release requires its matching reviewed pilot and approved
   provenance/acceptance policy. Finish held-out model/context comparison and
   review expected answers (including empty/not-applicable), authored labels and
   source interpretation with Johannes. Keep the selected Core baseline; obtain
   new semantic approval only for the actual proposed changes/release.
   Generate PROV-O symbolically and deterministically from persisted facts in
   the existing private audit: stable artifact/activity/agent IDs, exact versions
   and timestamps, actual human/model events, uses, derivations, revisions and
   reviews. Derive links from persisted workflow events and tool receipts, not
   claims in model text; an LLM must not author provenance triples or fill in
   missing facts. Keep this in a separate RDF provenance graph linked to
   artifacts, without automatic Core/domain ontology edits or unreviewed new
   `fco_extraction` terms. Authorized public export cannot expose private
   prompts, keys or transcripts.

   **Bounded draft proof:** the owner-only
   [`GET /api/threads/{thread}/drafts/{draft}/provenance`](../../src/datamodel_workflow/routes/thread_modelling.py)
   projects verified saved attempt/input/source/prompt/snapshot/stage/review and
   human-revision facts into canonical N-Triples with an exact SHA-256. The
   [browser trial](RefactorLocalAcceptance-2026-09-30.md#saved-model-draft-provenance-rdf)
   downloaded byte-identical revision-3 graphs, checked plan use, two human
   derivations and fresh review, denied another owner and made no provider call.
   Affected offline and integration checks passed. This covers saved
   modelling/CQ/model-part/report drafts, not every annotation, extraction or
   CQ-decision artifact. Missing acceptance actors/times are not invented.
   Historical owner audit remains readable after source exclusion, while new
   editing/reuse checks current grants. Accepted public RDF publishing, complete
   FAIR provenance and the extraction release remain open.
4. Complete released batch policy, correction, acceptance and quality reporting
   through the existing worker/cohort/attempt contracts. Verify the WP21 200-document
   target and controlled rate limits without allocating all work in the browser.
5. **D4c — Accepted delivery.** Implement accepted-only deterministic RDF export, graph identity, checkpoints
   and idempotent retry. Bind destination revision and post-write CQ checks to the
   exact release/batch. Fuseki SHACL is a supported store capability; QLever also
   needs a tested path. Do not assume QLever provides Fuseki's SHACL/write semantics:
   retain the shared pre-publication integration check and explicit store adapters.

**Owners:** extraction owns draft computation, validation owns conformance,
publication owns reviewed release authority, WP22's export boundary owns delivery
and store verification. Provider calls, corpus reads and Git logic are reused.

**Exit proof:** synthetic release-command, pilot and export tests succeed through
real local HTTP, Mongo and disposable Fuseki, then the supported QLever path; repeated/interrupted
delivery does not duplicate accepted output; changed destination/release/check
identity is rejected. These prove software only. Real accepted export requires
the historian-reviewed model, approved provenance/acceptance policy, matching
reviewed pilot, immutable extraction release and current destination identity.
Those release gates are never manufactured from passing synthetic tests.

## D5 — Finish personal provider setup

**Outcome:** a user can configure a personal API key or supported local provider,
understand usage limits, and recover a disconnected/revoked connection.

Reuse encrypted connections, transactional call/token guards, profile controls and
the paired runner. Finish GTA-owned OpenAI/Gemini local adapters alongside the
existing Claude path, guided install/sign-in/update, supported Windows/macOS
acceptance and production key rotation/restore. API support for KISSKI, OpenAI,
Gemini and Anthropic is distinct from local subscription authentication.
Usage charts may display measured calls/tokens; unknown provider quota/cost remains
unknown. Complete project routing policy without silent billing-party fallback.

**Exit proof:** clean-machine install/pair/sign-in/run/update/revoke for every
advertised provider/OS combination; exact selected model/owner/connection at
dispatch; disconnect/unknown outcome cannot trigger automatic duplicate spending;
budget reservation concurrency and secret isolation pass. Record provider-supported
authentication and deployment terms before enabling that local route for release.
The shared runner is not a shell executor controlled by arbitrary prompt content.
Evaluate GTA provider-session reuse and measured token/cost savings here after
correctness; the durable DMW history must remain sufficient without a session.

**Owners:** GTA adapters; [connections](../../src/datamodel_workflow/connections),
[runners](../../src/datamodel_workflow/runners), [DMW Connect](../../connect/README.md),
and existing profile components. This lane can progress while D1–D4 are reviewed.

## D6 — Complete generalisation and legacy cutover

**Outcome:** a new project uses explicit configuration, and the supported install
no longer needs the superseded NER/OPA/haiu workflow stack.

Migrate neutral document/segment/task and embedding identities at their owning
interfaces; RG naming stays in its adapter. Use a real second project for
configuration/publication/extraction proof and later ResearchSpace entity links.
Do not wait until the end to remove replaced callers: follow the existing
[caller inventory](../workpackage15/Implementation.md#caller-inventory-and-removal-conditions)
during every delivery. NER/OPA/haiu execution and the synchronous E2E executor
have been retired in favour of the modular DMW thread/cohort worker and CLI.
Finish remaining semantic capability parity through those owners. Historical
record read/review adapters may remain for identified callers; pre-refactor
ontology/result migration is outside the agreed scope and does not gate rollout.

At `f185d5a`, the cutover's clean environment had no NER/OPA/haiu installation;
the [offline, disposable-service and frontend checks](RefactorLocalAcceptance-2026-09-30.md#ner-and-opa-execution-cutover-checks)
passed against the exact code, and the refreshed main app passed a read-only
deep-link/auth smoke. This is the execution/dependency cutover, not D6's
second-project, new-format unfinished-work/rollback or production exit.
The current [bounded deletion audit](../workpackage1/DeletionInventory.md)
removes confirmed no-caller helpers, duplicate setup and obsolete fixtures
while retaining historical review, active batches and source/provenance/retry
coverage. The [verified bounded results](RefactorLocalAcceptance-2026-09-30.md#ner-and-opa-execution-cutover-checks)
do not include a full integration rerun. The whole-PR redundancy
audit remains separate and D6 stays open.

**Exit proof:** clean install and all retained frontend/CLI paths run without
OPA/NER/haiu runtime imports or executors; no caller needs retired progress/session routes;
obsolete implementation tests and dependencies are removed with their code.
New-format history, source revisions and unfinished work survive the documented
drain/backup/rollback rehearsal. Pre-refactor ontology/result migration is not an
exit gate; no original data purge. Prove non-RG end-to-end behaviour using configuration, not another core conditional.

ResearchSpace deployment acceptance requires its actual site/operator; develop
the adapter and test its contract beforehand. Optional separately published Python
packages are not required: independently callable module APIs are required.

## D7 — Deliver the final Pipelines workspace

**Outcome:** one dedicated Pipelines tab is the visual research notebook for saved
recipes, past runs, inputs, outputs and linked discussion/review.

After the required recipe/artifact/cohort contracts work, expose the existing recipe/catalogue
with the selected React Flow component, shared palette and text-first prompt
editor. Support single-record trial and cohort execution from the same recipe,
search/reopen past runs and navigate to exact artifacts and threads. Graph layout
is presentation state; only executable changes create a recipe revision. Versioned
CQ edits remain with thread decisions or the reviewed Git catalogue.
Current text-first recipe/run controls improve within D2. Full graph authoring is
last; external ResearchSpace availability or an unrelated provider/OS approval
cannot block a browser trial of the proven pipeline contracts.

**Exit proof:** the same saved recipe prepared from the graph and existing editor
has the same executable identity; moving nodes creates no semantic revision;
keyboard/reference editing works; run results remain accessible after reload.
Johannes co-designs the usable composition/audit flow with Patrick. Replace the
separate Batch interface only when its retained capabilities are exposed here,
then delete its obsolete presentation/tests. Do not add another scheduler or store.

## Scope traceability: no remaining requirement gets lost

| Existing contract | Delivery of remaining work |
| --- | --- |
| WP1–5: baseline, project/GTA/snapshot/thread foundations | D1 integrated proof; D4 domain/release and webhook acceptance; D5 provider/upstream support; D6 rollout |
| WP6–7: examples and context quality | D2 configured vector production and shared modelling/example consumer using D3/D6 neutral identities; D4 reviewed held-out ranking/quality. Keep full-context baseline until measured cutoff is justified. |
| WP8–10 and WP9a: prompts, worker, inbox and checker | D1 complete current loop; D2 composed stages/review; D4 release checks; D7 final presentation |
| WP11–12: model design and checked publishing | D1 software loop, D2 composition, D4a reviewed-answer scope and real release/quality (D4a item 2 above) |
| WP13–15: consumers, continuation, deletion | D1 continuity, D2 stage resume, D5 measured provider-session reuse, D6 backend/CLI cutover, D7 final Batch presentation replacement |
| WP16–19: projects and personal providers | D3 source configuration, D5 provider/installer acceptance, D6 real second project |
| WP20–22: provenance, extraction, export | D1 draft trial; D4 immutable release, graded batch, Fuseki/QLever export |
| WP23–24: neutral storage and ResearchSpace | D3 neutral new input contracts; D6 remaining migration and deployment integration |
| WP25: optional ODK/ROBOT | Separate bounded pilot; integrate only proven checking/build value through existing validation/release owners. Never a prerequisite for unrelated deliveries. |
| WP26–28: source preparation, imports, mapping | D3, with final consumer retirement in D6 and destination export enforcement in D4 |
| WP29–31: composed research, notebook, CQ decisions | D2 executable tools/prompts/artifacts/CQ collaboration; D7 final workspace; optional CQ-Manager capture stays behind its provenance/access checks |

## Completion gate for every delivery

Before accepting a change, its reviewer must answer:

1. Which current user action needs this code? Which existing owner/API handles it?
   Which path/test/dependency is replaced or deliberately retained, and why?
2. Is the rule implemented at the highest meaningful shared owner? Pure domain
   transformation, I/O, authorization, configuration and presentation stay separate.
   Generalise only a demonstrated semantic operation with real consumers; avoid
   flag-heavy helpers. Keep functions as named steps, shallow control flow and files
   around 500 lines where the responsibility permits, not arbitrary fragmentation.
3. Does runtime actually supply the promised configuration? Do source, prompt,
   grant, model and artifact changes invalidate the appropriate prepared identity?
4. Do focused behavioural tests cover the changed invariant and adverse case?
   Does real HTTP/Mongo/browser integration prove the consumer? Full relevant
   regression/type/build checks follow integration; do not add tests preserving
   removed internal mechanics or run costly providers for routine regressions.
5. Can Johannes reproduce the outcome through the maintained interface with a
   short guide? Is remaining domain/external acceptance recorded separately?

Record failures as concrete work in the owning delivery. Do not add a downstream
fallback that hides an invalid upstream contract. No delivery is closed by test
counts, line-count reduction or a screenshot alone.

## Open decisions and when they matter

| Decision/evidence | Needed for | Work that continues before it |
| --- | --- | --- |
| Historian-reviewed real CQ/shape/label expectations and quality examples | D4 real release and measured retrieval quality | D1–D3 software/fixture execution; no repeat baseline-selection question |
| Dedicated read-only account for original Mongo | D3 production connector release | Existing account is authorized for read-only testing; no writes to the original source |
| Provider supported authentication, deployment terms and signing/distribution setup | D5 advertised local-provider/OS release | Implement adapters, local protocol and clean-machine test harness; do not imply unsupported subscription access |
| Real second corpus/project and ResearchSpace destination | D6 real deployment acceptance | Non-RG fixture, neutral contracts and adapter implementation |
| Daniel's intended CQ-Manager revision and project-access/provenance fixes | Optional D2 external capture | Native CQ authoring/decisions and explicit sharing |
| ODK pilot result and OWL-RS evaluation | Optional tooling/store additions | Required Fuseki and QLever work; no competing OWL-RS implementation |

No deadline or effort budget is supplied; do not invent calendar commitments or
percent-complete numbers. Estimate the next bounded delivery after its gap audit.
The agreed assumptions remain: preserve the original checkout; build on the
refactor branch/Core baseline; RG is the first corpus, not an architectural limit;
full visual pipeline authoring comes last. No new user decision blocks the next
D2 software batch.
