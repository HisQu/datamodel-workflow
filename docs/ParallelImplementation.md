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
| WP10 / optional WP25: validation preparation | Agree CQ expected answers, SHACL policy and small independently reviewed fixtures | After WP4 manifest inputs settle, implement one offline checking entry point in WP10; the optional ODK adapter uses it. Do not create a separate ODK checker, inferred mandatory shapes, or generator-authored-only test oracle. [WP10](Workpackage10.md), [WP25](Workpackage25.md), [intent flow](IntentCQWorkflow.md). |

WP6 can next implement retrieval against the tested exact accepted-document
reference query; see its [handoff](workpackage6/RetrievalHandoff.md). WP10 can build
the shared checker against pinned fixture closures in parallel; its
[handoff](workpackage10/CheckerHandoff.md) keeps generated CQ expectations distinct
from independently reviewed ones. Real Core acceptance still requires agreed
imports and fixtures. WP7 ranking waits for retrieval and reviewed evidence;
WP8/9 joins provider, snapshot, storage and worker contracts. WP11 modelling joins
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
- Patrick owns interface design. Current changes carry provider identity through
  existing controls and preserve their test modes. The future inbox is a coordinated
  consumer of backend contracts, not an additional orchestration owner.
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
