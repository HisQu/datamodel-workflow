# Parallel implementation and review gates

This is the execution split for the current refactor branches, reviewed on
2026-09-25. The [implementation map](ImplementationReview.md#implementation-order)
remains the full dependency list. Package independence means separate contracts
and code ownership, not simply different filenames.

**Current priority:** complete the extraction pilot/release boundary and durable
whole-source import, while removing duplicated batch inputs. Server-authorized
extraction preparation and the existing review workspace are connected; do not
implement them again. Reuse the delivered contracts in the
[WP26–29 continuation handoff](Workpackage26-29-Continuation.md).
Recheck the [saved real-source WP11/12 proposal](workpackage11/RealCoreReview.md)
against the corrected resolver while that integration proceeds; software fixes and
historian acceptance are distinct. The first saved proposal and correction were
invalid; earlier suite totals do not establish domain acceptance.

The dedicated [WP30 Pipelines tab](Workpackage30.md) supersedes the separate batch
interface in the final design. Its flow viewer/editor comes **last**, after the
immediate workpackages. Continue the saved-draft software trial and durable import
path now; keep their execution, inputs and result histories reusable by that tab.

The [WP20/21 local extraction preview](workpackage20/Implementation.md) now supplies
an immutable draft candidate and one-record executor proof while real-source
review remains open. It shares the existing provider loop/checker and durable
worker. Server selection and frontend draft review are implemented; real pilot
approval and the extraction release remain open.
Do not start another extraction engine or treat this local fixture as a real pilot.

2026-09-25: internal extraction drafts use the shared durable worker. The
[ownership audit](ArchitectureAlignment.md#shared-implementation-patterns) now
leads into caller migration: the browser Batch action uses the existing durable
annotation batch panel, and its old scheduler/endpoints/tests are removed.
Synchronous ontology batch diagnostics remain on the CLI until their distinct
capability moves. Continue migrating existing consumers before adding more broad
capabilities. The next extraction slice must bind selected pilot evidence to the
exact candidate before release; real historical acceptance is still open.

The Git-only dependency gap is corrected in WP4/WP10; remaining endpoint diagnostics
are engineering evidence, while Johannes reviews model meaning. Independent slices are
the [WP16 second-project/source-refresh proof](workpackage16/Implementation.md)
and [WP21/WP28 prospective dataset checker](workpackage21/Implementation.md).
They reuse existing runtime and checking contracts with synthetic fixtures; they
neither resolve the Core policy nor authorize real publication or extraction.

| Lane | Work that makes sense now | Shared boundary and completion evidence |
|---|---|---|
| WP3: provider integration | GTA completion/discovery; explicit provider and raw model IDs through OPA, NER and the existing DMW forms | One GTA catalogue and one exact GTA pin across consumers. Offline contract tests, real provider smoke checks, then local HTTP and human frontend acceptance. [Execution record](workpackage3/README.md), [local tests](workpackage3/LocalTesting.md). |
| WP4: immutable snapshots | Verified GitHub sources, shared cache, closure resolver and migration of existing read paths | Pure builder remains independent of I/O. Pinned Core is active locally for exploratory modelling; external retrieval diagnostics and semantic release review remain open. [Execution record](workpackage4/README.md). |
| WP5: storage and safe acceptance | Scoped threads, frozen attempts, revision checks and recoverable accepted projection | Uses the existing WP4 snapshot reference. Disposable Mongo tests cover crashes and competing reviewers. Legacy routes stay on their current store until WP8/9 adoption. [Storage boundary](workpackage5/StorageAndRecovery.md). |
| WP6–9: annotation workflow | Retrieval, full-context selection, shared preparation, durable worker and owner review API are implemented | Local HTTP, offline and disposable Mongo checks pass; real Core runs and ranked quality need the remaining source/domain inputs. [Worker/API](workpackage9/Implementation.md). |
| WP9a: inbox prototype | Conversation-first saved history, scoped message search, previews, source links and preserved unsent drafts | Automated and browser checks pass. WP11 now supplies actual modelling replies; historian approval remains separate. [WP9a](Workpackage9a.md). |
| WP10 / optional WP25: validation | One offline checker, CLI and draft HTTP entry point are implemented | Reviewed CQ expected answers, SHACL policy and trusted release inputs remain gates. Optional ODK uses the shared boundary. [WP10](Workpackage10.md), [WP25](Workpackage25.md), [intent flow](IntentCQWorkflow.md). |
| WP11 + minimum WP13 | Multi-source proposals, scoped tools, shared worker, durable replies, review and corrections | Engine/API/Mongo/UI integration implemented; real Core proposal/correction exercised with failed checks. Held-out historical evaluation remains open. [Implementation](workpackage11/Implementation.md). |

WP6 retrieval and WP10 checking are implemented against their tested boundaries.
WP6 still needs a configured vector producer and reviewed accepted examples;
WP7 ranking stays inactive until the domain benchmark passes. Real Core acceptance
requires the exact module/import/artifact contract and reviewed fixtures. WP8/9
now join provider, snapshot, storage and worker contracts. WP11 modelling joins
the engine with CQ/shape checks. These preparations do not activate those later
workflows. WP15 deletion follows proven consumer replacement, not a line-count target.

Johannes's 2026-09-23 clarification fixes Daniel's six-module Core as the starting
point. Import integration remains; ontology selection does not. Pre-refactor
version compatibility is outside scope. Preserve provenance for new work. The
minimum human review path is one owner reviewing their own draft; cross-user
assignment, co-editing and extra approval stages are not prerequisites.

## Next methodological slices

The [shared purpose and acceptance](refactor_plan.md#methodological-purpose-and-acceptance)
set product priority. Preserve the existing source/model workspace. WP1–10 provide
foundations; their automated results do not establish the complete research method.

1. **Readable research conversation (WP9a correction, implemented):** original request and
   messages in one timeline, useful thread previews/search, compact activity and
   one composer. No fake agent replies. Backend search and frontend rendering
   have been implemented against one agreed contract, with separate regression review.
2. **First complete design iteration (WP11 + minimum WP13):** resolve Core vocabulary/release gates;
   from two sources and an ordinary request, propose CQs and a model/shape/example
   bundle, let the historian correct an interpretation and create a new revision.
   Include exact source evidence, real persisted replies and basic follow-ups now.
   Extend the same engine with configured stages, including an annotation-free
   variant. One owner edits the shared schema/engine boundary; parser/tool work and
   the reused review UI can proceed independently after that contract is fixed.
3. **Reviewed publication (WP12 + remaining WP13):** reuse existing merge/review
   components and the shared checker. Publishing preparation can proceed alongside
   WP11 against its artifact contract; activation waits for actual reviewed bundles.
   WP14 extends continuation without blocking step 2. WP15 cleanup follows proven
   replacement and Mode A acceptance, not a count of completed infrastructure tasks.
4. **Close the two-phase loop (WP20/21):** prepare an immutable extraction candidate,
   run a bounded draft-only pilot with the same executor used for released batches,
   review it, then approve release. A difficult source case can return to Mode A
   with its evidence. RG's path needs its configured contract, not WP16's second
   domain, personal runners, external stores or the optional ODK pilot.

The generic corpus/configuration slice of WP16 now proceeds in parallel; its later end-to-end proof uses another domain; WP17–19 add personal
access; WP22 exports; WP23 unifies remaining storage names; WP24 needs a real second
project; WP25 is optional checking/build tooling. None substitutes for the source →
interpretation → design → extraction → revised interpretation acceptance story.

Only the parts marked implemented have shipped on the feature branch; the complete
Mode A and extraction stories remain open. Keep them in the coherent refactor PR,
with bounded logical commits and shared interfaces rather than a PR per component.

## Current slice verification

2026-09-24, integrated WP12-15 and WP16 source-read slice: **721 offline backend
tests, 64 disposable Mongo integration tests and 95 frontend tests pass locally**. Python CI lint/type
checks, TypeScript and the production build pass. Actual local HTTP and browser
checks cover seven CQ/SHACL cases, source-free intent, ordered multi-source links,
reload/unlink/relink, saved conversations, context snapshots, continuation and
return to the previous thread. The shared checker is `wp10-checker-5`; it also
owns the bounded candidate SHACL source-union proof (see the [reuse audit](CleanupAudit-2026-09-24.md)).

The [execution review](workpackage15/ExecutionReview.md) records review-driven fixes,
source/dependency counts and remaining gates; the [local guide](RefactorLocalAcceptance.md)
contains the short human review path. Real Core activation, historical acceptance,
staging GitHub publication and full legacy cutover remain pending. Current frontend
maintainability checks still flag legacy component size and repeated UI patterns.
No paid completion or ontology publication was performed.

## Ownership during implementation

- GTA owns provider SDKs, discovery metadata, completion normalization and bounded
  transport retries. DMW owns selection and authorization policy. OPA/NER's retained
  generation entry points receive the selected pair explicitly.
- DMW snapshot code owns deterministic closure identity. Source fetching and cache
  persistence are separate modules; the pure builder never fetches an import.
- Patrick owns the continuing interface direction. Johannes authorized the WP9a
  prototype as a baseline, preserving existing work tools. The inbox consumes
  backend contracts and does not own another orchestration mechanism.
- A subagent owns a bounded set of files; a separate reviewer examines its behavior
  and tests. The orchestrator reviews integration and commits the dependency graph
  in order. Shared files and lockfiles have one editor at a time.

## Current lanes and enlarged architecture (2026-09-24)

Keep the refactor in PR183. WP12 publication, WP13 durable batch/UI and WP14
carry-forward are parallel deliveries over the same thread/checker contracts; WP15
removes a legacy path only after its caller moves. Shared app/settings/worker
composition has one editor, and agents review each other's recovery and scope tests.

The source/pipeline scope is now explicit in [ArchitectureAlignment](ArchitectureAlignment.md).
Bring WP16's generic corpus/configuration contract forward beside WP12-15. After that
contract is agreed, WP26 source revisions and WP29 pipeline/prompt/skill composition
can proceed in parallel; WP27 file upload and the first read-only API/database
connector are equally urgent lanes using one import/revision boundary. WP28 mapping
reuses the same engine and WP20/21 extraction contracts. WP17-19 provider setup is
independent once dispatch and credential ownership are fixed. WP25 stays optional ODK.

Do not confuse frozen selected-source tools (implemented) with arbitrary corpus
search permissions (WP29), current supported stage recipes with user-created
pipelines (WP29), or metadata hashes with a versioned source store (WP26).

## Integration gates

1. Review the code and deletion/reuse inventory before pinning upstream commits.
2. Verify the immutable dependency graph, not just editable sibling checkouts.
3. Keep snapshot tests independent of credentials, network and mutable branches.
4. Check actual local HTTP behavior and persistence, then ask Johannes to review the
   workflow as both operator and historian. Synthetic results establish plumbing;
   they do not establish historical or ontological correctness.
5. Record real provider support per model and tool mode. Missing credentials or a
   remote approval requirement remain explicit; an offline pass cannot erase them.

Use one coherent DMW refactor PR for WP4/WP5, the catalogue display correction and
the linked preparations. Separate logical commits and a shared acceptance guide
provide review order without a PR per module. Keep coordinated GTA/OPA/NER changes
in their existing repository PRs.

Acceptance remains explicit: verified source/cache code is not an approved Core
release; WP5 storage tests do not exercise a new inbox UI. API completion support
is not local subscription authentication; WP18/19 retain that ownership.

## Current resolver correction lane (2026-09-24)

Before asking Johannes/Daniel to resolve the earlier vocabulary findings, repair
WP4 dependency discovery and WP10 instance-evidence isolation. Split HTTP retrieval,
snapshot/cache integration and CQ tests by file ownership; the orchestrator owns
runtime integration and reviews read-only ownership enforcement. These are fixes
to the existing packages and refactor PR, not additional workflow engines. Only
confirmed Core source defects go into `coreApplied` -> `core` after the re-audit.

Follow-up review caught and corrected publication's HTTP dependency/file-role
confusion: frozen external bytes stay in checking identity, while Git commits and
receipt file lists contain only repository files. The Linux offline failure at
`11059c6` exposed private literal IPs reaching DNS; retrieval now rejects them
before DNS on every platform. These are upstream fixes in the same WP4/12 owners.
