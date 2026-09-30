# Workpackage12: Contract-aware merge and atomic module publishing

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): bounded implementation integrated on the refactor branch; release gates remain.
See [implementation and remaining gates](workpackage12/Implementation.md).
Owner: DMW backend and Patrick/ontology module owners.
Original plan mapping: **WP7 plus module publishing brought forward from WP13**. Workpackage numbers intentionally differ from the draft's WP numbers.

A reviewed TBox, shape catalogue and CQ catalogue are published from one validated commit, with imported modules protected and recoverable GitHub/Mongo coordination.

Publishing preserves the [methodological review boundary](refactor_plan.md#methodological-purpose-and-acceptance):
the reviewer sees how the question, source interpretation and proposed contract
changed. Technical success and accepting one example do not promote generated
expectations automatically. Publication is also not permission to extract at scale;
WP20's extraction release has its own tested prompts and acceptance policy.

## Dependencies and plan references

Prerequisites: [Workpackage4](Workpackage4.md), [Workpackage10](Workpackage10.md), [Workpackage11](Workpackage11.md).
Relevant findings: **R4, R11, R12** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [3.3 Datamodel versions and imports](refactor_plan.md#33-datamodel-versions-and-imports)
- [3.4 Datamodel contracts: competency questions and shapes](refactor_plan.md#34-datamodel-contracts-competency-questions-and-shapes)
- [9.4 API and frontend contract](refactor_plan.md#94-api-and-frontend-contract)
- [14.1 Decided](refactor_plan.md#141-decided)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [ontology.py](../src/datamodel_workflow/routes/ontology.py#L444) — Current sequential file uploads.
- [ontology.py](../src/datamodel_workflow/routes/ontology.py#L2197) — Merge preparation.
- [ontology.py](../src/datamodel_workflow/routes/ontology.py#L2288) — Merge publishing.
- [github_io.py](../src/datamodel_workflow/github_io.py) — GitHub file/ref writes.
- [ontology_merge_review.py](../src/datamodel_workflow/ontology_merge_review.py) — Existing matching/patch application to reuse.
- [branch_storage.py](../src/datamodel_workflow/branch_storage.py) — Branch latest-version update.
- [OntologyReviewDialog.tsx](../frontend/src/components/ontology/OntologyReviewDialog.tsx) — Existing edit and publish UX.
- [OntologyReviewPanel.tsx](../frontend/src/components/ontology/review/OntologyReviewPanel.tsx) — Merge review UI.
- [test_merge_review_contract.py](../tests/github/test_merge_review_contract.py) — Merge regressions.
- [test_github_io_contract.py](../tests/github/test_github_io_contract.py) — GitHub write behavior.

## Implementation steps

The existing local [checker CLI](../scripts/check_datamodel.py) accepts exact
candidate source hashes and shape modules for precommit and final-release
checks. It retains the job-directory path and SHA-256 guards.

1. Keep the ontology_merging matching/patch logic. Split publishing orchestration out of the large route and make the HTTP handler translate only request/response/errors.
2. Build the proposed editable own-module source tree, preserving untouched/imported files.
   Keep generated combined/reasoned artifacts in a separate output location. Run the shared
   check/build entry point on the immutable final source candidate; an optional ODK recipe
   supplies only the artifacts/checks selected by policy. Include checked sources, matching
   generated outputs and receipt in the proposed publication tree. Do not overwrite editable
   modules with inferred output or run ODK's independent commit/tag workflow.
3. Revalidate the final edited candidate, including all six catalogue rules and accepted-example regressions. Tie the review acknowledgement to candidate hashes and expected branch head.
   Verify the [build receipt](ODKIntegration.md#one-checking-contract) against actual source,
   import, shape, CQ, fixture, policy/tool and output hashes. Direct developer PRs and DMW
   candidates use the same versioned command/profile. Checks on an earlier source tree or
   a later transformed output are insufficient. Keep source-tree identity independent of
   final commit identity so the manifest does not hash itself circularly.
4. Create blobs/tree/commit and advance the branch without force, parented to the expected head. If the branch moves, reject and rebuild/review against the new head; do not publish a stale prepared merge.
5. Create the version tag against the exact validated commit, not a later read of head. Record a small publish operation so tag creation and Mongo latest-version updates can resume idempotently after partial failure; GitHub and Mongo are not one transaction.
6. Require explicit review of generated contract changes through an additive extension of existing review components. Until that UI is available, keep contract-changing publish unavailable rather than accepting unseen changes.
   Reuse WP11's source/intent/draft references to explain why a CQ, shape or model
   changed, including unresolved interpretation and consciously deferred questions.
   No separate provenance or review conversation store is introduced.
7. Support module ownership, separate module versions and full-stack versions now. Verify a snapshot with two imports and an independent own-module release. Imported files remain byte-identical.
8. Make upload and any alternate release path invoke the same publish gate so none can bypass validation.

## Acceptance and verification

- **W12-AC1:** Failure after any GitHub/Mongo step is recoverable without a second logical release or tag pointing to a different commit.
- **W12-AC2:** Concurrent branch movement rejects the stale candidate; all released module contracts are from the exact same intended commit.
- **W12-AC3:** A dangling shape/CQ reference or failing reviewed regression blocks upload and merge-publish alike with named failures.
- **W12-AC4:** An imported-module edit fails, while an own-module release preserves imported hashes and is readable by viewer and generation.
- **W12-AC5:** An edit after validation invalidates the review acknowledgement; approval of an older draft cannot publish the new one.
- **W12-AC6:** Source/output tampering or a stale build receipt blocks publication. A valid
  optional-tool build leaves source/import bytes intact and has no branch/tag authority;
  the existing single publisher advances the exact checked candidate. CI success alone
  does not satisfy human review or authorize release.

Extend merge and GitHub contract tests; add proposed tests/publishing/test_publish_atomicity.py with failure injection and a staging GitHub repository integration test. Reuse Git tree/ref APIs documented in ImplementationReview.md.

## Scope, cleanup and rollout

Replace sequential per-file release writes for switched paths; retain generic file operations for unrelated legitimate consumers. Preserve the existing merge UI/library instead of rebuilding it.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Patrick's module upload layout and contract review UI are real release dependencies. D22 requires this work before catalogue publishing, so original WP13 cannot wholly wait for Phase B.

## Architecture alignment (2026-09-24)

Publish the datamodel contract only. Source correction and imported datasets have separate revisions/provenance (WP26/27); mappings reference a pinned contract (WP28). Preserve exact source evidence and shared checker identity across all corpus types.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
