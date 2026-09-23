# Workpackage16: Complete project configuration and prove a second domain

Status: implementation specification; not implemented. Reviewed 2026-09-22.
Owner: DMW project owner with the second-domain reviewer.
Original plan mapping: **remaining WP12**. Workpackage numbers intentionally differ from the draft's WP numbers.

The minimal project boundary becomes a validated, versioned configuration proven on RG and one small non-RG fixture project.

WP11 is responsible for proving configurable supported stage compositions for Mode A under the
[methodological contract](refactor_plan.md#methodological-purpose-and-acceptance).
This package completes project configuration and its second-domain proof; it does
not introduce dynamic workflows for the first time. Reuse WP2/8/11 schema and
registries. RG extraction needs its resolved release configuration, not completion
of an unrelated second-domain demonstration. WP20 owns the narrow extraction
release/policy configuration, and WP21 owns its stage execution, using this same
schema rather than waiting for or duplicating full second-domain setup.

## Dependencies and plan references

Prerequisites: [Workpackage15](Workpackage15.md).
Relevant findings: **R2, R6, R14** in the [implementation review](ImplementationReview.md#critical-findings).

- [3.1 Concepts](refactor_plan.md#31-concepts)
- [3.2 Project configuration](refactor_plan.md#32-project-configuration)
- [3.5 Boundaries with parallel work](refactor_plan.md#35-boundaries-with-parallel-work)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [branch_storage.py](../src/datamodel_workflow/branch_storage.py) — RG storage adapter.
- [regests.py](../src/datamodel_workflow/routes/regests.py) — Current corpus/list API.
- [github_io.py](../src/datamodel_workflow/github_io.py) — Remaining fixed source paths.
- [api_models.py](../src/datamodel_workflow/api_models.py) — Legacy request models.
- [regestIdParser.ts](../frontend/src/utils/regestIdParser.ts) — RG reference syntax to retain behind an adapter.
- [regestIdFormatter.ts](../frontend/src/utils/regestIdFormatter.ts) — Existing formatting.
- [CQ.tsx](../frontend/src/components/CQ.tsx) — Project intent consumer.
- [test_branch_storage.py](../tests/test_branch_storage.py) — Branch behavior.
- [test_e2e_batch_parser.py](../tests/test_e2e_batch_parser.py) — Legacy reference/batch parsing.

## Implementation steps

1. Extend Workpackage2's schema, rather than defining a second one, for all section 3.2 settings: corpus/segments, module contracts, knowledge roles, annotations, tasks, prompts, allowed connections/budgets and export targets.
2. Keep code implementations in a static adapter/parser/validator/tool registry and user-tunable content in YAML. Validate cross-references and task order on save; freeze the resolved config revision in runs.
3. Finish moving repository paths and RG assumptions into the RG project adapter. Keep existing route/field naming through transport adapters.
4. Build a small annual-report-style fixture project from already extracted text, with different ID syntax, segment structure, ontology namespaces and an annotation-free task. No ingestion/OCR system.
5. Run Mode A through generation, review, acceptance, catalogue checks and module publishing on both projects using the same engine.
6. Verify project-scoped authorization and cache/storage identity throughout. Configuration changes affect new runs only unless the user explicitly creates a new attempt.

## Acceptance and verification

- **W16-AC1:** The second fixture project runs end to end without RG-specific conditionals in generation, knowledge, contracts or threads.
- **W16-AC2:** Invalid adapter/tool names, cyclic or impossible stage references, wrong namespaces and missing source paths fail on configuration save.
- **W16-AC3:** Changing config cannot alter replay of an existing run. Same document IDs across projects remain isolated.
- **W16-AC4:** Both RG legacy UI and the second project's API flow retain their respective reference/segment semantics.

Add proposed tests/test_project_config.py and a second-domain end-to-end fixture using mock provider and disposable persistence. Run RG regressions unchanged.

## Scope, cleanup and rollout

Delete leftover RG constants from core modules; retain RG-specific behavior only in the adapter. Do not add a plugin discovery framework or multi-customer tenancy.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

A fixture project proves architecture only. Workpackage24's setup/ResearchSpace work still waits for a second real project.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](ImplementationReview.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](ImplementationReview.md#implementation-order) · [Overall plan](refactor_plan.md)
