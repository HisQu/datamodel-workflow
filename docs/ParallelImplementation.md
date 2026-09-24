# Parallel implementation and review gates

This is the execution split for the current refactor branches, reviewed on
2026-09-24. The [implementation map](ImplementationReview.md#implementation-order)
remains the full dependency list. Package independence means separate contracts
and code ownership, not simply different filenames.

| Lane | Work that makes sense now | Shared boundary and completion evidence |
|---|---|---|
| WP3: provider integration | GTA completion/discovery; explicit provider and raw model IDs through OPA, NER and the existing DMW forms | One GTA catalogue and one exact GTA pin across consumers. Offline contract tests, real provider smoke checks, then local HTTP and human frontend acceptance. [Execution record](workpackage3/README.md), [local tests](workpackage3/LocalTesting.md). |
| WP4: immutable snapshots | Verified GitHub sources, shared cache, closure resolver and migration of existing read paths | Pure builder remains independent of I/O. Real Core activation waits for approved import pins; staging push delivery is pending. [Execution record](workpackage4/README.md). |
| WP5: storage and safe acceptance | Scoped threads, frozen attempts, revision checks and recoverable accepted projection | Uses the existing WP4 snapshot reference. Disposable Mongo tests cover crashes and competing reviewers. Legacy routes stay on their current store until WP8/9 adoption. [Storage boundary](workpackage5/StorageAndRecovery.md). |
| WP6–9: annotation workflow | Retrieval, full-context selection, shared preparation, durable worker and owner review API are implemented | Local HTTP, offline and disposable Mongo checks pass; real Core runs and ranked quality need the remaining source/domain inputs. [Worker/API](workpackage9/Implementation.md). |
| WP9a: inbox prototype | Conversation-first saved history, scoped message search, previews, source links and preserved unsent drafts | Automated and browser checks pass. WP11 now supplies actual modelling replies; historian approval remains separate. [WP9a](Workpackage9a.md). |
| WP10 / optional WP25: validation | One offline checker, CLI and draft HTTP entry point are implemented | Reviewed CQ expected answers, SHACL policy and trusted release inputs remain gates. Optional ODK uses the shared boundary. [WP10](Workpackage10.md), [WP25](Workpackage25.md), [intent flow](IntentCQWorkflow.md). |
| WP11 + minimum WP13 | Multi-source proposals, scoped tools, shared worker, durable replies, review and corrections | Engine/API/Mongo/UI integration implemented; real Core activation and held-out historical evaluation remain open. [Implementation](workpackage11/Implementation.md). |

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
2. **First complete design iteration (WP11 + minimum WP13):** resolve Core inputs;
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

Later breadth stays separate: WP16 proves another domain; WP17–19 add personal
access; WP22 exports; WP23 unifies remaining storage names; WP24 needs a real second
project; WP25 is optional checking/build tooling. None substitutes for the source →
interpretation → design → extraction → revised interpretation acceptance story.

Only the parts marked implemented have shipped on the feature branch; the complete
Mode A and extraction stories remain open. Keep them in the coherent refactor PR,
with bounded logical commits and shared interfaces rather than a PR per component.

## Current slice verification

2026-09-24, WP11 conversation integration: **685 offline backend tests, 48
Mongo integration tests and 81 frontend tests pass locally** (814 total).
Configured Python lint/strict typing and TypeScript 5.9.3 pass. The frontend
production build also passes with `CI=true`; three obsolete hook dependencies in
the existing ontology dialog were removed, eliminating its build warnings. The
existing Starlette/httpx test-client deprecation warning remains.

Live browser checks on the local API pass at 1440, 986 and 375 pixels: saved model
summaries survive reload, cited source links open the existing viewer, a review
receipt survives continuation, and a correction remains an explicit next input.
The demonstration uses two invented records and mock replies, visibly labelled
synthetic. It is available in the [local acceptance guide](RefactorLocalAcceptance.md).
The refreshed local API also passes correct/wrong CQ, missing required SHACL value
and invented schema checks. All 285 local links/anchors in the changed documents
resolve. No paid completion or ontology publication was performed.

Regression tests cover source changes and reordered source selection, stale and
cross-owner access, revoked branch access on retry, duplicate draft reviews,
frozen examples, rate-limited partial results, cancellation, late completion,
corrections after an invalid response, and search of actual assistant summaries.
They caught and drove fixes for runtime imports leaking into storage, old-draft
source-link guessing and repeated review of an already reviewed draft.

Previous annotation, snapshot, checking and inbox tests remain in the same suite.
These results establish the implemented machinery, not historical correctness.
Real Core activation, the held-out comparison and Johannes's domain review remain
explicit gates. The shared checker remains `wp10-checker-2`.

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
