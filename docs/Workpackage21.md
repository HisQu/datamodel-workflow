# Workpackage21: Mode B batches, acceptance policy and measurable quality

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): prospective dataset checking, server-authorized one-record execution,
inbox correction/review, registered draft-pilot membership, durable draft
extraction batches and source-grounded modelling handoff implemented, 2026-09-25; reviewed real pilot, released batches
and semantic acceptance remain open.
See the [dataset checking record](workpackage21/Implementation.md) and
[WP20 candidate/executor preview](workpackage20/Implementation.md).
Owner: DMW worker owner and first extraction project's reviewers.
Original plan mapping: **remaining WP14; C14**. Workpackage numbers intentionally differ from the draft's WP numbers.

At least 200 documents can be extracted against a frozen release with per-result visibility, controlled acceptance and a reviewed quality report.

## Dependencies and plan references

Prerequisites: [Workpackage9](Workpackage9.md), the relevant review interface from
[Workpackage13](Workpackage13.md), and [Workpackage20](Workpackage20.md)'s immutable
candidate contract for the bounded pilot. Released batches additionally require
WP20's approval against that pilot evidence. Implement the executor once and use
it in both paths; this is staged delivery, not a circular package completion gate.
Relevant findings: **R7, R11, R12** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [4. Two operating modes](refactor_plan.md#4-two-operating-modes)
- [4.1 Releasing a datamodel for extraction](refactor_plan.md#41-releasing-a-datamodel-for-extraction)
- [9.3 Lanes and worker (D9)](refactor_plan.md#93-lanes-and-worker-d9)
- [12. Cut candidates: do we need it?](refactor_plan.md#12-cut-candidates-do-we-need-it)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [e2e.py](../src/datamodel_workflow/routes/e2e.py) — Synchronous ontology/annotation diagnostics, distinct from extraction batches.
- [e2e_batch_runner.py](../src/datamodel_workflow/e2e_batch_runner.py) — Existing diagnostics CLI client.
- [ThreadBatchPanel.tsx](../frontend/src/components/threads/ThreadBatchPanel.tsx) — Browser batch entry; draft extraction UI is being wired to the shared API.
- [thread_batches.py](../src/datamodel_workflow/routes/thread_batches.py) — Shared durable annotation and draft extraction batch API.
- [test_e2e_batch_parser.py](../tests/tooling/test_e2e_batch_parser.py) — Input selection tests.
- [e2e_ids_sample.txt](../scripts/testdata/e2e_ids_sample.txt) — Existing sample input convention.

## Corpus and pipeline scope amendment (2026-09-24)

Reuse [WP26](Workpackage26.md) exact source revisions, [WP27](Workpackage27.md) external
inputs and [WP28](Workpackage28.md) reviewed mappings. [WP29](Workpackage29.md) lets users
compose supported stages/prompts and grant scoped corpus tools in DMW. Keep this package's
existing release/execution/export responsibility; do not introduce another import pipeline,
source authority or RG-specific engine. Freeze source, mapping, pipeline and permission
revisions in the run/release provenance as applicable. Existing evidence is never rebound
to a corrected or refreshed source silently.

## Implementation steps

1. Implement extract → validate using the same engine, queue, run records and acceptance service. Mode B forbids new schema terms while allowing valid new instance identifiers. First expose a bounded draft-only pilot against WP20's candidate, with explicit manual review and no automatic acceptance/export.
2. Pin the candidate or approved release per batch and distinguish their authority;
   persist document membership, per-document attempts and an aggregate projection.
   Closing the browser does not cancel scheduling. Normal released execution rejects
   unapproved candidates; the pilot's reviewed evidence feeds WP20 release approval.
3. Default to reviewed batches until C14's real project need and D18 policy are approved. If automatic acceptance is enabled, require explicit batch opt-in and the release's rules; failed/unknown validation goes to review.
4. Define a sample policy before running: population/strata, selection seed, sample size, severity categories, acceptable error threshold and the decision on failure. The plan's 'within your margin' must become a recorded numeric gate.
5. Run applicable corpus CQs locally over the declared pilot draft dataset under
   the candidate's scope and reviewed expectations; retain failures and missing
   outputs in its accounting instead of filtering them away. Released execution
   checks candidate outputs against the released expectations before acceptance.
   The prospective dataset combines the pinned accepted destination/reference data
   with proposed additions, replacements and removals. Apply the selected SHACL
   shapes to this dataset as well as individual records before approving candidate
   integration. Neither path requires an external store before Workpackage22;
   a local versioned dataset can establish this gate. Include only explicit pinned
   reference data; a
   missing required value cannot be supplied by ontology example individuals.
   Bind dataset membership, replacement semantics and expected destination revision
   to the result. WP22 must recheck if its destination changes before the write.
6. Record per-document results, rejected/needs-review outcomes, latency, throughput, usage and human quality. Support explicit retry of failures without reaccepting already completed items.
7. Reprocessing for a new release selects changed text/config/snapshot dependencies. Begin with a documented conservative selection rule if precise affected-document analysis is not yet justified.
8. Let a reviewer return a source-grounded exception to a new or existing Mode A
   thread, linking the run/result, release, document revision/span, observed CQ or
   shape outcome and the reason for reconsideration. Reuse existing thread items
   and artifact references. WP11 handles any proposed question/model/shape/prompt
   revision; the extraction engine cannot weaken contracts to clear a failure.
   A provider failure alone is not evidence of a modelling defect.

   The first implemented path creates a **new** modelling discussion from a saved
   extraction draft, selected source evidence and the reviewer's reason. The
   existing continuation lifecycle retains exact source, attempt, draft and
   candidate references; it neither runs a model nor changes the extraction.
   Linking into an existing discussion and a real historian-reviewed correction
   remain open. See the [handoff record](workpackage21/Implementation.md#return-extraction-evidence-to-model-design).

## Acceptance and verification

- **W21-AC1:** A 200-document mock/disposable-service batch produces a terminal accounting for all 200 inputs, respecting configured concurrency and budgets.
- **W21-AC2:** Real reviewed pilot output meets the agreed sample threshold; validation success alone is not counted as semantic accuracy.
- **W21-AC3:** Unchecked auto-accept leaves all drafts for review; checked auto-accept still rejects every result that fails its approved acceptance policy.
- **W21-AC4:** Retry and browser reconnect do not duplicate accepted records. Older-version artifacts remain accessible after a new release.
- **W21-AC5:** Corpus-level CQ results distinguish expected absence, changed answers and errors with traceable document membership.
- **W21-AC6:** A reviewed pilot against an unapproved candidate remains draft-only,
  records the exact inputs and human judgment, and its outputs cannot be automatically
  accepted or exported. Only separate WP20 release approval authorizes normal
  released execution; it consumes the pilot evidence without a second engine.
- **W21-AC7:** A reviewer sends an ambiguous source case back to Mode A, revises
  the interpretation under the [shared rubric](refactor_plan.md#methodological-purpose-and-acceptance),
  and can trace that proposal to the extraction evidence. Earlier release contracts
  and accepted graphs remain unchanged; adoption requires a new release decision.
- **W21-AC8:** Records that pass separately but violate a declared cross-record
  SHACL constraint fail integration together. Changed destination/reference data
  invalidates the check; failed or unavailable required checks cannot be accepted
  or exported. A pilot can exercise this against a local dataset with no external store.

Add proposed tests/extraction/test_mode_b_batch.py and failure-injection tests. The 200-input
mock run proves capacity/accounting only. Agree and record the real semantic pilot's
documents, size, costs and review threshold before executing it; do not claim a
mock proves historical quality or automatically authorize a 200-document paid run.
Use the same pilot evidence for WP20's approval of the matching candidate.

## Scope, cleanup and rollout

No independent batch engine or state machine. Provider batch APIs are added through GTA only when the first project needs them and their benefit is measured.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

C14 is explicitly deferred until a real extraction project needs automation. Without that decision, implement reviewed batch execution only; do not invent a quality margin.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
