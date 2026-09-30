# Workpackage1: Baseline, compatibility inventory and evaluation fixtures

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): baseline tooling and bounded cleanup implemented; domain baseline approval pending. Updated 2026-09-22. See the [execution record](workpackage1/README.md).
Owner: DMW backend. Johannes and historians jointly define good results; Patrick independently owns the frontend.
Original plan mapping: **WP0**. Workpackage numbers intentionally differ from the draft's WP numbers.

A reproducible baseline and an endpoint-to-consumer inventory make later rewrites measurable. This package starts immediately; reviewed gold data is needed before ranking and quality sign-off, not before writing foundation modules.

The inbox workflow may deliberately change legacy interactions and API shapes. Backend work supplies clear capabilities and migration contracts; it does not own the interface implementation. Reuse useful routines, preserve unfinished user work, and assess improvements against both user perspectives rather than freezing current screens or defects.

## Delivered artifacts and remaining review

- [Execution record](workpackage1/README.md): isolated worktree, reproducible commands, dependency evidence, results and limitations.
- [Interface inventory](workpackage1/InterfaceInventory.md): all 62 routes, frontend/CLI consumers, migration dispositions, tests and explicit gaps.
- [Deletion inventory](workpackage1/DeletionInventory.md): small verified removals and prerequisites for larger replacement.
- [Evaluation baseline](workpackage1/EvaluationBaseline.md): candidate metadata, source/segment integrity, immutable references and a joint review gate. The manifest contains no invented gold documents or approvals.

Scope refinement: inventory every route, but add behavioral tests around the changed boundaries and critical workflow outcomes. Full behavioral coverage of unchanged legacy routes is not asserted; each recorded gap must be resolved before its capability is replaced or rolled out. This keeps WP1 focused on a useful baseline rather than building an exhaustive second implementation of the outgoing stack.

## Dependencies and plan references

Prerequisites: none; start here.
Relevant findings: **R1, R3, R14** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [1. Current state](refactor_plan.md#1-current-state)
- [7.6 Evaluation](refactor_plan.md#76-evaluation)
- [9.4 API and frontend contract](refactor_plan.md#94-api-and-frontend-contract)
- [13. Work packages](refactor_plan.md#13-work-packages)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [python-ci.yml](../.github/workflows/python-ci.yml) — Offline backend, static and frontend test jobs; remote execution still needs CI evidence.
- [justfile](../justfile) — Reproducible test environment, lock regeneration and complete deterministic test commands.
- [test_dependencies.py](../scripts/test_dependencies.py), [requirements.txt](../tests/requirements.txt) — Small test environment derived from declared dependencies and constrained by the runtime lock.
- [conftest.py](../tests/conftest.py), [run_tests.py](../scripts/run_tests.py) — Credential-independent test setup and offline execution profile.
- [test_workflow_http_contract.py](../tests/application/test_workflow_http_contract.py), [test_generation_boundary.py](../tests/generation/test_generation_boundary.py) — HTTP scope, terminal outcome, worker result and rollback regressions.
- [evaluation_baseline.py](../scripts/evaluation_baseline.py), [manifest.json](../tests/fixtures/evaluation/manifest.json) — Candidate/reviewed validation; real corpus selection remains pending.
- [test_generation_request_contract.py](../tests/generation/test_generation_request_contract.py) — Generation request and response assertions.
- [test_merge_review_contract.py](../tests/github/test_merge_review_contract.py) — Merge behavior to preserve.
- [test_ner_copy_draft.py](../tests/generation/test_ner_copy_draft.py) — Copy-draft and version-list behavior missing from the plan's brief inventory.
- [client.ts](../frontend/src/api/client.ts) — Client boundary.
- [NerDialog.tsx](../frontend/src/components/ner/NerDialog.tsx) — Annotation endpoint consumers.
- [OntologyReviewDialog.tsx](../frontend/src/components/ontology/OntologyReviewDialog.tsx) — Merge edit/prepare/publish consumers.
- [threads.py](../src/datamodel_workflow/routes/threads.py) — Current durable thread status and replayable event boundary; the former dual browser runner is retired.
- [CQ.tsx](../frontend/src/components/CQ.tsx) — User-authored intent data.
- [kompetenzfragen_RG_gesamtkatalog_1.md](references/kompetenzfragen_RG_gesamtkatalog_1.md) — Available CQ review catalogue.

## Implementation steps

1. Record the DMW commit, dependency pins, environment versions and fixture hashes. Distinguish sibling checkouts from installed/pinned packages. Confirm the actual ontology commit/module layout with its owner; do not assume PR #67's filenames.
2. Inventory every frontend and CLI call: method, path, request aliases, authentication, branch/version identity, response shape, progress scale, error behavior and consuming component. Include copy-sources/copy-draft, labels, viewer, upload, merge editing, branch import and events acknowledgements.
3. Add HTTP contract fixtures using FastAPI clients and injected repositories/providers. Preserve useful existing tests; replace internal-wrapper assertions only after their external behavior is covered.
4. Put deterministic backend tests in CI with explicit test dependencies. Separate live-provider, GitHub and disposable-Mongo integration tests; normal CI must not read real credentials or production data.
5. Prepare roughly 20 real core-ontology documents total, proposed as 10 development plus 10 held-out. Johannes and historians confirm the split, source revisions, segment identities, intent, relevant terms, CQ scope/answers and grading rubric. Candidate tooling cannot supply their judgments.
   Apply the [shared domain rubric](refactor_plan.md#methodological-purpose-and-acceptance):
   evidence fidelity, interpretation versus explicit statement, uncertainty/omissions
   and whether the intended question is answered. Include a source that challenges
   the first interpretation; record reviewer corrections instead of treating parser
   or CQ execution success as historical accuracy. Human approval remains pending.
6. Measure historical cost separately from new-core quality. Existing local debug metadata lacks measured tokens/cost/latency; report unknown rather than turning context estimates into measured usage. Subsequent approved runs record actual input/output/cached tokens when available, validation results and both reviewers' grades.

## Acceptance and verification

- **W1-AC1:** A clean environment runs the selected deterministic tests without provider keys or Mongo/GitHub access. Deliberately changing an endpoint alias, terminal result shape or branch identity fails a contract test.
- **W1-AC2:** Every registered route has consumer/disposition and explicit test evidence or a named coverage gap. Changed boundaries have behavioral regressions. Historical/unreferenced routes have evidence; uncovered retained capabilities are handoff gates before their replacement, not silently treated as tested.
- **W1-AC3:** Gold fixtures have a fixed snapshot and reviewed expectations; missing catalogue materials are recorded rather than fabricated. Human-dependent quality sign-off remains pending until reviewers supply it.

Run `just test` after installing the locked frontend dependencies. This executes the offline backend suite and all existing frontend tests. Exact results, static checks, warnings and the intentionally failing reviewed-data gate are recorded in the [execution record](workpackage1/README.md).

## Scope, cleanup and rollout

No production data or active engine is removed. Delete only verified redundant source/test code in this package. Keep original fixtures immutable; add explicit replacement expectations when behavior is intentionally changed.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Johannes has confirmed he can represent both review perspectives; separate people are not required. The candidate six-file ontology set from `Ontology-Development/core` is now pinned; see [CoreOntologyBaseline](workpackage1/CoreOntologyBaseline.md). Review the documented import-closure gaps before vocabulary-dependent work. Real documents, grading rubric and actual approval are still pending. Dates and delivery estimates follow staffing; this package does not invent deadlines or approvals.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
