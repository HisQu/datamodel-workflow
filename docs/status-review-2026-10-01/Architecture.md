# Backend architecture: current and intended

Source baseline: `65477c9`. See [overview](README.md) and [findings](ContractsAndFindings.md). Links identify current code; isolated candidates are not credited as delivered.

## Current execution path

```mermaid
flowchart TD
  API[HTTP routes / CLI] --> Runtime[Runtime: configuration, permissions, adapters]
  Runtime --> Threads[Threads, queue and batches]
  Threads --> Dispatch[Workflow dispatch]
  Dispatch --> Annotation[Annotation preparation and runner]
  Dispatch --> Modelling[Modelling preparation and runner]
  Dispatch --> Extraction[Extraction preparation and runner]
  Annotation --> Stage[Shared run_stage: tools, correction, budgets]
  Modelling --> Stage
  Extraction --> Stage
  Stage --> GTA[GTA / API or paired local provider]
  Stage --> Checks[Parsing, evidence and dataset checks]
  Checks --> History[Typed history, review and acceptance]
  History --> Output[Publication / immutable release / export]
```

This conceptual diagram is not a claim that imports all follow the target direction. It highlights existing reuse: three AI workflows use `generation.execution.run_stage`, while their outer preparation/run/review decisions still differ.

## Modules, classes and contracts today

| Current owner / entry points | Input | Output / responsibility | Boundary assessment |
|---|---|---|---|
| [Core](../../src/datamodel_workflow/core): `FrozenModel`, `SourceDocument`, `DocumentRef`, `SegmentRef`, `ArtifactRef`, `Issue`, `StageReport` | Exact identities/text/spans, scope, recorded result identity | Shared types, reference validation, deterministic hashes, stable errors | Pure common vocabulary; one `FrozenModel` definition |
| [RDF](../../src/datamodel_workflow/rdf.py): `parse_rdf`, `canonical_rdf_input` | RDF bytes and bounds, or a graph | Graph, canonical bytes/hash, declared/used schema terms | Pure; precise syntax type exists; limit classification has pending cleanup |
| [Snapshots](../../src/datamodel_workflow/datamodel_snapshots/resolver.py): `SnapshotResolver`; [builder](../../src/datamodel_workflow/datamodel_snapshots/builder.py) | Repository/ref, roots/catalogue, exact module/import bytes | Frozen manifest, closure identity, verified source/import bytes | Resolver still coupled to concrete storage/Git/HTTP owners |
| [Knowledge](../../src/datamodel_workflow/knowledge/loading.py): `knowledge_from_frozen_inputs`; [index](../../src/datamodel_workflow/knowledge/index.py): `KnowledgeIndex`; [ranking](../../src/datamodel_workflow/knowledge/ranking.py): `select_context` | Snapshot graphs, ownership/configuration, query, mode and budget | Term index and bounded context with selected identities | Pure graph functions exist; convenience loader still accepts resolver and GTA estimation |
| [Corpus](../../src/datamodel_workflow/corpus/service.py): `CorpusService`; [ports](../../src/datamodel_workflow/corpus/ports.py): `SourceRevisions` | Scoped lookup, expected revision, corrected sections/reason or derivative recipe | Source revision/conflict/derivative and exact references | Revision/search adapters now have runtime owners |
| [Imports](../../src/datamodel_workflow/runtime/corpus/imports/service.py); [worker](../../src/datamodel_workflow/runtime/corpus_imports.py): `ScanWorker` | Upload/configured source ID, recipe, ordered pages, review decisions | Staged membership, resumable scan, atomic activation | Installation owns connector secrets; same corpus boundary |
| [Prompts](../../src/datamodel_workflow/generation/prompts.py): `PromptSet`, stage/message/block definitions; [repository](../../src/datamodel_workflow/runtime/prompt_repository.py) | Pinned YAML/block revisions, bindings, authorized materials | Resolved recipe and exact identities | Prompt content is configuration; kind semantics remain distributed |
| [Annotation engine](../../src/datamodel_workflow/generation/engine.py): `prepare_annotation`, `run_annotation` | Source sections, authored labels, examples, recipe, limits | `PreparedRun`, annotations, transcript, feedback | Separate lifecycle around shared stage execution |
| [Modelling engine](../../src/datamodel_workflow/generation/modelling.py): `prepare_modelling`, `run_modelling` | Intent, sources/context, selected CQs/results/examples, policy, limits | `PreparedModellingRun`, outputs/checkpoints/reports | Separate multi-stage loop and modelling-wide input aggregate |
| [Extraction preparation](../../src/datamodel_workflow/extraction/prepared.py), [engine](../../src/datamodel_workflow/extraction/engine.py) | Draft/released model, document, evidence policy, limits | `PreparedExtractionRun`, ABox/evidence/checks | Separate workflow execution path; arbitrary checking/review recipe composition absent |
| [Stage execution](../../src/datamodel_workflow/generation/execution.py): `run_stage` | Messages, parser/checker, tools, connection, budget | Parsed outcome, exchanges, usage, issues | Shared correction/tool loop; provider port relocation pending |
| [Validation](../../src/datamodel_workflow/validation/checker.py): `run_check`; [datasets](../../src/datamodel_workflow/validation/datasets.py) | `ValidationInput`, snapshot, shapes, CQs/expectations, examples, bounds | `DatasetCheckReport`, composed dataset/report | Technical validity only; runtime supplies bounded execution |
| [Threads](../../src/datamodel_workflow/threads/service.py), [repository](../../src/datamodel_workflow/threads/repository.py), [item bodies](../../src/datamodel_workflow/threads/item_bodies.py) | Scoped commands and expected revision | Private state, typed append-only items | Mongo and task-specific helpers remain |
| [Queue](../../src/datamodel_workflow/threads/queue.py): `ThreadQueue`; [worker](../../src/datamodel_workflow/threads/worker.py); [scheduler](../../src/datamodel_workflow/threads/work_scheduler.py): `WorkScheduler` | Queued work, claim/revision, concurrency, cancellation | Claim, checkpoints, outcome, interrupted recovery | One shared scheduler already serves threads/imports; checkpoint restoration workflow-aware |
| [Acceptance](../../src/datamodel_workflow/threads/acceptance/service.py), [releases](../../src/datamodel_workflow/threads/extraction_releases.py) | Reviewed/checked result, operation ID, scope, release/pilot evidence | Accepted version/repeatable rejection, immutable release | Durable logic exists; task dispatch/Mongo remain |
| [Publication](../../src/datamodel_workflow/publishing/core.py): `check_candidate`, `publish`; [preparation](../../src/datamodel_workflow/threads/publication.py) | Reviewed candidate/check evidence, expected Git head, operation ID | Commit/tag/receipt or recoverable operation | Git/journal ports exist; preparation belongs to threads |
| [Export](../../src/datamodel_workflow/export/service.py): `ExportService`, `AcceptedLoader`, `ExportDestination` | Accepted extraction/release, authorized destination | Deterministic graph package or resumable writes/store CQ results | Generic port exists; concrete I/O relocation pending |
| [Provenance](../../src/datamodel_workflow/provenance.py): `RecordedEvent`, `emit_recorded_event`, `associate_plan`; [event mapping](../../src/datamodel_workflow/threads/event_provenance.py) | Recorded actors, activities, inputs, outputs, observed facts | Deterministic PROV-O | Symbolic, not model-generated; mappings still distributed |
| [Connections](../../src/datamodel_workflow/connections/service.py), [secrets](../../src/datamodel_workflow/connections/secrets.py), [usage](../../src/datamodel_workflow/connections/usage.py) | Owner connection/key/device route, limits, observed usage | Private metadata, authorized submission, reservation/settlement | Concrete persistence/keyring adapters still outside runtime |
| [Runner dispatch](../../src/datamodel_workflow/runners/dispatch.py), [Connect](../../connect/src/dmw_connect/providers.py) | Owner/device claim and selected provider | Delivery to paired PC and observed result/usage | Restricted native adapters; profiles/readiness/capabilities apply |

## Information carried through a run

`SourceDocument` contains a server-assigned ID, exact `DocumentRef`, text and segment references. Validation checks hashes, segment ownership and spans. An ontology snapshot identifies a complete frozen import closure, not merely a branch name. `ArtifactRef` records kind, content hash and origin.

Preparation records prompt/source/context/example/connection/limit choices. Tools recheck current permission; a saved reference grants nothing. Exchanges, outputs, checks and human actions enter typed history. Acceptance, publication and export add authority checks; saving or reusing a draft is not approval.

This supports reproducible inputs and traceable outputs. Another stochastic model call need not produce identical output.

## Existing aggregation and dispatch

`ModellingInput` already groups seven objects: `scope`, `evidence`, `reuse`, `context`, `instruction`, `target`, `execution`. The old description of a flat 41-field object is obsolete. It still supplies a modelling-wide aggregate rather than frozen context selected through each step's `needs`.

`threads.prepared.PreparedWork` is a union of three prepared types. `WorkflowExecutor` dispatches by type and mapping flag. `generation.pipelines` has useful binding tables, but no complete `StepSpec` owns rendering, parsing, checking, storage and provenance together.

Existing parsers, evidence checks, identities, budgets and scheduling should implement the new interfaces. Their algorithms should be reused while displaced lifecycle branches are deleted.

## Target architecture

```mermaid
flowchart TD
  API[Resource API / CLI] --> Runtime[Runtime builds adapters and supplies ports]
  Runtime --> Threads[Threads, one queue/worker/batch service]
  Threads --> Prepare[One recipe resolver and prepare]
  Registry[Step registry: AI / computed / human] --> Prepare
  Context[Declared context providers] --> Prepare
  Prepare --> Frozen[One PreparedRun: exact inputs and limits]
  Frozen --> Runner[One runner: bind, produce or pause, check, checkpoint]
  Registry --> Runner
  Runner --> AI[Shared run_stage via provider port]
  Runner --> Computed[Computed capabilities]
  Runner --> Human[Recorded human input]
  AI --> Results[Typed results and symbolic provenance]
  Computed --> Results
  Human --> Results
  Results --> Policies[Acceptance policy by result type]
  Policies --> Outputs[Publication, released extraction, export]
```

This is the Contracts target, not delivered code. A batch creates ordinary runs of the same recipe. Adding a kind should need one implementation module and one registry entry, without editing executor/storage/provenance dispatch.

The bottom-up dependency order is **core → capabilities → steps → pipeline → orchestration → runtime → transport**. Lower owners take small interfaces for external work. Configuration belongs to the use case/composition boundary and is passed explicitly. A capability should work independently with supplied ports instead of requiring the entire app and Mongo settings.

## Long-term maintenance owners

One owner each should remain for exact references/hashing/errors; snapshots; source revisions/imports; context/examples; technical checking; registry; preparation; runner; scoped result resolution; durable scheduling/acceptance; provenance; and external adapters.

GTA owns provider protocols/capability declarations. DMW owns research state and usage policy. The ontology repository owns content; imported reference ontologies are not editable DMW targets. Johannes and Patrick own the eventual frontend contract; the backend supplies generated resource/step contracts instead of a second browser execution engine.
