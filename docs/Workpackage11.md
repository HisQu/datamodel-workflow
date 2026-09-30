# Workpackage11: Modelling stages, scoped request tools and quality evaluation

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): implemented modelling conversation slice, 2026-09-24; **full acceptance pending**.
Preparation, shared worker execution, durable replies, model review and basic
corrections are connected and regression-tested. The pinned Core now supports
local exploratory runs; the first real-source attempt and correction are saved
with invalid checks and remain unapproved. Held-out historian quality comparison
and full acceptance remain open. See the [real Core review](workpackage11/RealCoreReview.md).
See the [implementation and remaining gates](workpackage11/Implementation.md).
Owner: DMW generation owner and domain reviewers.
Original plan mapping: **remaining WP6**. Workpackage numbers intentionally differ from the draft's WP numbers.

The shared engine translates the initial user request into CQs and uses them to develop
and iterate over a reviewable modelling bundle: plan, proposed ontology changes, example
ABox, shapes and executable CQ proposals, grounded in one pinned base snapshot. Existing
CQs and correct answers are not prerequisites. See [IntentCQWorkflow](IntentCQWorkflow.md).

**Methodology alignment (2026-09-24):** this is the first end-to-end technical Mode A slice
under the [shared purpose and rubric](refactor_plan.md#methodological-purpose-and-acceptance).
It includes readable persisted replies, source-backed interpretation and basic
same-thread correction. These cannot wait for WP14's compaction/session work or
WP16's second-domain proof. WP9a supplies the interface baseline; WP13's minimal
modelling integration develops alongside this package, before publishing delivery.

## Dependencies and plan references

Prerequisites: [Workpackage7](Workpackage7.md), [Workpackage8](Workpackage8.md), [Workpackage9](Workpackage9.md), [Workpackage10](Workpackage10.md).
Relevant findings: **R9, R10, R11, R14** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [6.2 Stages](refactor_plan.md#62-stages)
- [6.4 Output: self-contained datamodel snippets](refactor_plan.md#64-output-self-contained-datamodel-snippets)
- [7.5 Request tools (skill-style)](refactor_plan.md#75-request-tools-skill-style)
- [7.6 Evaluation](refactor_plan.md#76-evaluation)
- [14.2 Open](refactor_plan.md#142-open)

## Code and test entry points

Links identify existing files. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [create_prompt.py](../../OPA/src/opa/create_prompt.py) — Legacy modelling prompt source.
- [generation_methods.py](../../OPA/src/opa/generation_methods.py) — Legacy stage execution.
- [nlp_ont_pipeline.py](../../OPA/src/opa/nlp_ont_pipeline.py) — Legacy workflow.
- [ontology.py](../src/datamodel_workflow/routes/ontology.py) — Current generation/preview and review boundaries.
- [ontology_payloads.py](../src/datamodel_workflow/ontology_payloads.py) — Artifact formatting.
- [ontology_merge_review.py](../src/datamodel_workflow/ontology_merge_review.py) — Existing merge library integration.
- [CQ.tsx](../frontend/src/components/CQ.tsx) — Intent source.
- [ThreadComposer.tsx](../frontend/src/components/threads/ThreadComposer.tsx), [WorkflowPreparation.tsx](../frontend/src/components/threads/WorkflowPreparation.tsx) — Current generation intent and preparation inputs; the former ontology generation form is retired.
- [test_generation_request_contract.py](../tests/generation/test_generation_request_contract.py) — Contract to preserve.
- [engine.py](../src/datamodel_workflow/generation/engine.py), [prompts.py](../src/datamodel_workflow/generation/prompts.py) — Extend the existing annotation-only implementation and validated prompt schema, not a second executor.
- [project config](../src/datamodel_workflow/projects/config.py), [runtime](../src/datamodel_workflow/runtime/generation.py) — Existing configuration and explicit preparation boundary.
- [thread service](../src/datamodel_workflow/threads/service.py), [models](../src/datamodel_workflow/threads/models.py), [ThreadDetail](../frontend/src/components/threads/ThreadDetail.tsx) — Persist/replay conversation and link revisions through existing items.
- [modelling](../src/datamodel_workflow/generation/modelling.py), [shared execution](../src/datamodel_workflow/generation/execution.py) — Prepared multi-source proposals and bounded execution reused by annotation.
- [proposal parsing/evidence](../src/datamodel_workflow/generation/stages/modelling.py), [candidate composition](../src/datamodel_workflow/generation/candidate.py), [shared checker adapter](../src/datamodel_workflow/generation/modelling_checks.py) — Typed proposed artifacts, owned file changes and WP10 checks.
- [request tools](../src/datamodel_workflow/generation/request_tools.py), [versioned prompt](../src/datamodel_workflow/generation/prompt_sets/rg_modelling_v1.yaml) — Fixed scoped operations and the explicit JSON prompt revision.

- [modelling runtime](../src/datamodel_workflow/runtime/modelling.py), [durable output](../src/datamodel_workflow/generation/modelling_output.py) — Freeze authorized sources and persist bounded, replayable proposals.
- [modelling commands](../src/datamodel_workflow/threads/modelling.py), [HTTP routes](../src/datamodel_workflow/routes/thread_modelling.py) — Explicit generation, correction, continuation and immutable review receipts.
- [model review](../frontend/src/components/threads/ModelDraftReview.tsx), [conversation](../frontend/src/components/threads/ThreadConversation.tsx) — Actual model summaries, questions and navigable cited source records.
- [thread modelling integration tests](../tests/threads/test_thread_modelling_routes.py), [runtime tests](../tests/generation/test_modelling_runtime.py) — Two-source correction/review with disposable Mongo and frozen input preparation.

## Implementation steps

1. Port the pinned OPA plan/turtle prompt stages to the same registry and engine. Every stage starts a fresh provider context with explicit prior-stage artifacts, not the previous full prompt; the complete user-visible thread history remains readable.
   Extend WP8's annotation-only restriction through named parsers/validators/tools
   and validated stage dependencies. Prove both annotate → plan → turtle and an
   annotation-free modelling task from configuration. Pin the resolved task/prompt
   revision; do not add task-specific pipelines or an arbitrary workflow DSL.
   Modelling preparation selects/authorizes the actual source and segment inputs
   from links or resolved references, freezes their exact revisions with the base
   snapshot, and records which evidence was read. It must support the two-source
   scenario; the current single-target annotation preparation is not sufficient.
2. Require explicit intent for new modelling threads. Legacy adapters may use nonempty existing user input or saved CQ text, recording its source; no invented default intent. Empty legacy forms need the coordinated frontend change before enforcing this in production.
   Accept an ordinary natural-language request. Preserve it, translate it into proposed
   plain-language CQs and link each question to its intent source. Existing catalogue
   questions can be reused when meaning/scope match; an empty catalogue is valid. Ask
   only for material ambiguity, not for a hand-written CQ or SPARQL form.
3. Parse a typed artifact bundle. Keep the reusable self-contained snippet separate from the writable own-module patch; deterministically complete existing declarations from the index where feasible.
   Let candidate CQs guide concepts, relationships, shape proposals and example data;
   generate/refine executable queries against the resulting candidate model. Report how
   each question is addressed or why it remains unresolved. Validate against the pinned
   base plus current owned-term proposals, not the old released vocabulary alone. Bounded
   feedback may revise the bundle without a mandatory confirmation after every stage.
4. Validate schema references separately from newly minted ABox individuals. In Mode A, new schema terms must use owned namespaces; imported declarations may be included as read-only references but must never become imported-module edits.
5. Implement only the tools listed in section 7.5 through scoped services: term details/neighbours/search, accepted examples, contracts, similar documents and reference resolution. Every call inherits project, branch, snapshot and user permissions.
6. Apply per-tool output/time limits, novelty detection, cancellation and the thread budget/deadline. Optional retrieval failure can yield a warning; authorization, invalid snapshot and required-validator failure must stop progression. Tell the model to finish at the budget boundary and surface incomplete drafts.
7. Run offline metrics first, then the 10 held-out model comparisons with fixed model/prompt/snapshot and reviewed grading. Compare no-cutoff context, ranked context, tools and explanation variants; record variance and reviewer disagreements.
8. Store actual assistant replies and artifact references in the existing ordered
   thread items; distinguish them from tool/run activity. A follow-up creates a
   new attempt from explicit effective intent, decisions and selected draft/source
   references. Preserve original messages and superseded interpretations; retry
   keeps old frozen inputs. Do not feed every historical note as an equally active
   instruction or mutate a prior accepted revision. Basic correction works without
   provider sessions, compaction or publication.
   Define an explicit continuation transition for completed threads; it starts a
   new attempt and retains prior acceptance receipts. Do not bypass current terminal
   state checks by silently treating a message append as execution authorization.
9. Attach source document/segment/span references to example assertions and
   interpretations using WP2/5 identities. Validate quoted evidence against exact
   text; distinguish direct evidence, interpretation and unresolved ambiguity under
   the shared rubric. This evidence is needed now; WP20 later serializes it into
   the reviewed provenance vocabulary, without a parallel evidence store.

## Acceptance and verification

- **W11-AC1:** A later stage receives intended artifacts without the prior full prompt. Stored rendering is replayable and budget/tool termination is deterministic under a mock.
- **W11-AC2:** Repeated/no-new-information tools terminate; forbidden project documents cannot be fetched through references or fuzzy search.
- **W11-AC3:** A Mode A own-namespace schema addition is a proposal; changing imported schema fails; a valid new individual is not mistaken for an unknown schema term.
- **W11-AC4:** All outputs carry SHACL/CQ reports. A tool/validator failure cannot silently become acceptance.
- **W11-AC5:** On the held-out set, apply D6: no extra invented/unknown schema terms or failing expected CQs, and no worse paired review grades against the full compact baseline. Record failures and retain the safe baseline until resolved.
- **W11-AC6:** A plain-language request with no saved CQs produces traceable question/design
  proposals. A query may use a new proposed owned term. Missing expectations remain
  unassessed, while existing reviewed regressions cannot be altered silently to obtain a pass.
- **W11-AC7:** User corrections produce a new draft with visible added/revised/dropped
  questions and rationale; the original request, prior drafts and accepted contracts remain
  identifiable. Technical checks do not falsely mark the generated bundle as human-approved.
- **W11-AC8 (partially met; composition pending WP29):** Two configured supported
  stage compositions run through the same executor; an invalid dependency fails
  before a provider call. Editing configuration affects a new attempt without
  changing replay of the previous run. WP11 proves shared execution for installed
  fixed annotation and modelling recipes, not user-composed dependency graphs.
  WP29 owns the remaining graph/editor proof without treating this criterion as passed.
- **W11-AC9:** From two source records, a plain request and a correction survive
  reload with actual replies and ordered history. A candidate assertion resolves
  to its cited passage; ambiguity remains visible, and a correction revises the
  questions/model/example bundle without overwriting the earlier interpretation.
  A missing or mismatched evidence span cannot be presented as verified provenance.

Implemented tests include [modelling engine](../tests/generation/test_modelling_engine.py),
[candidate ownership](../tests/generation/test_modelling_candidate.py),
[proposal evidence](../tests/generation/test_modelling_proposals.py),
[shared execution](../tests/generation/test_generation_execution.py) and
[request tools](../tests/generation/test_request_tools.py). The proposed
The [offline comparison command](workpackage11/Evaluation.md) is implemented;
the reviewed held-out corpus, real paired grading and quality decision remain pending.
Human quality sign-off is separate from passing parser tests.

## Scope, cleanup and rollout

Remove duplicate stage-specific context/feedback logic from the new path. Do not implement automatic Turtle prefix repair unless C5 is explicitly reconsidered.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Choose whether shape/CQ generation is a separate stage based on measured quality. The grading rubric and D6 thresholds remain recorded decisions, not claims that tests already passed.

## Architecture alignment (2026-09-24)

Current annotation/plan/model combinations are initial recipes, not the final dynamic pipeline capability. WP29 lifts sequencing into validated user-configurable pipelines and grants scoped search skills; WP16/26 remove RG-only runtime source loading without duplicating stage functions.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
