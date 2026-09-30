# Workpackage8: Versioned prompts and the functional annotation engine

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): the versioned prompt renderer and annotation stage run through the
current thread worker. Schema-v2 recipes now support named one-level text
blocks, exact published material references, and ordered editable role
messages in the same renderer. This records renderer implementation evidence;
current acceptance status is maintained in the completion plan.
Owner: DMW generation owner.
Original plan mapping: **WP5**. Workpackage numbers intentionally differ from the draft's WP numbers.

One small engine renders, calls, parses and validates an annotation stage. Preview executes the same preparation code without making a model call.

## Dependencies and plan references

Prerequisites: [Workpackage3](Workpackage3.md), [Workpackage4](Workpackage4.md), [Workpackage6](Workpackage6.md), [Workpackage7](Workpackage7.md).
Relevant findings: **R7, R9, R14** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [6.1 One recipe](refactor_plan.md#61-one-recipe)
- [6.2 Stages](refactor_plan.md#62-stages)
- [6.3 Prompts](refactor_plan.md#63-prompts)
- [13. Work packages](refactor_plan.md#13-work-packages)

## Code and test entry points

The new engine and prompt routes are in this repository. Sibling-repository
links refer to the pinned local workspace layout.

- [EngineBoundary.md](workpackage8/EngineBoundary.md) — implemented input, prompt, provider and persistence contracts.
- [engine.py](../src/datamodel_workflow/generation/engine.py) — pure preparation and bounded GTA execution.
- [prompts.py](../src/datamodel_workflow/generation/prompts.py) — safe YAML, rendering and Git-pinned prompt reads/writes.
- [annotate.py](../src/datamodel_workflow/generation/stages/annotate.py) — parser and annotation validation.
- [prompt routes](../src/datamodel_workflow/routes/prompts.py) — authenticated default/team read and personal owner write.
- [engine tests](../tests/generation/test_annotation_engine.py), [prompt route tests](../tests/generation/test_prompt_routes.py) — focused behavior and no-network Git write contract.

- [prompt_creation.py](../../NER/src/ner/scripts/prompt_creation.py) — Legacy prompt source.
- [llm_and_validation.py](../../NER/src/ner/scripts/llm_and_validation.py) — Legacy parse/feedback behavior.
- [annotation_spans.py](../src/datamodel_workflow/annotation_spans.py) — Span routines to reuse.
- [annotation_entities.py](../src/datamodel_workflow/annotation_entities.py) — Entity normalization.
- [annotation_guidelines.py](../src/datamodel_workflow/annotation_guidelines.py) — Guideline loading.
- [ontology_preview.py](../src/datamodel_workflow/services/ontology_preview.py) — Preview assembly to replace.
- [cli.py](../src/datamodel_workflow/cli.py) — Temporary stage/dry-run CLI.
- [prompt sets](../src/datamodel_workflow/generation/prompt_sets) — Installed versioned prompt inputs; the former frontend prompt defaults were retired with direct generation.
- [test_annotation_spans.py](../tests/generation/test_annotation_spans.py) — Span behavior.
- [annotationSpans.ts](../frontend/src/utils/annotationSpans.ts) — Browser offset boundary.

## Implementation steps

1. Create proposed generation/context.py, engine.py, prompts.py and stages/annotate.py. Preparation is a pure transformation after explicit I/O loading; the engine receives its provider and dependencies rather than importing routes or Mongo.
2. The initial YAML prompt sets contain stable IDs, message parts, stage declarations and parameterized placeholders. Validate unknown placeholders and unsupported declarations on save; no arbitrary template evaluation or dynamic code imports. WP29 moves stage order, bindings, allowed tools and parser/validator policy into the single pipeline definition while retaining this versioned prompt rendering service.
3. Pin set repository/commit/path/prompt ID and configuration in each run. Persist the exact rendered messages or immutable content references sufficient to reconstruct them.
4. Port the installed/pinned NER prompt before optimizing. Since the new core and example eligibility differ, compare rendering on identical frozen inputs; record intentional changes separately from model quality.
5. Use existing span/entity validation through the agreed offset boundary. Add one shared validation-feedback loop with an explicit stopping budget; invalid output remains a draft/report and never silently drops entities.
6. Support default and personal prompt files without mutating defaults. Enforce ownership of edits while retaining agreed team visibility; use the shared GitHub/cache primitives.
7. Expose dry-run/preview and a deterministic mock-provider run. A stage returns artifacts, usage and validation; thread persistence belongs to the caller.

## Acceptance and verification

- **W8-AC1:** Preview and execution preparation produce identical ordered messages for identical pinned inputs; preview invokes the provider zero times.
- **W8-AC2:** Editing a prompt later does not change reconstruction of a stored run. Personal saves cannot overwrite defaults.
- **W8-AC3:** Repeated mentions, overlapping spans, missing labels and supplementary Unicode characters have explicit, stable outcomes.
- **W8-AC4:** A malformed response enters feedback once according to policy; budget exhaustion produces a useful report, not an infinite loop or accepted result.

Extend span and guideline tests; add proposed tests/generation/test_prompt_sets.py and tests/generation/test_annotation_engine.py using the deterministic GTA boundary. Run reviewed side-by-side old/new samples.

## Scope, cleanup and rollout

No generic workflow DSL beyond named existing stages and placeholders. Remove duplicate preview construction for switched consumers; keep its HTTP adapter.

Land with the cohesive refactor PR. Keep existing consumers on their tested
path until their adapters pass; switch each consumer once, and never run both
generation engines for one user action. The first implementation executed one
`annotate` stage; the current thread path also validates supported v2 stage
bindings, tools, blocks and exact materials before provider calls. Personal
prompt GET/PUT and exact-commit selection now have a frontend recipe editor.
The remaining consumer cutover is tracked in [D6](archive/RefactorCompletionEvidence-2026-09-29.md#d6--complete-generalisation-and-legacy-cutover).

## Decisions and external dependencies

The first prompt port is a behavioral baseline, not a promise of byte-identical live output after ontology replacement. Reviewed differences are recorded.

## Architecture alignment (2026-09-24)

Prompt sections are editable/versioned in DMW through WP29. Preserve the single rendering/execution service; move annotation-specific defaults into the RG recipe, with one authority for pipeline stage order and bindings.
The current editor inserts markers and exact source revisions into that same
recipe. Preparation resolves the references through the installed corpus and
freezes rendered messages; current grants are checked again before provider
calls and source tools. Accepted examples use the existing acceptance slot and
annotation validator. A selected example is evidence for a prompt, never an
instruction, release decision or replacement for span/label checking. See
[WP29](Workpackage29.md) for the NER/OPA capability contract. Current implementation
status and remaining acceptance gates are in the [completion plan](RefactorCompletionPlan.md).
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
