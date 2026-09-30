# Workpackage7: Knowledge index and measured context ranking

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): source-aware backend and full-context annotation integration completed
2026-09-23; ranked production cutoff and domain evaluation remain open.
Owner: DMW retrieval owner with ontology reviewers.
Original plan mapping: **WP4**. Workpackage numbers intentionally differ from the draft's WP numbers.

A deterministic, inspectable ranking reduces context only when evidence supports it. The whole compact own datamodel remains the no-cutoff baseline of the same pipeline.

The [implementation note](workpackage7/README.md) covers explicit ontology
roles, per-pinned-source ownership, imported labels, bounded lexical ranking,
short descriptions, and the full own-model runtime baseline. The runtime uses
GTA's estimated token count, records context index identity, and refuses to
truncate the full model. The offline benchmark prints four contexts and reports
fixed-cutoff recall@5/nDCG@5, full-detail coverage, and rendered size against
the full baseline. Its fixture is synthetic, so proposed D6 quality thresholds
are not approved or claimed. The local `coreApplied` catalogue now resolves a
verified 15-module exploratory closure, and the viewer reads that same pinned
closure and exact module bytes. Official ontology identities, selected external
variants, production activation and release approval remain separate review
gates; the earlier missing-local-import-pin blocker no longer describes this
technical baseline.

The bounded accepted-model-example slice now uses the existing accepted-result
selector and a configured trial index to rank eligible current primary sources.
It does not change the knowledge-context cutoff or establish ranking quality;
those gates still need the benchmark and reviewer inspection below.

## Dependencies and plan references

Prerequisites: [Workpackage1](Workpackage1.md), [Workpackage4](Workpackage4.md), [Workpackage6](Workpackage6.md).
Relevant findings: **R1, R5, R9** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [7.2 Knowledge configuration per datamodel](refactor_plan.md#72-knowledge-configuration-per-datamodel)
- [7.3 Relevance ranking](refactor_plan.md#73-relevance-ranking)
- [7.4 Short descriptions](refactor_plan.md#74-short-descriptions)
- [7.6 Evaluation](refactor_plan.md#76-evaluation)
- [14.2 Open](refactor_plan.md#142-open)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [ontology_viewer.py](../src/datamodel_workflow/services/ontology_viewer.py) — Existing RDF traversal patterns; reuse parsing inputs, not UI payloads.
- [annotation_labels.py](../src/datamodel_workflow/annotation_labels.py) — Label mapping to move to snapshot classes.
- [ontology_helpers.py](../src/datamodel_workflow/ontology_helpers.py) — Legacy context policy.
- [ontology_context.py](../../OPA/src/opa/rag/ontology_context.py) — Retiring context source.
- [rgo_core.ttl](../../Ontology-Development/src/ontology/rgo_core.ttl) — Actual local ontology properties.
- [test_context_mode_policy.py](../tests/generation/test_context_mode_policy.py) — Compatibility behavior to retain.
- [test_viewer_ontology.py](../tests/ontology/test_viewer_ontology.py) — Existing graph fixtures.

## Implementation steps

1. Implement proposed knowledge/index.py, ranking.py and descriptions.py over the pinned closure. Configure label/definition/example/anchor roles; do not hard-code stringInRG, old RG classes or the planned fco module names.
2. Start with lexical retrieval and a bounded, deterministic graph expansion over relevant edge types. Compare a recognized ranking method only where the gold benchmark identifies a gap; avoid shipping multiple unused strategies.
3. Produce ranked terms with reasons and ownership/module identity. Restrict annotation contexts to configured label classes; reuse the same index.
4. Render full and brief tiers within the model's token budget. Include all own terms when the compact model is small. Measure the size of full plus brief context, not just the full-detail tier.
5. Include accepted co-usage only after examples exist; key it by the accepted-set revision. Cache short descriptions with all referenced/config inputs.
6. Publish a deterministic benchmark and 3–5 printed contexts. Record D6 targets as proposed gates: complete gold visibility, at least 85% full-detail coverage, and at most one-third baseline size when baseline exceeds the stated small-model threshold.

## Acceptance and verification

- **W7-AC1:** Gold recall/nDCG and rendered size are reproducible from fixture hashes; unknown properties or label changes are handled by config.
- **W7-AC2:** Cycles and dense neighbourhoods terminate; adding a high-degree imported vocabulary does not accidentally consume the whole context budget.
- **W7-AC3:** Changing a related term label or ranking configuration invalidates affected output. Empty accepted data does not break ranking.
- **W7-AC4:** Cutoffs are approved only after the benchmark and reviewer inspection. Do not claim final quality equivalence before Workpackage11's held-out model comparison.

Add proposed tests/knowledge/test_knowledge_index.py and scripts/benchmark_context.py with an offline fixture mode and machine-readable metrics.

## Scope, cleanup and rollout

Keep only the chosen ranking implementation and its no-cutoff setting. Dense retrieval and extra ranking strategies need measured justification.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

D6 thresholds and the core snapshot require reviewer sign-off; failures produce a tuning task or retain full compact context, not weakened validation.

## Architecture alignment (2026-09-24)

Ranking and search must work over configured corpus/ontology roles. WP29 adds explicit per-stage corpus/subset grants; relevance or prompt text never expands access. Reuse the same index and ranking implementation.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
