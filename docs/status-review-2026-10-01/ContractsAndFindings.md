# Contract coverage and audit findings

Baseline: `65477c9`. This is implementation assessment, not independent scientific acceptance. The late evening WorkOrder revision changes execution priority: baseline enforcement next, then the new core and deletion milestones; remaining boundary polish is deferred. [Contracts](../Contracts.md) takes precedence over the older overall plan where they differ.

## Coverage by coherent area

| Workpackages | Existing blocks | Remaining implementation or acceptance |
|---|---|---|
| [1](../Workpackage1.md), [7](../Workpackage7.md), [10](../Workpackage10.md), [25](../Workpackage25.md) | Offline baseline, full/ranked context, CQ expected-answer comparison, SHACL/dataset checks | Reviewed gold/held-out examples, measured quality/cost, check severity, optional ODK/ROBOT pilot |
| [2](../Workpackage2.md), [3](../Workpackage3.md), [17](../Workpackage17.md) | Startup secret guard, scopes, encrypted personal keys, provider selection/usage guards | Real accounts/providers, production hardening, pending provider boundary relocation |
| [4](../Workpackage4.md), [6](../Workpackage6.md) | Pinned import closure, context and accepted-example/index machinery | Review actual Core closure/examples; adapter purity, neutral vector naming, relevance measurements |
| [5](../Workpackage5.md), [8](../Workpackage8.md), [11](../Workpackage11.md), [29](../Workpackage29.md) | Typed history, prompt revisions, frozen preparation, correction, modelling stages/reuse | One registry/context/prepare/run/result resolver; ordinary annotate/extract/map; annotation accounting |
| [9](../Workpackage9.md), [14](../Workpackage14.md), [21](../Workpackage21.md) | Claims, shared concurrency/cancellation, continuation, checkpoints, batches/pilots | Recipe-based task-free batches, generic checkpoint/human steps, real continuation/pilot quality |
| [12](../Workpackage12.md), [20](../Workpackage20.md), [22](../Workpackage22.md) | Publication receipts/recovery, immutable releases, symbolic provenance, accepted graph exports | Reviewed release policy/content, Lotta's mapping, target-store acceptance; automatic acceptance narrower than target |
| [15](../Workpackage15.md), [16](../Workpackage16.md), [23](../Workpackage23.md), [24](../Workpackage24.md) | Old execution dependencies removed, project configuration, neutral corpus identities, second-project engineering trials | Delete workflow duplication; neutral backend/vector naming; real second-project/operator/deployment acceptance |
| [18](../Workpackage18.md), [19](../Workpackage19.md) | Pairing/claim/lease checks, restricted native adapters, development packaging | Native profiles/accounts, capability restrictions, Antigravity, signing/licence and macOS |
| [26](../Workpackage26.md), [27](../Workpackage27.md), [28](../Workpackage28.md) | Corrected/derived revisions, upload/installed connector, staged activation, deterministic mapping | Lemma scope, cleaning as map steps, dedicated account/full scan, reviewed integration fixtures |
| [9a](../Workpackage9a.md), [13](../Workpackage13.md), [30](../Workpackage30.md), [31](../Workpackage31.md) | Retained viewer/merge/branch functionality, inbox/pipeline/CQ harness, private CQ decisions/lineage | Cross-owner CQ sharing, generic human decisions, Johannes/Patrick's interface design/acceptance |

This groups contracts; it is not an exhaustive pass of each acceptance criterion. WP26–31 still need the numbered-criteria review prescribed by WorkOrder before implementation against that phase.

## Findings ordered by architectural impact

### F1. One pipeline remains incomplete — high

Evidence: [prepared union](../../src/datamodel_workflow/threads/prepared.py), [executor](../../src/datamodel_workflow/runtime/generation.py), [annotation](../../src/datamodel_workflow/generation/engine.py), [modelling](../../src/datamodel_workflow/generation/modelling.py), [extraction](../../src/datamodel_workflow/extraction/engine.py).

Three preparation/result/run families remain. They share the provider-stage mechanism; these are not three copied AI correction loops. Outer lifecycle decisions and workflow-specific reuse/acceptance still differ. Extraction does not gain arbitrary verification/AI-review stages just by changing its recipe.

The correction is already decided: preserve `run_stage` and existing parse/check functions, place kind semantics in the registry, then delete the replaced lifecycle paths. More narrow workflow fixes would increase eventual deletion and review cost.

### F2. Step and human-action ownership is distributed — high

[Binding tables](../../src/datamodel_workflow/generation/pipelines.py) describe kinds/ports; rendering, parsing, checking, storage and provenance still use separate dispatch. [Stage review](../../src/datamodel_workflow/threads/stage_review.py) depends on modelling preparation and `review_after`. Thread/batch requests retain `task`.

Adding a kind requires several owners to change. Human decisions are recorded, but are not ordinary registry steps. The target is one definition of kind behavior, consumed by the rest of the system.

### F3. OPA annotation accounting is not enforced — high

[PlanProposal](../../src/datamodel_workflow/generation/stages/modelling.py) represents summary, questions and unresolved issues. [Plan evaluation](../../src/datamodel_workflow/generation/modelling_evaluation.py) checks CQ continuity, not each annotation's used/omitted-with-reason disposition.

Assertion evidence coverage is a different requirement. Its presence cannot close this gap. Enforce this parity requirement in the plan result/check, not downstream in the frontend.

### F4. Runtime-only external I/O ownership is unfinished — high

Examples include Mongo/BSON in [snapshot cache](../../src/datamodel_workflow/datamodel_snapshots/content_cache.py), requests/storage in [snapshot source](../../src/datamodel_workflow/datamodel_snapshots/source.py), Mongo in [thread repository](../../src/datamodel_workflow/threads/repository.py), [export repository](../../src/datamodel_workflow/export/repository.py) and [runner dispatch](../../src/datamodel_workflow/runners/dispatch.py). [Knowledge loading](../../src/datamodel_workflow/knowledge/loading.py) imports GTA and accepts a resolver. [Corpus mapping](../../src/datamodel_workflow/corpus/mapping.py) reaches generation/extraction types.

Reviewed moves exist in isolated candidates. They are not delivered at this baseline. No committed exhaustive import-contract checker was found. Existing boundary tests do not establish zero upward imports or no package cycles.

### F5. Saved results are traceable but not universally composable — high

[Saved artifact resolution](../../src/datamodel_workflow/threads/saved_artifacts.py) rechecks sources/snapshot compatibility but remains coupled to modelling. Review/acceptance still dispatch by task.

The target is `ArtifactRef + scope → typed result`, once, then acceptance policy by result type. Keep origin/access checks; reuse never implies approval. This enables any compatible intermediate starting point without adding narrow input variants.

### F6. Precise errors improved but remain incomplete — medium

Domain errors and code assertions exist. The committed RDF change gives syntax failure an owned type and stops selected consumers treating arbitrary helper `ValueError` as bad input. Request/cursor/RDF-limit/SHACL/CQ cleanup is pending.

A bare `ValueError` count cannot identify defects: validators and parsers intentionally use it. Classify actual ownership. Caller rejection needs a code; internal bugs must remain sanitized server/integrity failures rather than plausible model feedback.

### F7. Large services and lifecycle tests increase review cost — medium

Hotspots include corpus repository (1,217 physical lines), thread repository (1,182), import service (965), acceptance (947), prompts (915), modelling runner (800). [Verification](VerificationAndHandoff.md#code-size-and-review-burden) defines the metric.

Size is a hotspot, not proof every function is complex. The roughly 500-line guideline is not met in several places. Split semantic responsibilities and remove repeated lifecycle decisions; avoid forwarding layers or moving code merely to satisfy a count.

Feature folders/shared support exist. Large route/engine suites still exercise separate workflows. Delete obsolete internal/format/task tests with their replaced paths, while preserving permissions, evidence, replay and recovery tests. This sweep has not established a large set of tests safely deletable now.

### F8. Quality, reasoning and performance require more than gates — medium

CQ/SHACL checks and bounded execution are present. They do not prove historical correctness, ranking quality, lower token cost or complete OWL reasoning. Optional ODK/ROBOT is a separate pilot and is not certified here.

Real-model full/ranked comparison, NER/OPA parity, reviewed expectations and native measurements remain manual acceptance. Warm sandbox work improves a process boundary; it is not an end-to-end research or ontology-reasoning benchmark.

### F9. Worktree/retry proliferation has become operational debt — medium

The sweep counted **103 registered worktrees**. Many ignored candidates preserve intermediate or superseded attempts. This has increased coordination, gate repetition and uncertainty about what is delivered. It is separate from tracked production LOC, but materially affects progress.

Evening WorkOrder now requires a single checkout and removal/pruning of worktrees before implementation resumes, with unique commits recorded in the PR. The report preserves candidate identities for inspection; it does not recommend adopting every pending move or maintaining this workflow.

## Privacy, providers and operational limits

- [AES-GCM storage](../../src/datamodel_workflow/connections/secrets.py) binds ciphertext to owner/connection/provider. Private queries/public metadata and revocation exist. Deployment keyring backup/rotation remains an operational responsibility.
- [Thread reads](../../src/datamodel_workflow/threads/repository.py) are owner/project scoped. [Typed public projections](../../src/datamodel_workflow/routes/thread_item_responses.py) expose declared fields. This does not mean transcripts/source payloads are encrypted.
- API factories cover **KISSKI, OpenAI, Gemini, Anthropic**. Restricted local paths cover **Claude, Codex, Gemini CLI** via GTA/Connect. A ChatGPT desktop-app or Antigravity integration is not established by CLI support; Antigravity is absent from provider selection.
- [Native profiles/readiness](../../connect/src/dmw_connect/providers.py) apply. Completion providers are disabled by default in [runner policy](../../src/datamodel_workflow/runners/config.py), requiring installation configuration.
- Numeric output-cap support is checked. Codex cannot satisfy a numeric response cap; its documented alternative is explicit `max_output_tokens: null` plus a positive frozen estimate. An estimate is not an enforced response cap.
- [Usage reservations](../../src/datamodel_workflow/connections/usage.py) are durable/scoped. Unknown usage stays unknown/charged against guards. They measure submissions/reported tokens, not provider balance or a money limit; actual usage can exceed a reservation estimate.
- Production login throttling, Mongo TLS/firewall and signed deployment remain outstanding. This audit does not establish actual remote account permissions, billing settings or native account readiness.

## Research and provenance boundaries

CQs translate intent and become reviewed executable questions with expected answers. Observed draft answers are not reviewed expectations. SHACL supplies reviewed integration requirements; generated or OWL-derived suggestions do not automatically become required historical facts.

PROV-O is built symbolically from recorded events. Human corrections, exact inputs and observed software/provider facts are traceable without model-generated provenance. Reproducible messages are distinct from identical stochastic output. Lotta owns final FCO mapping; public provenance export is deferred by WorkOrder.

## Phase assessment

| Phase | Assessment |
|---|---|
| 0: clean slate | Evening WorkOrder declares this phase done; recorded gates/document cleanup support review |
| 1: structure/errors | Core and selected owners committed; evening order requires one import-baseline commit next and defers remaining polish |
| 2: one pipeline | Principal implementation outstanding; evening order defines M1 proof, M2 coverage, M3 switch/delete |
| 3: remaining WP contracts | Numbered WP26–31 review plus implementation/external inputs remain |
| 4: frontend | Deferred to Johannes/Patrick; added surfaces are a harness |
| 5: evaluation/release | Real-model/domain/deployment and final review remain |

This audit supplies no percentage of completion. Code/test volume cannot justify one, and the principal architectural change is still ahead.
