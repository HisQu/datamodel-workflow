# Parallel implementation and review gates

This is the execution split for the current refactor branches, reviewed on
2026-09-23. The [implementation map](ImplementationReview.md#implementation-order)
remains the full dependency list. Package independence means separate contracts
and code ownership, not simply different filenames.

| Lane | Work that makes sense now | Shared boundary and completion evidence |
|---|---|---|
| WP3: provider integration | GTA completion/discovery; explicit provider and raw model IDs through OPA, NER and the existing DMW forms | One GTA catalogue and one exact GTA pin across consumers. Offline contract tests, real provider smoke checks, then local HTTP and human frontend acceptance. [Execution record](workpackage3/README.md), [local tests](workpackage3/LocalTesting.md). |
| WP4: immutable snapshots | Verified GitHub sources, shared cache, closure resolver and migration of existing read paths | Pure builder remains independent of I/O. Real Core activation waits for approved import pins; staging push delivery is pending. [Execution record](workpackage4/README.md). |
| WP5: storage and safe acceptance | Scoped threads, frozen attempts, revision checks and recoverable accepted projection | Uses the existing WP4 snapshot reference. Disposable Mongo tests cover crashes and competing reviewers. Legacy routes stay on their current store until WP8/9 adoption. [Storage boundary](workpackage5/StorageAndRecovery.md). |
| WP6–9: annotation workflow | Retrieval, full-context selection, shared preparation, durable worker and owner review API are implemented | Local HTTP, offline and disposable Mongo checks pass; real Core runs and ranked quality need the remaining source/domain inputs. [Worker/API](workpackage9/Implementation.md). |
| WP9a: inbox prototype | Existing work area with linked-record discussions, reusable thread list and revisioned notes | Local browser and regression checks pass; Johannes reviews usability, Patrick can refine the baseline. [WP9a](Workpackage9a.md). |
| WP10 / optional WP25: validation | One offline checker, CLI and draft HTTP entry point are implemented | Reviewed CQ expected answers, SHACL policy and trusted release inputs remain gates. Optional ODK uses the shared boundary. [WP10](Workpackage10.md), [WP25](Workpackage25.md), [intent flow](IntentCQWorkflow.md). |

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
