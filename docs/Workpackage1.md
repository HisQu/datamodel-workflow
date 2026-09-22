# Workpackage1: Baseline, compatibility inventory and evaluation fixtures

Status: implementation specification; not implemented. Reviewed 2026-09-22.
Owner: DMW backend, with frontend and ontology reviewers.
Original plan mapping: **WP0**. Workpackage numbers intentionally differ from the draft's WP numbers.

A reproducible baseline and an endpoint-to-consumer inventory make later rewrites measurable. This package starts immediately; reviewed gold data is needed before ranking and quality sign-off, not before writing foundation modules.

## Dependencies and plan references

Prerequisites: none; start here.
Relevant findings: **R1, R3, R14** in the [implementation review](ImplementationReview.md#critical-findings).

- [1. Current state](refactor_plan.md#1-current-state)
- [7.6 Evaluation](refactor_plan.md#76-evaluation)
- [9.4 API and frontend contract](refactor_plan.md#94-api-and-frontend-contract)
- [13. Work packages](refactor_plan.md#13-work-packages)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [python-ci.yml](../.github/workflows/python-ci.yml) — CI currently runs F821 and compile checks, not pytest.
- [justfile](../justfile) — Existing test commands cover only a subset.
- [test_generation_request_contract.py](../tests/test_generation_request_contract.py) — Generation request and response assertions.
- [test_merge_review_contract.py](../tests/test_merge_review_contract.py) — Merge behavior to preserve.
- [test_ner_copy_draft.py](../tests/test_ner_copy_draft.py) — Copy-draft and version-list behavior missing from the plan's brief inventory.
- [client.ts](../frontend/src/api/client.ts) — Client boundary.
- [NerDialog.tsx](../frontend/src/components/ner/NerDialog.tsx) — Annotation endpoint consumers.
- [OntologyReviewDialog.tsx](../frontend/src/components/ontology/OntologyReviewDialog.tsx) — Merge edit/prepare/publish consumers.
- [useWorkflowRunner.ts](../frontend/src/hooks/useWorkflowRunner.ts) — Events and polling are both active.
- [CQ.tsx](../frontend/src/components/CQ.tsx) — User-authored intent data.
- [kompetenzfragen_RG_gesamtkatalog_1.md](references/kompetenzfragen_RG_gesamtkatalog_1.md) — Available CQ review catalogue.

## Implementation steps

1. Record the DMW commit, dependency pins, environment versions and fixture hashes. Distinguish sibling checkouts from installed/pinned packages. Confirm the actual ontology commit/module layout with its owner; do not assume PR #67's filenames.
2. Inventory every frontend and CLI call: method, path, request aliases, authentication, branch/version identity, response shape, progress scale, error behavior and consuming component. Include copy-sources/copy-draft, labels, viewer, upload, merge editing, branch import and events acknowledgements.
3. Add HTTP contract fixtures using FastAPI clients and injected repositories/providers. Preserve useful existing tests; replace internal-wrapper assertions only after their external behavior is covered.
4. Put deterministic backend tests in CI with explicit test dependencies. Separate live-provider, GitHub and disposable-Mongo integration tests; normal CI must not read real credentials or production data.
5. Create about 20 core-ontology fixture documents with text revisions, segment identities, intent, expected relevant terms, CQ scope and expected answers. Keep 10 held-out documents for final generation comparison. Domain reviewers own gold labels.
6. Measure historical cost separately from new-core quality. Define the baseline before prompt changes and record input/output/cached tokens, validation results and reviewer grades.

## Acceptance and verification

- **W1-AC1:** A clean environment runs the selected deterministic tests without provider keys or Mongo/GitHub access. Deliberately changing an endpoint alias, terminal result shape or branch identity fails a contract test.
- **W1-AC2:** The endpoint inventory has a consumer and test for every active route; historical or unused routes are marked with evidence.
- **W1-AC3:** Gold fixtures have a fixed snapshot and reviewed expectations; missing catalogue materials are recorded rather than fabricated. Human-dependent quality sign-off remains pending until reviewers supply it.

Run the current focused baseline from ImplementationReview.md, then the expanded deterministic pytest suite and the frontend tests through scripts/dev_server.py frontend-test. These future full-suite results must be recorded by the implementer.

## Scope, cleanup and rollout

No production deletion. Keep original fixtures immutable; add explicit replacement expectations when behavior is intentionally changed.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Name reviewers and approve the gold set and grading rubric. Dates and delivery estimates follow staffing; this package does not invent deadlines.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](ImplementationReview.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](ImplementationReview.md#implementation-order) · [Overall plan](refactor_plan.md)
