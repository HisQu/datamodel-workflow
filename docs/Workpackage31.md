# Workpackage31: Consolidate competency questions throughout research

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): in progress. Manual decisions record exact saved intent, CQ/plan sources and proposed results in the existing private thread history. A researcher can author the first questions, reword, keep, merge, split, defer or retire questions, inspect the decision after reloading, and explicitly bind its result to a new prepared attempt. Same-thread merge can select questions from multiple exact proposals with source-qualified lineage. Bounded pinned-catalogue adaptation and same-owner cross-thread decision reuse have software proof for one question each; the latter is preview-only. A question-only recipe uses the same runner and saves its own reviewable result. Saving during a run leaves that run's inputs unchanged. Cross-owner/collaborative sharing, full HYP-001 comparison and optional CQ-Manager capture remain open. This package continues [WP10's contract checks](Workpackage10.md), [WP29's single recipe and run path](Workpackage29.md), and [WP30's versioned CQ workspace](Workpackage30.md). See the [local walkthrough](workpackage31/LocalAcceptance.md); software evidence is separate from historian acceptance.
Owner: DMW owns saved CQ decisions, revision and publication integration; historians own question meaning and expectations; Patrick owns integrated presentation. CQ-Manager remains separately owned. DMW's pinned module catalogue is the executable release source.

## Research behavior and timing

A researcher may consolidate **at any point**: before the first modelling turn, while examining a generated plan or draft, after a correction, before a catalogue promotion, or after an extraction exception. From the current CQ view, selected questions, or a thread, they can compare exact source question revisions (or the initial saved intent when no CQ exists), make a keep/reword/merge/split/defer/retire decision, record why, and save the resulting proposed question revision. A later consolidation never edits an earlier prepared attempt, reviewed draft, published catalogue commit or extraction release. It starts a new revision and, if run again, a new prepared attempt.

The evidence shown for each input includes its exact wording, scope, query if present, revision/source identity and origin; the output records the chosen wording and scope, source-to-result links, decision, reason, decision maker and time. Preserve alternatives and disagreement as attributable discussion references or deliberately captured text with access rules, and distinguish a discussion from the decision that resolves it. A one-person interpretation can be recorded without claiming team agreement. Team review is an explicit, separately authorized action, not something inferred from comments, ratings or another person's private thread. An optional Git issue mirror requires deliberate selection of shareable decision evidence; it never posts private thread history by default. Several inputs may yield one question, or one input several questions; retained inputs remain traceable. Show unresolved questions without forcing a premature merge.

The selected saved intent or CQ artifact supplied to generation must say which resulting revision is active. Consolidation made mid-run cannot alter the inputs already frozen for that run. At a subsequent stage boundary, use an explicit new attempt with the selected CQ revision and rerun the dependent stages through WP29's existing recipe/worker; do not splice new meaning into an executing attempt. A post-extraction exception can link back to the exact released CQ and propose a revision in Mode A. It does not retroactively alter accepted output.

Changing a question's meaning or applicability removes its inherited query/answer authority: carry the old query and reviewed expectation only as historical evidence, and set the new result to **unassessed** until query, applicable fixture, expected answer and not-applicable judgment are reviewed against that revision. A wording-only correction may retain them only after an explicit same-meaning judgment. Missing expectations are neither empty expected results nor passing checks. Reuse WP10's CQ codec/comparator and WP12's publication gate; no consolidation decision alone publishes an ontology contract or approves extraction. An authored annotation-label list remains the sole extraction label policy: neither a merged CQ nor a proposed ontology class automatically enters that list.
At publication, a reviewed catalogue or base-example expectation belongs to
that example. The current proposed ABox needs its own explicit reviewed answer
for each applicable CQ ID; accepted regression fixtures keep their separate
reviewed answers. A consolidation decision cannot supply any of these reviews.

## Implementation slices

Delivered scope of slices 1–2: author from the exact saved initial intent, or select
a valid CQ/plan stage of an exact saved draft or an earlier decision in that same
thread. Unselected questions remain in order. Decisions use the existing append-only
items, owner/project scope, optimistic revisions and operation replay; no CQ
registry or scheduler was added. The selected collection becomes the recipe's
typed `prepared.cqs` input only when explicitly chosen for a new attempt. The
terminal model's plan must preserve its questions unchanged; the plan's own
unresolved modelling issues and other exploratory stages remain independent.
No saved recipe is silently rewritten. All resulting questions remain
unassessed; an old draft remains the source for historical query evidence.
Question-only results have an exact terminal CQ stage and a separate `cq_review`
receipt. That review cannot authorize ontology publication or extraction. A later
attempt can revise the saved questions without inventing a plan or model; the
original output remains unchanged. Generated questions still require selected
source material; manual authoring from intent can precede record selection.

The same-thread multi-source merge slice has focused and maintained-browser
software evidence. Its bounded ordered `source_selections` resolve exact
CQ/plan drafts or saved decisions through the existing private thread owner.
The first selection supplies the base collection; its unselected questions stay
in order, while later selections contribute only chosen questions and
`source_selection_index` lineage. Older single-source decisions remain readable.
The browser retained the earlier CQ attempt, saved and reopened source-qualified
links, then explicitly used the merged result in a new reviewed model draft;
4/4 scripted replies and second-owner denial passed. This does not extend
access to another owner's thread or a shared catalogue. [Local proof](workpackage31/LocalAcceptance.md#same-thread-multi-source-merge)
does not establish historian approval.

The bounded pinned-catalogue slice has software proof for one question. The [CQ catalogue
adapter](../src/datamodel_workflow/threads/cq/catalogue.py) reads a verified
closure and turns exactly one module question into a local proposal with a
derived ID; the original query, expectation and origin remain in the
frozen source row as evidence. [Source resolution](../src/datamodel_workflow/threads/cq/sources.py)
and the existing [decision command](../src/datamodel_workflow/threads/cq/decisions.py)
reuse the same ordered transform, owner-scoped history, CAS and lineage. The
[thread route](../src/datamodel_workflow/routes/thread_modelling.py) exposes the
menu; [CQDecisionEditor](../frontend/src/components/threads/CQDecisionEditor.tsx)
selects it without making the original catalogue answer authoritative for the
derived question. The [fictional browser adaptation](archive/RefactorLocalAcceptance-2026-09-30.md#one-pinned-catalogue-cq-adapted-before-generation)
saved and reopened the decision, selected it in a new pinned attempt and
reviewed the resulting draft with two scripted replies; a second owner was
denied. This is a local unassessed decision, not cross-thread sharing, a
catalogue edit or historian acceptance of the full HYP-001 question set.

The same-owner cross-thread slice reads an exact saved decision through
[`thread_decision(thread_id,item_id)`](../src/datamodel_workflow/threads/cq/contracts.py)
and [source resolution](../src/datamodel_workflow/threads/cq/sources.py). It
rechecks the donor's relative ancestry and current evidence grants, then uses
the existing pure transform and owner-scoped decision store to save a new local
unassessed result. The UI reuses paginated owner-thread listing and filtered
items for explicit selection; it does not fetch full histories or create a
shared CQ authority. In the [maintained-browser preview trial](archive/RefactorLocalAcceptance-2026-09-30.md#same-owner-cq-decision-from-another-thread),
the recipient reworded one donor question, reopened its exact lineage and
selected it for a pinned recipe preview with **no generation attempt**; a
second owner could not read or reuse the donor. Collaborative review and the
full HYP-001 question set remain open.

The shared worker now retries an outcome reservation when an unrelated audit
append advances the thread revision while the same claim remains live. It retains
the same outcome identity and never repeats the provider request. Lost claims and
non-concurrency failures retain their existing behavior. This is the common worker
fix needed to record decisions during a run, rather than a CQ-specific execution path.

1. **Manual revision-bound decision.** Add one concise decision action to WP30's draft/CQ view, first for existing owner-scoped thread artifacts. It reads selected exact source revisions, requires the decision, resulting question(s) and reason, and appends an immutable decision record linked to the new draft/CQ revision. The current [thread repository](../src/datamodel_workflow/threads/repository.py) already provides owner scope, ordered items and optimistic thread revisions; [modelling review](../src/datamodel_workflow/threads/modelling.py) already ties a receipt to an exact draft. Extend these owners rather than creating a second question store. Let a user inspect prior decisions from the question and the older attempt. Map records to WP30's eventual module catalogue editor through its Git compare-and-swap publication path, never a browser-maintained catalogue.
2. **Correctness and concurrency.** Keep the transformation from selected revisions and decision to resulting proposals pure; validate source identities, allowed scope, duplicate/split links and expectation disposition before persistence. Require the observed thread or catalogue revision and authorization on every read/write; stale, concurrent or cross-owner/project selections fail without partial decisions. A retry with the same operation identity is idempotent. Preview and dispatch pin the selected resulting CQ bytes/hash alongside the existing source, recipe and draft identities. The single checker reports unassessed outcomes explicitly. Changes to a semantic CQ binding create a new recipe revision under WP29/30; a layout change does not.
3. **Optional external capture.** If the project elects to use CQ-Manager for a team round, add a narrow capture/import adapter for selected question details and consolidation links, followed by an explicit DMW review and mapping to an owned module. Retain remote instance, project/group, question and consolidation UUIDs, current version, exact captured bytes/hash, capture time, source-to-result links, and available comments/attribution as evidence. Replaying identical bytes is idempotent; a changed remote item yields a new proposed revision, never silent sync. Do not copy its Vue board, build another catalogue or infer approval from a rating. Its current Markdown/CSV export omits revision/discussion/consolidation context; use a deliberate JSON/API snapshot where available. The inspected CQ-Manager history preserves older wording/version/editor but not old queries, references or example answers; consolidations point to mutable question rows and comments lack revision binding. Mark these provenance limits in the capture. Before live shared integration, confirm Daniel's intended version and repair/verify project membership and cross-project consolidation checks upstream; DMW independently authorizes the destination. See the [pinned source review](workpackage29/BeneficePetitionPipelineExample.md#cq-manager-reuse-inspected-source-and-integration-boundary) and [C19](refactor_plan.md#14-decisions).

## Acceptance

- In the fictional HYP-001 case, a historian compares 3.08, 3.01, S04, S06 and the proposed no-possession question, saves a reasoned keep/merge/defer decision, and sees each exact input and resulting revision on reopening. A split and a retained unresolved question remain legible without losing origins.
- A changed-meaning result is unassessed until its query and expected answer receive explicit review; empty/false expected results are still representable. A later decision does not change an old prepared attempt, accepted draft, catalogue commit or release. A new attempt freezes the selected CQ revision and follows the same stage/validation path.
- Stale revisions, duplicate retries and foreign owner/project references are handled deterministically. A personal discussion stays private unless deliberately included in an authorized team review or optional issue mirror; no automatic issue posting or message sending occurs.
- If external capture is enabled, selected source IDs and result links survive capture/replay, missing historical fields are shown as unknown, and remote edits cannot mutate a frozen DMW run. Cross-project reads/contributions are rejected before live integration. A captured example answer or rating never becomes a reviewed regression or team approval.

The smallest delivery is slice 1 plus its revision/access tests and an HYP-001 walkthrough. Defer the CQ-Manager adapter until the manual decision and exact-revision path work. Keep schemas limited to fields needed for a real decision and observed source facts; reuse the current Git source, checker, worker and frontend CQ owner. Functional decision validation belongs beside the existing revision service, with configuration at the project/recipe owner and no new scheduler or prompt store. Historian review of meaning remains a separate acceptance gate.

## Code ownership and design requirements

- [Proposed questions](../src/datamodel_workflow/generation/stages/modelling.py) and [saved outputs](../src/datamodel_workflow/generation/modelling_output.py) own draft content; [CQ catalogue codec](../src/datamodel_workflow/validation/catalogue.py) owns the released representation. Reuse their contracts rather than duplicating a question registry.
- [Saved-draft lookup](../src/datamodel_workflow/threads/modelling_drafts.py), [thread repository](../src/datamodel_workflow/threads/repository.py) and [review service](../src/datamodel_workflow/threads/modelling.py) own scoped revision reads, append-only decisions and concurrency. [Publication preparation](../src/datamodel_workflow/publishing/preparation.py) owns promotion of the exact reviewed result. [ModelDraftReview](../frontend/src/components/threads/ModelDraftReview.tsx) displays the saved artifact, with no browser-owned approval state.
- [CQ decisions](../src/datamodel_workflow/threads/cq/__init__.py) own the bounded request contract, [pure transformation](../src/datamodel_workflow/threads/cq/transform.py), exact [source resolution](../src/datamodel_workflow/threads/cq/sources.py) and scoped [decision command](../src/datamodel_workflow/threads/cq/decisions.py) through the existing thread repository. [Modelling inputs](../src/datamodel_workflow/generation/modelling.py) consume the exact selected proposal. [CQDecisionEditor](../frontend/src/components/threads/CQDecisionEditor.tsx) is a thread interaction; artifact display remains separate. The shared [worker queue](../src/datamodel_workflow/threads/queue.py) owns outcome concurrency for every workflow.
- **DRY and modularity:** one pure decision transformation, one revision service, one checker; keep transport and external capture outside question semantics. Reuse established typed interfaces and optimistic concurrency, with explicit failure behavior and no generic flags framework.
- **Functional, maintainable design:** use named, shallow steps with explicit inputs and results. Put configurable policy at the project/use-case owner. Remove superseded code and obsolete tests when callers move, retain the existing frontend patterns, and add abstractions only for demonstrated reuse.
- **Verification:** cover the acceptance cases above through the actual revision API and disposable Mongo adapter, plus a focused frontend walkthrough. Passing technical tests does not supply historian approval or missing external provenance.
