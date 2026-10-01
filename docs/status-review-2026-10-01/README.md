# DMW status review — 1 October 2026

## Read this first

**DMW has substantial working building blocks, but the agreed modular backend is not finished.** Model calls share a correction, tool and budget mechanism; annotation, modelling and extraction still have separate preparation and orchestration. The most important remaining change is to turn those workflows into recipes of one pipeline.

Source reviewed: **`65477c96034cb94e2240e2f94b769652976ee6b2`**, branch `refactor/datamodel-workflow`, in `C:\Users\Johannes\Documents\MEPHISTO\datamodel-workflow-refactor`. [PR #183](https://github.com/HisQu/datamodel-workflow/pull/183) is a draft against `dev`. This is a dated assessment of that source, rather than another living work order.

Johannes requested this separate report and a pause in implementation. Pending code remains in isolated candidates; the final provider-correction tests are recorded separately from the committed baseline. No workpackage is declared closed by this review.

| Document | What it answers |
|---|---|
| [Architecture](Architecture.md) | Which modules/classes exist, their inputs/outputs, and how they connect today versus the target |
| [Contracts and findings](ContractsAndFindings.md) | Delivered blocks, incomplete contracts, risks and maintenance hotspots |
| [Verification and handoff](VerificationAndHandoff.md) | Test evidence, code size, pending changes, external inputs and the pause point |

The binding target remains [Contracts](../Contracts.md), followed in the order of [WorkOrder](../WorkOrder.md). The [overall plan](../refactor_plan.md) explains research intent; [Status](../Status.md) and the workpackages retain delivery/acceptance tracking. This report changes none of those contracts. The latest request explicitly authorizes this folder despite the earlier work order's prohibition on additional reports.

## The product in plain English

Researchers should develop a model while reading their source material, rather than decide the whole model before seeing the evidence. A request produces proposed competency questions. Those questions guide concepts, relationships, examples and data requirements. Researchers review and correct the interpretation. Once a model is reviewed and released, the same machinery applies it to more documents.

The software must remember which text, ontology, prompt, examples, model and human decisions produced each result. Corrections create new revisions; they do not rewrite old research. Technical checks identify malformed or nonconforming data. Historians decide whether the interpretation is justified.

RG is the first corpus, not the architectural boundary. Daniel's six-module Core ontology is the starting model, not a permanently complete ontology. External imports supply reference knowledge and remain read-only. Other corpora, research questions and reviewed models should work through configuration.

## What is present now

- Exact document/segment references and immutable source revisions, with correction and staged-import services.
- Pinned ontology/import snapshots, context selection and accepted-example machinery.
- Versioned recipes, prompt text/blocks, frozen inputs and recorded model exchanges.
- Annotation/modelling parsers, evidence checks, CQ expected-answer checks, SHACL validation and dataset integration checks.
- Private threads, typed append-only history, revision checks, shared scheduling and recoverable acceptance/publication/export operations.
- Symbolic PROV-O built from recorded facts, encrypted personal API keys, usage guards and a paired local-provider client.
- Retained frontend functionality plus thread/pipeline/import/profile test surfaces and a generated frontend API contract.

These blocks have meaningful software coverage. Their existence does not establish complete composition, scientific quality or production readiness.

## What the central design still needs

1. One step registry owning inputs, context needs, rendering, parsing, checks, result codecs and provenance mappings.
2. One preparation type and runner for annotation, modelling, extraction and deterministic mapping.
3. Ordinary human review/edit/decision/acceptance steps, replacing workflow-specific commands and pause flags.
4. One type-based saved-result resolver and acceptance mechanism; any compatible intermediate result should be usable as input.
5. Recipe-based threads and batches without an `annotation/datamodel/extraction` task switch.
6. A plan check accounting for every supplied annotation as used or omitted with a reason.

These are internal implementation gaps. They do not require waiting for corpus credentials, ontology changes or frontend design.

## Quality and sparsity assessment

Typed contracts, exact identities, diagnostics, permission checks and repeatable engineering checks have improved. Core vocabulary and several adapter owners are cleaner. Source imports, provider completion and scheduling already have shared mechanisms worth preserving.

**Calling the current backend debt-free or fully modular would be inaccurate.** Storage/provider knowledge remains below `runtime`; step decisions are distributed; several services exceed 500 lines; the single-pipeline deletion has not happened. Strict checks pass, but exhaustive import-contract enforcement is still pending integration.

At baseline inspection, GitHub reported **198,081 additions and 24,932 deletions across 1,044 files**. The formatter accounts for net +44,508 physical lines without executable changes, and generated files/locks add review volume. Those qualifications explain some growth; they do not justify all of it. [Verification](VerificationAndHandoff.md#code-size-and-review-burden) supplies source-only counts.

The useful next quality measure is whether one pipeline deletes repeated lifecycle decisions while preserving required behavior. More files alone are not evidence of modularity. Each owner needs a clear input/output contract and must remove its displaced implementation in the same change.

## Late changes during the sweep

A separate commit, `388d2d8`, removed nine test files covering local trial/verification scaffolding (net -2,773 lines). Tracked production implementation is unchanged. Fresh gates for that later test state are recorded in the verification document.

The evening working-copy revision of WorkOrder now directs one checkout, at most two attempts, one import-baseline commit, and then **M1 proof, M2 recipe coverage, M3 switch/delete**. Further boundary polish and optional integrations are deferred. This changes the route forward, not the observed gaps in the current code. The report is committed once; subsequent reporting belongs in the PR.

## Method and limits

Three Sol 6.1 agents inspected architecture, workflow contracts and connection/security boundaries. Luna agents collected inventory and finished the pending provider gates. The primary agent checked findings against committed files, corrected misleading counts and pending-work claims, and kept candidate evidence separate from delivered code.

Fresh checks of the later `388d2d8` state pass **1,963 offline tests and 416 integration tests**, including disposable Mongo, Fuseki and QLever checks. Frontend tests, Connect tests and static gates also pass; the verification document records the earlier baseline separately. This review identifies substantial architectural work despite those results. It does not certify every workpackage criterion, every security property or historical correctness. Real-model evaluation and independent acceptance remain necessary.
