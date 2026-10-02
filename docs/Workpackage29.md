# Workpackage29: In-app research pipelines, prompt sections and scoped skills

## Purpose

Let researchers compose versioned recipes, prompt sections, materials and scoped tools over one step registry, preparation contract and executor. Annotation, modelling and extraction are recipes, not separate engines.

## Dependencies

[WP8](Workpackage8.md), [WP9](Workpackage9.md), [WP11](Workpackage11.md), [WP16](Workpackage16.md)

[3.7 Configurable research pipelines and scoped skills](refactor_plan.md#37-configurable-research-pipelines-and-scoped-skills).

Code owners and verification: [generation/prompts.py](../src/datamodel_workflow/generation/prompts.py), [steps/registry.py](../src/datamodel_workflow/steps/registry.py), [pipeline/context.py](../src/datamodel_workflow/pipeline/context.py), [pipeline/runner.py](../src/datamodel_workflow/pipeline/runner.py), [pipeline/results.py](../src/datamodel_workflow/pipeline/results.py).

## Acceptance criteria

- **W29-AC1:** In one thread, inspect installed and browsable saved annotation/modelling recipes, edit and select an exact revision, choose authorized context and accepted-example use, and inspect all available resolved stage inputs with explicit future-output bindings and exact source/ontology/example provenance before generation. Missing runtime configuration shows a reason while leaving recipe inspection available.
- **W29-AC2:** In Pipelines, one keyboard-accessible palette adds and connects a starter stage from the server catalogue; selecting it opens an editable, reorderable text prompt. Authorized tools appear once by default, exceptions are inspectable, and no repeated all-tool lists appear on each step. Save/load through the existing recipe revision and replay an old run unchanged after editing the starter or its prompt.
- **W29-AC3:** Preview and Run use one frozen preparation identity: the available rendered inputs, source revisions, examples, context and prompt revision shown before the run equal those persisted in its attempt. The first-stage messages match the preview byte for byte; later stage messages are recorded after their dependencies resolve. Changing a linked source, intent, recipe, scope or configuration invalidates that preview; replay uses the old frozen bytes. No provider call occurs during preview.
- **W29-AC4:** Prove NER replacement with accepted examples, allowed labels, exact spans, feedback correction and a reviewable invalid draft. Prove OPA replacement with an annotation-to-plan-to-model recipe and a direct plan-to-model recipe, relevant/full bounded ontology context choices, iterative historian correction, and CQ/SHACL/evidence review leading into checked extraction. Run these through thread routes for RG and a non-RG corpus; do not call the legacy NER/OPA engines.
- **W29-AC5:** In the UI, compose an RG modelling recipe and a different non-RG recipe with another stage/prompt combination; both use the same executor and storage contracts.
- **W29-AC6:** Change one prompt section and one stage binding, inspect the resolved difference, run a small sample and replay the older attempt against its original frozen contract.
- **W29-AC7:** Type `@` followed by a partial record ID, choose an authorized result by keyboard from the shared source lookup and inspect the exact resolved revision; `1/82` finds the canonical RG record while an external ID stays literal. Reject ambiguous/inaccessible references and stale autocomplete responses. Insert an `{examples:n}` marker directly or through a named block with explicit count and placement; reject incompatible/unknown accepted output, record ordered examples and why each was included, and replay the old rendered prompt after source, example or prompt edits.
- **W29-AC8:** Give a stage read/search access to corpus A only. Searches naming corpus B, malicious instructions in corpus A, stale permissions and redirected external URLs cannot obtain B or remote access.
- **W29-AC9:** Revoke a grant during a running stage: its next dynamic source call fails, derived cache entries cannot bypass the revocation, and unpublished output cannot be published or resumed without explicit review under current grants. Existing protected audit is preserved.
- **W29-AC10:** A source query produces an exact cited dataset manifest; later source corrections or connector refreshes do not alter the running attempt. Unicode offsets and structured-field references resolve to the selected revision.
- **W29-AC11:** Cycles, missing stage outputs, unauthorized tools, unknown skill versions, incompatible schemas and budget overrun fail clearly without partially running paid stages.
- **W29-AC12:** Cancellation, crash recovery, per-stage failure and ambiguous provider responses obey existing worker rules; no automatic duplicate billable runs.
- **W29-AC13:** A historian can express intent, choose material/skills, adapt the recipe, inspect CQs and proposal evidence, correct it, and continue to the same checked extraction contract. Pipeline validity alone does not establish historical quality.

Resolve supported step kinds and typed ports through one server registry and frozen preparation contract. Declare context/material/tool needs and current grants; attaching a reference grants nothing. Freeze exact prompt sections, selected source/output revisions, examples with ordered inclusion reasons, model/connection, tools and limits. Resolve future output bindings only at their dependency boundary. Current grant revocation blocks dynamic calls, resume and publication without rewriting protected audit. Human review and AI assessment remain distinct steps/authority; recipe validity does not establish historical quality.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
