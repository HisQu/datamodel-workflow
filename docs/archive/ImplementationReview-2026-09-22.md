# Implementation review and work-package map

**Current execution:** use the [completion plan](../RefactorCompletionPlan.md) for
delivery order, open work and acceptance gates. This document preserves the
original findings and package dependency map; its dated progress entries are
historical evidence, not a competing current status ledger.

Reviewed: 2026-09-22. The findings below record the original source review. Workpackage1 baseline tooling and bounded cleanup are now implemented in the separate refactor worktree; see its [execution record](../workpackage1/README.md) for current evidence and pending domain approval.

Start with [Workpackage1](../Workpackage1.md). The original [Draft v5 plan](../refactor_plan.md) is preserved with a dated execution clarification. **Workpackage1â€“Workpackage24 are execution packages, not a renumbering of the draft's WP0â€“WP17.** Each package records its original-plan mapping, dependencies, code entry points, steps, observable acceptance criteria and design requirements.

**ODK amendment (2026-09-22):** [Workpackage25](../Workpackage25.md) adds a bounded optional
ontology check/build pilot alongside the existing path. [ODKIntegration](../ODKIntegration.md)
explains the CQ/SHACL flow, primary-source findings and ownership boundaries. Targeted
changes affect packages 4, 10, 12, 20 and 22; no ODK dependency is added to unrelated work.
The original plan's automatic OWL-to-SHACL and nonempty-CQ language is corrected to agree
with the existing implementation specifications. Neither the pilot nor any tool was run.

**Intent and sequencing refinement (2026-09-22):** [IntentCQWorkflow](../IntentCQWorkflow.md)
defines the initial request -> generated questions -> design -> checking -> review loop.
Neither prewritten questions nor reviewed expected answers are prerequisites for starting
Mode A. New expectations remain unassessed until reviewed; required release regressions
retain their gates. [Workpackage2](../Workpackage2.md) is now four bounded foundation slices,
with a scoped ontology-file read as its first consumer. It is now implemented and verified
locally; see [the WP2 execution record](../workpackage2/README.md).

**Execution update (2026-09-23):** backend capabilities through WP10 now have
implementation records and tests. WP4 still needs the selected Core baseline's
missing module/import/artifact contracts before activation; WP7 ranked context
needs reviewed benchmark cases; the authorized
[WP9a inbox prototype](../Workpackage9a.md) is an intermediate maintained-interface
baseline that Patrick can evolve for WP13 integration.
These are distinct from passing backend mechanics. See [local review](RefactorLocalAcceptance-2026-09-30.md),
[worker handoff](../workpackage9/Implementation.md) and [validation boundary](../workpackage10/Implementation.md).

**Corpus import update (2026-09-24):** [WP27](../Workpackage27.md#current-implementation-boundary)
now has a bounded CSV/JSON/text upload and installed-Mongo sample through one WP26
revision store and reviewed atomic activation. The first chosen corpus source is
the original application's `UserData.RG_raw` (71,503 records); its registry has no
`Core` branch or collection. Daniel's six-module Core commit
`ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4` is a separate ontology baseline,
and `core2duo` is not an approved substitute. The source's inspected account has
read-write capability, so a dedicated read-only production account remains a gate.
Durable worker paging, full refresh/removal reconciliation, connector administration
permission and historical acceptance remain open. Local steps are in the
[WP27 acceptance note](../workpackage27/LocalAcceptance.md).

## Scope and evidence

**Main-path continuation (2026-09-24):** the [WP26â€“29 handoff](../Workpackage26-29-Continuation.md)
records delivered owners/contracts and remaining work so later slices reuse them.
The priority is WP11/12 real-source modelling and reviewed publication, then WP20/21
candidate and extraction pilot. [RealCoreReview](../workpackage11/RealCoreReview.md)
records a real KISSKI proposal/correction on RG `10100081`; both attempts remain
unapproved and fail technical checks. This supersedes earlier Core-unavailable
status, not the pending semantic/quality/release gates.

**Recipe and import slice (2026-09-24):** [WP29](../Workpackage29.md) now exposes
supported stage/prompt editing and structural preview in the existing generation
panels. The task-aware prompt service and both runtimes share exact personal Git
selection; prepared attempts retain frozen bytes. No prompt store or executor was
added. [WP27's whole-import contract](../workpackage27/WholeImportActivation.md) records
the repository visibility migration required before background paging. Current
bounded imports share one stale-head check for review and activation; a provenance
race with unchanged text is covered by a real Mongo regression.

**Shared corpus visibility (2026-09-24):** existing edits, initial capture and
bounded imports now advance one corpus version atomically. Reviews and source-list
cursors bind that version. One repository snapshot path replaces the previous
batch-read path, and the existing Sources view handles stale pagination with a
refresh. The [next generation migration](../workpackage27/WholeImportActivation.md#delivery-slices-and-proof)
still has to move current/exact/history readers together before full-source paging.

**Core activation update (2026-09-24):** the selected six files now resolve with
nine exact external module pins through the existing snapshot source/cache.
Current and historical local HTTP reads pass, and a Mode A request for `10100081`
prepares without a provider call. Three undeclared files retain explicit provisional
manifest identities; official identity and semantic release review remain open.
See [CoreReleaseInputs](../workpackage4/CoreReleaseInputs.md). WP29's first slice now
shares installed recipe validation across the two existing engines; the supported
stage/prompt editor is delivered. General composition and scoped skills remain pending.

The supplied Harness path contains no repository or plan in this environment. The matching files were found at `C:\Users\Johannes\Documents\MEPHISTO\datamodel-workflow`; these documents sit beside that plan.

Inspected DMW commit: `847dbd441a6069c07f92094bbb9c0ef95d6d9f77`. The original plan and `docs/references/` were already untracked. They were preserved in the original checkout; dated amendments and implementation specifications now live in the separate `datamodel-workflow-refactor` worktree. Code was reviewed through generation/preview, annotation/review, branch storage, workers/progress/events, GitHub/cache/publishing, frontend callers, tests and dependency declarations. This is a source review and focused baseline, not a production audit or proof of all external integrations.

Sibling repositories were inspected as supporting evidence, **not assumed to be the installed versions**:

| Local repository | Inspected HEAD |
|---|---|
| GTA | `0d0f80ee9b50faf6ca71ad469d44b98e71f2416c` |
| Embedding | `bd7b237879b55507b2f5c68a9672ad46997461c8` |
| MongoDBAPI | `e96c3ee06c17ed5d7679cec154eb9b0c9f626cd2` |
| Ontology-Development | `d9cb1be622f8c9b17f4ab3dc5c88439f1d6e642d` |
| OPA | `6455aeda2cf1b3680ee261d261153c70e9481827` |
| NER | `f465114b0d61844ee8d68372d2a1f5e12c58c563` |

Use [pyproject.toml](../../pyproject.toml) and [uv.lock](../../uv.lock) to establish actual installed/released dependencies before implementing. For example, DMW pins a different GTA revision from the sibling HEAD. Sibling code links are relative to the local multi-repository layout; translate them to pinned upstream links when sharing outside that layout.

### Workflow observed at the original review

1. Frontend generation forms called NER, ontology or e2e routes. The former browser workflow runner started polling and a terminal event wait together; individual record Generate actions now enter threads.
2. Routes create branch-scoped placeholder domain records, start background work, and use `background_workers.py` to invoke NER/OPA.
3. Generation writes results into domain collections before final review in parts of the flow; placeholder behavior differs by route. There are existing review/accept/copy routines worth preserving, but no single thread/draft/accepted-result model.
4. Review and acceptance generally identify work using document/branch/version. The MongoDBAPI branch stores enforce a unique document/version pair.
5. Merge review uses the existing ontology_merging library; publication calls several GitHub file writes and then creates a tag.
6. GitHub responses, viewer data, merge targets and prompt preview have separate caching behavior.

The first replacement path is: HTTP adapter â†’ thread service â†’ durable worker â†’ shared engine â†’ thread draft/report â†’ acceptance service â†’ accepted domain artifact. Snapshot/cache and provider/retrieval contracts are injected at their actual I/O boundaries. No handler calls another handler; no stage owns persistence.

## Critical findings

Severity here describes risk to the implementation path. â€œObservedâ€ identifies current code; â€œdesign gapâ€ identifies an unresolved target contract.

### R1 â€” Baseline and ontology inputs have drifted

**High; observed.** Draft section 1 names six modules including `fco`/`fco_extraction`/`rgo_events`. The inspected ontology checkout instead contains [rgo_core.ttl](../../../Ontology-Development/src/ontology/rgo_core.ttl), [rgo_provenance.ttl](../../../Ontology-Development/src/ontology/rgo_provenance.ttl), persons/assertions and other modules. This does not establish the current remote PR status. Pin the actual intended core before gold fixtures, vocabulary-specific validation or provenance generation.

**Follow-up evidence:** the [core baseline](../workpackage1/CoreOntologyBaseline.md) now pins
the requested six-module `core` candidate at `ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4`.
Its unresolved ontology declarations, import identifiers and external pins remain WP4
inputs. This candidate pin does not mean the import closure or domain gold set is approved.

The plan reports 706 lines for NER routes; [routes/ner.py](../../src/datamodel_workflow/routes/ner.py) has 998 physical lines in this checkout. Its copy-draft endpoints are part of the real frontend contract. Recount before using line reductions as evidence. **Resolution:** Workpackages1, 4, 20.

### R2 â€” Project identity and snapshot contracts arrive too late

**Critical; design gap.** Original WP3â€“WP8 already need accepted example scope, source paths, task config, document references and closure identity, but the full project schema is postponed to WP12. WP7 requires module contract commits before WP13 implements modular publishing. The draft dependency list also omits WP2 as a practical prerequisite for WP4's cached snapshot index.

Bring forward the minimum stable scope/config/snapshot boundaries and atomic module publish path; defer broad configuration UX and neutral renaming. **Resolution:** Workpackages2, 4, 5, 12; completion in 16 and 23.

### R3 â€” Unchanged payloads cannot represent multiple drafts unambiguously

**Critical; observed plus design gap.** [Annotation review/accept models](../../src/datamodel_workflow/api_models.py) and [ontology review calls](../../frontend/src/components/ontology/OntologyReviewDialog.tsx) largely use document/version/branch, while the target permits several threads for that identity. The [domain uniqueness indexes](../../../MongoDBAPI/src/MongoDBAPI/collection_scopes.py#L232) also cannot store multiple drafts in the old location.

Keep drafts in threads, add explicit draft/thread identity to the new flow, and define a conflict for ambiguous legacy calls. Required modelling intent and review of shape/CQ diffs also need small actual UI changes. â€œIssue filedâ€ cannot satisfy those gates. **Resolution:** Workpackages5, 9, 11, 13.

### R4 â€” Current publication is not an atomic catalogue release

**Critical; observed.** [_upload_ontology_files_to_github](../../src/datamodel_workflow/routes/ontology.py#L444) writes raw TTL, processed TTL, guidelines, version and changelog separately, then reads head for tagging. Extending that sequence with shapes/CQs would violate D22's same-commit requirement and allow partial publication.

Build a complete tree and one commit based on the reviewed head, use a non-forced branch update and tag the exact commit. GitHub describes the treeâ†’commitâ†’reference sequence in its [Git trees API](https://docs.github.com/en/rest/git/trees#create-a-tree) and [reference update API](https://docs.github.com/en/rest/git/refs#update-a-reference). Persist a small recovery record for tag/Mongo failures; no cross-system transaction is implied. **Resolution:** Workpackage12.

### R5 â€” Cache identity is incomplete, and one key can collide across branches

**Critical; observed plus design gap.** [get_target_ontology_context](../../src/datamodel_workflow/ontology_merge_review.py#L78) caches by normalized version, independent of the supplied content loader. Two branches with version 0.1.0 can reuse the first target. [Annotation labels](../../src/datamodel_workflow/annotation_labels.py) come from main rather than the selected snapshot.

The target's `closure_sha256 + builder version` is insufficient for results that also depend on ABox, query text, example set, inference/severity policy or knowledge configuration. Short descriptions may include related labels absent from a term-only hash. Embeddings need model/preprocessing identity too. **Resolution:** Workpackages4, 6, 7, 10. Add explicit cross-branch collision and cache-invalidation tests.

### R6 â€” Acceptance and authorization need a concrete persistence protocol

**Critical; design gap with code evidence.** Domain writes and linked annotation/ontology updates are separate operations in [branch_storage.py](../../src/datamodel_workflow/branch_storage.py) and the accept routes. Multiple concurrent threads require revision checks, idempotency and recoverability. MongoDB documents single-document atomicity and the distinct requirements for multi-document operations in its [atomicity guidance](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/).

Also, `progress_sessions.py` retried an unmatched owner-scoped update using session ID alone. Do not copy that fallback into threads. Preserve scope checks throughout recovery, acceptance and runner dispatch. **Resolution:** Workpackages2, 5, 17, 23.

### R7 â€” Dropping leases does not remove concurrency and retry problems

**High; design gap.** C8 is reasonable for a genuinely singleton server worker, but rolling deployment overlap and remote runners still need ownership rules. Cancellation can race a provider result; a timeout does not prove the external call stopped. GTA retries and DMW rate-limit requeueing must have one bounded policy.

Use atomic claims and attempt fencing immediately, prohibit overlapping server workers, mark interrupted runs failed, and require explicit retry. Remote dispatch needs expiry/deduplication even before multiple server workers. Per-process GTA limits are not installation-wide limits. **Resolution:** Workpackages3, 9, 18.

### R8 â€” One canonical state can still need two temporary transports

**High; observed at the original review.** The former browser workflow runner started both event waiting and polling for legacy single-run dialogs. Browser Batch and individual record generation have since moved to durable threads; their direct browser event/progress transports were retired. The synchronous E2E diagnostic and historical review paths remain separate.

Use one persisted thread outcome with read-only compatibility projections, then switch the frontend and remove unused transports. Specify final statuses, cancellation reasons and draft revisions centrally; do not let progress percentages become a second state machine. **Resolution:** Workpackages5, 9, 13, 14.

### R9 â€” Cost and quality comparisons need controlled inputs

**High; design gap.** Historical prompt costs come from the old ontology, while the target uses a clean core with no accepted examples. A reduction cannot be attributed solely to ranking. Port prompts on frozen inputs, then compare the same new snapshot, model, documents and review rubric.

Budget full plus brief term context, tool results and output. Cost caps require meaningful unknown-cost handling; novelty detection alone cannot stop endlessly novel requests. Context correctness must not depend on provider sessions. **Resolution:** Workpackages1, 6â€“8, 11, 14.

### R10 â€” Tool and query failure policy is too permissive

**Critical; design gap.** Section 7.5 says tool failures never fail a run. Optional retrieval can degrade with a warning; failed authorization, missing required snapshots or unavailable validation cannot safely do so. Required checks must not become a pass because the checking mechanism failed.

Generated SPARQL and shape execution need scoped datasets, forbidden external access/updates, and bounded execution. Query/update forms and result forms are distinct in the [SPARQL query specification](https://www.w3.org/TR/sparql11-query/). **Resolution:** Workpackages10, 11. Treat input limits as operational safety bounds, not arbitrary prompt wording.

### R11 â€” Nonempty CQ results and OWL-to-SHACL translation are not adequate oracles

**Critical; design gap.** â€œEvery CQ returns an answer on this ABoxâ€ fails for corpus comparisons, negative questions and legitimately absent evidence; a wrong query can also return nonempty unrelated data. CQs need applicable datasets, expected ASK/SELECT outcomes and reviewed fixtures. TBox union alone does not supply an inference regime.

RDFS domain/range describe inferred typing, not required property presence; see [RDF Schema](https://www.w3.org/TR/rdf-schema/#ch_domain). SHACL separately defines targets, value and count constraints, reports and severities in the [SHACL specification](https://www.w3.org/TR/shacl/). Generate candidate constraints only for a documented supported subset and review them. Distinguish schema terms from instance IRIs and built-ins when checking dangling references. **Resolution:** Workpackages10, 11, 20â€“22.

Reviewed expectations gate correctness claims and required release tests, not initial
question generation. A user's ordinary request generates proposed CQs that guide design
before queries and expected answers are ready; see [the iteration flow](../IntentCQWorkflow.md).

### R12 â€” Release and Mode B gates are underspecified or ordered backwards

**Critical; design gap.** D18's severity/reviewer/version policy remains open, while batch auto-accept depends on it. Warning-only generated shapes cannot establish production acceptance quality. â€œSampled review agrees within your marginâ€ has no testable threshold.

Original WP14 asks for CQs against a store before WP15 exports data. Define release policy/provenance first, run batch checks against accepted artifacts, then verify the actual exported dataset. Keep schema/catalogue changes manually reviewed even if a batch opts into accepting valid data. **Resolution:** Workpackages10, 12, 20â€“22. Defer automated Mode B under C14 until a real project needs it.

### R13 â€” Personal connections comprise several independent deliveries

**High; design gap.** Original WP11 combines credential storage, policy, GTA CLI support, gateway, installers, signing, login UX and usage. An empty temporary directory does not constrain a CLI's filesystem/shell/network capabilities. A signed installer does not guarantee that every OS shows no warnings.

Split API-key/usage support, runner protocol/execution and signed distribution/usability. Verify current official provider terms and supported restriction/login mechanisms at implementation/release time; the plan's dated statements are not treated as current permission. **Resolution:** Workpackages17â€“19. Unsupported provider behavior is a release blocker for that connection, not for the instance-key engine.

### R14 â€” Deletion and quality gates must follow behavior, not line estimates

**High; observed plus design gap.** [ontology_contracts.py](../../src/datamodel_workflow/ontology_contracts.py) mixes OPA-specific payloads with live HTTP response models. [ontology_merge_review.py](../../src/datamodel_workflow/ontology_merge_review.py) has prefix handling in retained merge behavior, distinct from generation repair C5. Blanket deletion loses useful contracts.

The [current CI](../../.github/workflows/python-ci.yml) checks undefined names and compilation, but does not run pytest. Add behavioral CI first. New modules should be small, but line budgets must not produce pass-through files, duplicated rules or missing error handling. D3 excludes legacy generated examples; it is not permission to purge user CQs/source data. **Resolution:** Workpackages1, 13, 15.

### R15 â€” The inbox and sequencing underrepresent the research method

**Implementation update, 2026-09-24:** the historical finding below led to WP9a's
saved conversation and WP11/minimum WP13's multi-source generation, real replies,
corrections and owner review receipts. These now share the existing queue/executor
and have API/Mongo/browser tests. Historical acceptance and Core activation
remain open; see [WP11 evidence](../workpackage11/Implementation.md).


**High; observed and sequencing gap, 2026-09-24.** The overall plan specifies
intent-led model design alongside source material, followed by extraction into a
reviewed contract. [ThreadDetail](../../frontend/src/components/threads/ThreadDetail.tsx)
instead presents the initial message as a title, later user messages as notes and
event labels as History. [Thread service](../../src/datamodel_workflow/threads/service.py)
executes annotation only; [engine](../../src/datamodel_workflow/generation/engine.py)
rejects multi-stage execution and [prompt schema](../../src/datamodel_workflow/generation/prompts.py)
currently registers only annotation parsing/validation. These are bounded early
slices, not a completed dynamic modelling workflow or assistant conversation.

The package plan also postponed basic corrections until WP14, even though WP11
already required iterative design. WP20 required a reviewed extraction pilot while
WP21 required its release first. Correct these at the existing boundaries: readable
history in WP9a, configured modelling and same-thread correction in WP11/minimum
WP13, optimization in WP14, and **candidate â†’ pilot â†’ release â†’ released batches**
across WP20/21. Require source evidence in Mode A now; RDF provenance follows in
WP20. Extraction exceptions return to linked Mode A proposals without mutating the
release. No parallel chat, evidence, validation or workflow engine is introduced.

The [overall purpose/rubric](../refactor_plan.md#methodological-purpose-and-acceptance)
is the single methodological acceptance reference. The remaining-package audit is:

| Packages | Alignment and correction |
|---|---|
| 11â€“14 | Intent â†’ CQ â†’ design remains sound. Bring readable replies, source evidence, minimal task configuration and basic correction into first Mode A delivery; keep publishing and optimization distinct. |
| 15â€“16 | Cleanup follows actual Mode A acceptance. The shared corpus-read boundary, [WP26 managed correction slice](../Workpackage26.md#current-implementation-boundary) and a bounded [WP27 import slice](../Workpackage27.md#current-implementation-boundary) are implemented; full onboarding and second-domain proof remain open. Fixed engine recipes are not yet user-composed pipelines (WP29). This must not postpone RG extraction. |
| 17â€“19 | Personal credentials/runners remain useful independent access features, not the methodological milestone or a prerequisite to instance-key work. |
| 20â€“22 | Provenance/release/export remain aligned. Break the pilot/release acceptance cycle and require an explicit evidence-linked return from extraction to design. Mock batch capacity does not establish historical quality. |
| 23â€“24 | Neutral naming and real project integration remain bounded; release/personal-key dependencies apply only to the capabilities actually consumed. |
| 25 | ODK remains optional ontology checking/build evidence; it does not interpret sources, define historical truth or authorize release. |

Review performed against the overall plan, the then-remaining WP11â€“25 specifications,
the inbox/engine boundaries and two independent agent audits. This paragraph records
the historical planning audit; source-led modelling and assistant replies have since
been implemented in the bounded WP11â€“14 slice. See the [execution record](../workpackage15/ExecutionReview.md)
for current evidence and remaining gates. The [next slices](../ParallelImplementation.md#next-methodological-slices)
retain their planning context.

## Corpus scope correction (2026-09-24)

Source data is no longer assumed immutable outside DMW. Users need source/OCR correction,
new records, external inputs and their own corpora. Existing exact-text references are a
useful foundation; the old RG adapter alone was not a general revision store. WP16's
generic boundary and the bounded WP26 correction slice now exist. WP26â€“28 still have
representation, import and mapping work.
This does not justify three new engines: use one corpus authority and the existing thread,
generation, checker and export services. WP12-15 must preserve exact source revisions and
must not remove the RG adapter before this boundary has a tested replacement.

## Implementation order

Numbers identify packages, not mandatory product priority. The table records full
capability dependencies; explicit earlier slices (WP13 modelling UI, WP21 pilot)
can run before a whole package completes. Independent lanes can be staffed separately.
Each step is a reviewable sub-delivery within the coherent refactor scope.

| Package | Prerequisites | Original plan mapping |
|---|---|---|
| [1. Baseline, compatibility inventory and evaluation fixtures](../Workpackage1.md) | Start | WP0 |
| [2. Minimal project context, identities and settings](../Workpackage2.md) | [1](../Workpackage1.md) | early parts of WP12 and WP16; D11 |
| [3. GTA completion contract and deterministic provider](../Workpackage3.md) | [1](../Workpackage1.md), [2](../Workpackage2.md) | WP1; GTA-1â€“7, GTA-10, GTA-11, GTA-13 |
| [4. Immutable datamodel snapshots and shared cache](../Workpackage4.md) | [2](../Workpackage2.md) | WP2; snapshot foundation from WP4/WP13 |
| [5. Thread storage, draft identity and safe acceptance](../Workpackage5.md) | [2](../Workpackage2.md), [4](../Workpackage4.md) | storage/acceptance slice of WP8; early acceptance contract for WP3 |
| [6. One accepted-example retrieval service](../Workpackage6.md) | [3](../Workpackage3.md), [5](../Workpackage5.md) | WP3; EMB-1â€“4 |
| [7. Knowledge index and measured context ranking](../Workpackage7.md) | [1](../Workpackage1.md), [4](../Workpackage4.md), [6](../Workpackage6.md) | WP4 |
| [8. Versioned prompts and the functional annotation engine](../Workpackage8.md) | [3](../Workpackage3.md), [4](../Workpackage4.md), [6](../Workpackage6.md), [7](../Workpackage7.md) | WP5 |
| [9. Durable worker and the first frontend annotation slice](../Workpackage9.md) | [5](../Workpackage5.md), [8](../Workpackage8.md) | worker slice of WP8; early WP9 |
| [10. CQ and SHACL catalogues with precise validation semantics](../Workpackage10.md) | [4](../Workpackage4.md), [5](../Workpackage5.md) | validation/schema parts of WP6 and WP7 |
| [11. Modelling stages, scoped request tools and quality evaluation](../Workpackage11.md) | [7](../Workpackage7.md), [8](../Workpackage8.md), [9](../Workpackage9.md), [10](../Workpackage10.md) | remaining WP6 |
| [12. Contract-aware merge and atomic module publishing](../Workpackage12.md) | [4](../Workpackage4.md), [10](../Workpackage10.md), [11](../Workpackage11.md) | WP7 plus module publishing brought forward from WP13 |
| [13. Inbox capability contracts and coordinated frontend integration](../Workpackage13.md) | [9](../Workpackage9.md), [11](../Workpackage11.md), [12](../Workpackage12.md) | WP9; remaining WP8 API integration |
| [14. Follow-ups, procedural compaction and provider sessions](../Workpackage14.md) | [3](../Workpackage3.md), [5](../Workpackage5.md), [11](../Workpackage11.md), [13](../Workpackage13.md) | conversation slice of WP8; GTA-14 |
| [15. Safe cut-over and verified deletion](../Workpackage15.md) | [6](../Workpackage6.md), [7](../Workpackage7.md), [8](../Workpackage8.md), [9](../Workpackage9.md), [10](../Workpackage10.md), [11](../Workpackage11.md), [12](../Workpackage12.md), [13](../Workpackage13.md), [14](../Workpackage14.md) | WP10; section 11 cleanup |
| [16. Complete project configuration and prove a second domain](../Workpackage16.md) | WP2 foundation; generic corpus/configuration slice parallel with WP12-15, cutover follows WP15 | remaining WP12 |
| [17. Personal API connections, policy and usage](../Workpackage17.md) | [3](../Workpackage3.md), [9](../Workpackage9.md), [16](../Workpackage16.md) | server-side portion of WP11; GTA-12 |
| [18. Personal runner protocol and restricted execution](../Workpackage18.md) | [14](../Workpackage14.md), [17](../Workpackage17.md) | runner execution portion of WP11; GTA-8 |
| [19. Signed installers and guided runner setup](../Workpackage19.md) | [18](../Workpackage18.md) | distribution/UX portion of WP11 |
| [20. Provenance and an explicit extraction release](../Workpackage20.md) | [10](../Workpackage10.md), [12](../Workpackage12.md), resolved extraction configuration; [16](../Workpackage16.md) for second domain only. Candidate first; final approval consumes the 21 pilot | release/provenance portion of WP14 |
| [21. Mode B batches, acceptance policy and measurable quality](../Workpackage21.md) | [9](../Workpackage9.md), relevant [13](../Workpackage13.md) review UI; [20](../Workpackage20.md) candidate for pilot, approved release for normal batches | remaining WP14; C14 |
| [22. Idempotent RDF export and store-side CQ verification](../Workpackage22.md) | [20](../Workpackage20.md), [21](../Workpackage21.md) | WP15; store verification from WP14 |
| [23. Neutral storage and API names without workflow changes](../Workpackage23.md) | [16](../Workpackage16.md); coordinate identities with 20, extraction parity when available | WP16; EMB-5 |
| [24. Real project setup and ResearchSpace integration](../Workpackage24.md) | [16](../Workpackage16.md), [22](../Workpackage22.md), [23](../Workpackage23.md); [17](../Workpackage17.md) only for personal connections | WP17 |
| [25. Optional ODK/ROBOT checking and build pilot](../Workpackage25.md) | Reviewed WP1 input; bounded offline slices from [4](../Workpackage4.md)/[10](../Workpackage10.md), not their full UI/storage delivery | Optional WP2/WP6/WP7/WP13 slice; no new main-path prerequisite |
| [26. Versioned corpus editing and preparation](../Workpackage26.md) | WP2/5/9; coordinate generic adapter slice with WP16 | Source preparation amendment, section 3.6 |
| [27. External sources and bring-your-own corpus](../Workpackage27.md) | WP16 generic corpus contract, WP26; shared credential primitives from WP17 when needed | Bounded upload/Mongo sample implemented; read-only production credential, durable paging and full refresh remain, section 3.6 |
| [28. Reviewed cleaning and mapping into the datamodel](../Workpackage28.md) | WP26/27 input slice, WP10 and WP20 candidate/release; reuse WP21 execution | Semantic integration, section 3.6 |
| [29. In-app research pipelines, prompt sections and scoped skills](../Workpackage29.md) | WP8/9/11 + WP16 generic configuration; WP26/27 capabilities when selected | Core architecture confirmation, section 3.7 |
| [30. Versioned CQ workspace and Pipelines view](../Workpackage30.md) | WP10/11 CQ owners and WP29 executable recipe; reuse WP21 batch execution | Section 3.4 CQ editing and section 3.7 presentation; complete canvas authoring last |
| [31. Consolidate competency questions throughout research](../Workpackage31.md) | WP5 revision/access boundary, WP10/11 question artifacts, WP29 typed inputs; WP12 for catalogue promotion | Section 3.4 and C19; manual decisions first, optional CQ-Manager capture separately |

### Milestones

The current branch execution split and cross-agent review gates are in
[ParallelImplementation](../ParallelImplementation.md). WP3 and the pure WP4 snapshot
slice have independent implementations; WP5 and WP10/25 preparation is kept behind
the specific snapshot/storage contracts each consumes.

- **M0 â€” Evidence and contracts:** Workpackage1 baseline/inventory; Workpackage2 minimal scope. Reviewed gold data gates retrieval/quality sign-off, not all foundation coding.
- **M1 â€” First delivered annotation slice:** Workpackages3â€“9. A durable thread runs, produces a draft and accepts through reused components with any necessary identity/status integration coordinated with Patrick; no new modelling cut-over yet.
- **M2a â€” Source-led design iteration:** Workpackage11 with WP9a/minimum13, reusing 10's checks. Real conversation, evidence, configured stages and a correction revise one reviewable bundle; publication/session optimization are not prerequisites.
- **M2b â€” Reviewed publishing and continuation:** Workpackages12â€“14 finish contract-aware publishing, full frontend integration, compaction and session correctness on the same state.
- **M3 â€” Core refactor complete:** Workpackage15, after all retained old consumers and full replacement tests pass.
- **M4 â€” Two-phase research loop and platform breadth:** RG release/extraction (20 candidate â†’ 21 pilot â†’ 20 approval â†’ 21 batches) can follow M2b once its inputs are ready. Full configuration/second-domain proof (16), personal connections (17â€“19), export (22) and neutral naming (23) retain their own gates.
- **M5 â€” Real second-project integration:** Workpackage24 only when a second real project exists.

The critical early sequence is 1 â†’ 2 â†’ 4 â†’ 5 â†’ 6 â†’ 7 â†’ 8 â†’ 9, with GTA work (3) alongside snapshot/storage foundations. Contracts (10) can start after 5, alongside retrieval/annotation work. Modelling (11) joins the engine and validation lanes; publishing/UI/conversation work (12â€“14) completes before deletion (15).

Package 25 may bring forward package 10's pure offline checker after package 4's manifest
inputs are agreed; database/review integration still follows package 5. This is early
delivery of one implementation, not a second checker or a dependency cycle. Full pilot
adoption is required only for a release profile that explicitly selects its tool checks.

WP1's technical baseline and inventory are sufficient for WP2's foundation work. Pending
real documents, grading rubric and domain review still gate later quality claims. Johannes
represents both workflow-owner and historian perspectives. The pilot's five reviewed CQs
are tooling fixtures, not a prerequisite for users to start modelling from their own request.

### Original work-package coverage

| Original | Execution documents |
|---|---|
| WP0 | 1 |
| WP1 | 3; sessions in 14; CLI/limits in 17â€“18 |
| WP2 | 4 |
| WP3 | 5 acceptance prerequisite, 6 retrieval |
| WP4 | 4 snapshot prerequisite, 7 ranking |
| WP5 | 8 |
| WP6 | 10 validation semantics, 11 modelling/tools |
| WP7 | 10 catalogues/import, 12 merge/publish checks |
| WP8 | 5 storage/accept, 9 worker, 13 API/UI, 14 continuation |
| WP9 | 9 annotation slice, 13 coordinated inbox/consumer migration |
| WP10 | 15 |
| WP11 | 17 keys/usage, 18 runner protocol, 19 distribution |
| WP12 | 2 minimum schema early, 16 complete second-domain proof |
| WP13 | 4 immutable snapshots, 12 module-aware publishing early |
| WP14 | 20 provenance/release, 21 batches, 22 store-side checks |
| WP15 | 22 |
| WP16 | 2 neutral internal identities, 23 storage/API/EMB-5 |
| WP17 | 24 |

## Decisions and handoffs

These are explicit implementation gates, not approvals already obtained. Follow the stated safe default only for development until the named owner resolves the gate.

| Decision | Proposed direction / unresolved input | Owner and latest gate |
|---|---|---|
| Actual core snapshot and module ownership | Johannes confirmed Daniel's six-module Core at `ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4` as the start; exact pins for successor runs. Finish import resolution, not another ontology-selection approval | Ontology/backend owners; 4 integration and 7 evaluation |
| Minimal scope and roles | Owner reviews own draft with existing auth; cross-user review/assignment is not an established requirement. Publication remains a separately authorized action. No new collaboration framework or live multi-project isolation claim | DMW/product owner; 5/9 adoption and 12 publication |
| Accepted-result consistency | Revision checks and operation IDs; transactions if available, otherwise a small tested recovery protocol | DMW/Mongo owner; 5 |
| Legacy draft disambiguation | Single eligible draft may adapt; ambiguous calls conflict; new UI carries thread/draft ID | DMW + Patrick; 5/9/13 |
| Annotation offset convention | Implemented core references: exact UTF-8 text hashes, half-open code-point offsets and explicit UTF-16 conversion. Existing HTTP annotation payloads are unchanged; WP8 uses the new boundary | Backend + frontend; 2 evidence, 8 integration |
| Singleton worker operation | Enforce one server worker; no automatic crash resume; remote dispatch separately fenced | Operations; 9 |
| D6 quality targets | Approve rubric and held-out core gold set; default to compact full context until ranking passes | Domain/retrieval reviewers; 7/11 |
| D18 validation/review/version policy | Supported inference, warning/blocking policy, coverage exemptions, contract reviewers and breaking-release rule | Ontology/domain owners; 10/12/20 |
| CQ truth conditions | Generate questions from intent; distinguish observed answers from reviewed document/corpus expectations. Missing expectations are unassessed, not passed | Johannes as domain reviewer; 10/11, required release gates in 12/20 |
| Historical CQ materials | English core questions and the Downloads RG catalogue are candidate inputs. Two Downloads copies differ only in review layout; preserve IDs/UUID provenance. See the [hypothetical regest walkthrough](../workpackage4/RegestWalkthrough.md). No bulk import or approval of all questions is implied | Catalogue owner / Johannes; optional slice of 10 |
| Frontend delivery | WP9a supplies an authorized prototype in the maintained interface. Patrick can evolve it; coordinate intentional inbox/API changes and preserve unfinished work during WP13 migration | Patrick + Johannes; annotation slice 9a and full integration 13 |
| Upstream releases | Contract tests against pinned GTA/Embedding/Mongo versions; local HEAD is not sufficient | Upstream owners; before each dependent rollout |
| Personal runner support | Official terms, actual CLI tool restrictions/login API and real OS evidence | Provider/runner owner; 18/19 |
| C14 automation and quality margin | Reviewed batches first; set numeric sampling/error gate when first extraction project exists | Extraction owner; 21 |
| D17 target store | Choose primary store, dataset conventions and deployment version; prove additional compatibility separately | ResearchSpace operator; 22 |
| Schedule and staffing | No invented durations; estimate bounded steps after owners/external releases are confirmed | Project lead; planning handoff |

## Shared completion gate

Every package repeats the requested design principles so it can be handed to an implementer independently. Apply them concretely:

- **One owner per concern:** GTA handles providers; Embedding ranks document vectors; MongoDBAPI exposes storage primitives; DMW decides scope, orchestration, acceptance, validation and persistence policy. Reuse existing frontend and ontology-merging routines.
- **Both user perspectives:** Johannes must be able to direct and configure the workflow; historians must be able to inspect source evidence, correct results and make informed acceptance decisions. Both jointly approve result quality. These perspectives apply to modelling and extraction alike.
- **Methodological acceptance:** apply the [shared scenario and domain rubric](../refactor_plan.md#methodological-purpose-and-acceptance). Infrastructure tests, saved notes, provider access and SHACL/CQ conformance do not establish historical correctness or completion of the two-phase workflow.
- **Frontend integration:** WP9a is an authorized prototype in the maintained frontend that Patrick can refine. Backend packages deliver testable capabilities/contracts and migration notes; integrated rollout separately requires delivered user experience. Inbox improvements may change old interactions and payloads without preserving defects.
- **Short flow:** route â†’ application service â†’ pure function or I/O adapter. Add interfaces at real dependency boundaries; avoid a layer of pass-through repositories/services around every function.
- **One authoritative state:** thread status is a projection of the defined transition protocol; immutable artifacts/configuration are referenced by identity. No duplicated accepted flags with independent update paths.
- **Functional core:** deterministic rendering, normalization, ranking, validation preparation and transitions take explicit inputs and return values. I/O belongs at small injectable boundaries.
- **Right-sized modules:** follow the draft's roughly 400-line module guideline with exceptions explained. Shallow control flow and cohesive ownership matter more than splitting a function into gratuitous files.
- **Test the change:** successful path, meaningful failure/retry/conflict path, scope isolation and user-visible behavior. Use HTTP contracts and disposable service integration where fakes cannot establish atomicity.
- **Checks:** ruff and strict mypy on new modules; deterministic pytest in CI; relevant frontend tests, build and maintainability checks for visible changes. Do not claim all legacy modules already meet strict typing.
- **Rollout:** explicit switch point, runtime/schema compatibility, and recovery evidence. Delete replaced implementation only when consumers move. Record retained adapters with their exact removal trigger.
- **Review evidence:** explain problem/result, code path, replaced code/net line count, tests run, pending external gates and intentional behavior differences. A green mock test is not a live-provider/store/installer certification.
- **Hierarchical correction:** fix a defect at its owning boundary, reuse the existing source, scheduler or review authority, then remove downstream workarounds whose callers have migrated. Require a real consumer before adding a generic abstraction.
- **No speculative bloat:** dense retrieval, model summaries, multiple worker containers, hosted runners, CQ synchronization, multi-customer tenancy and ingestion stay out unless the plan explicitly requires and justifies a later change.

## Verification performed for this review

**Implementation follow-through, 2026-09-24:** WP9a's saved conversation correction
and WP11's offline proposal engine are implemented in the same refactor scope.
See [current automated/browser evidence](../ParallelImplementation.md#current-slice-verification)
and the [WP11 reuse inventory and remaining activation gates](../workpackage11/Implementation.md).
The shared WP10 checker now checks ABox and accepted-fixture schema positions as
well as selected TBox links, SHACL and CQs; new individual IRIs remain allowed.
Its version changed to `wp10-checker-2`. Complete Mode A, historical evaluation
and Core activation remain explicitly unfinished.

**Methodology amendment, 2026-09-24:** documentation only; no application code or
runtime configuration changed. Two independent reviews checked the Mode A and
later extraction boundaries, followed by correction review. All 459 local links
and heading references in the 16 changed Markdown files resolve; `git diff --check`
passes. An explicit slice-level dependency walk confirms candidate â†’ pilot â†’
approval â†’ released batches is acyclic. Application test suites were not rerun
for this documentation change. The execution and semantic acceptance scenarios
added here remain pending; older test evidence below is not evidence for them.

**Original baseline review:**

Executed from the inspected DMW checkout using its existing virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/generation/test_annotation_spans.py tests/generation/test_generation_request_contract.py tests/github/test_merge_review_contract.py tests/generation/test_ner_copy_draft.py
```

Result: **52 passed**, one Starlette/AnyIO deprecation warning, in 13.84 seconds. These cover selected existing behaviors, not the proposed refactor. The full suite, browser workflows, live provider calls, production data, installers and external stores were not validated by this documentation task.

Document verification passed for all 25 documents: 24 sequential work packages, 573 local code/plan/package links, no missing anchors or invalid line references, and no dependency cycles or forward prerequisites. Every package contains the required sections, design aims and at least three observable acceptance criteria. The coverage table maps every original WP0â€“WP17. Future test/module filenames are explicitly proposed and are not represented as existing code.
