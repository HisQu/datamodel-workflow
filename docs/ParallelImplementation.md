# Parallel implementation and review gates

This is the execution split for the current refactor branches, reviewed on
2026-09-23. The [implementation map](ImplementationReview.md#implementation-order)
remains the full dependency list. Package independence means separate contracts
and code ownership, not simply different filenames.

| Lane | Work that makes sense now | Shared boundary and completion evidence |
|---|---|---|
| WP3: provider integration | GTA completion/discovery; explicit provider and raw model IDs through OPA, NER and the existing DMW forms | One GTA catalogue and one exact GTA pin across consumers. Offline contract tests, real provider smoke checks, then local HTTP and human frontend acceptance. [Execution record](workpackage3/README.md), [local tests](workpackage3/LocalTesting.md). |
| WP4: immutable snapshots | Pure manifest and import-closure construction from supplied pinned bytes | Does not use provider clients, Mongo, routes or frontend. Independent deterministic tests cover hashes, import failures, cycles and RDF identity. [First slice](workpackage4/README.md). |
| WP5: storage preparation | Review draft identity, revision checks, acceptance/recovery protocol and Mongo topology | Implementation joins the agreed WP4 snapshot reference. No speculative second thread store or replacement of existing acceptance before that contract is usable. [WP5](Workpackage5.md). |
| WP10 / optional WP25: validation preparation | Agree CQ expected answers, SHACL policy and small independently reviewed fixtures | After WP4 manifest inputs settle, implement one offline checking entry point in WP10; the optional ODK adapter uses it. Do not create a separate ODK checker, inferred mandatory shapes, or generator-authored-only test oracle. [WP10](Workpackage10.md), [WP25](Workpackage25.md), [intent flow](IntentCQWorkflow.md). |

WP6 retrieval waits for accepted-only storage and snapshots; WP7 ranking waits for
retrieval and reviewed evidence; WP8/9 joins provider, snapshot, storage and worker
contracts. WP11 modelling joins the engine with CQ/shape checks. Starting their
full implementations now would duplicate state or invent interfaces that those
earlier packages still need to establish. WP15 deletion follows proven consumer
replacement, not a line-count target.

## Ownership during implementation

- GTA owns provider SDKs, discovery metadata, completion normalization and bounded
  transport retries. DMW owns selection and authorization policy. OPA/NER's retained
  generation entry points receive the selected pair explicitly.
- DMW snapshot code owns deterministic closure identity. Source fetching and cache
  persistence remain separate WP4 slices; the pure builder never fetches an import.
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

Review packages are small, but acceptance remains honest: a completed pure WP4
slice is not a completed snapshot UI/cache, and API completion support is not local
subscription authentication. WP18/19 retain ownership of that later route.
