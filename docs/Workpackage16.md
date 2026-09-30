# Workpackage16: Complete project configuration and prove a second domain

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): source-read, versioned-store adapter and bounded non-RG modelling/review integration slices implemented 2026-09-24; complete configuration, real second corpus, checked publication and historian acceptance remain pending. See the [integration proof and explicit refresh behavior](workpackage16/Implementation.md).
Owner: DMW project owner with the second-domain reviewer.
Original plan mapping: **remaining WP12**. Workpackage numbers intentionally differ from the draft's WP numbers.

The minimal project boundary becomes a validated, versioned configuration proven on RG and one small non-RG fixture project.

WP11 delivered tested annotation and modelling stages through one executor using
installed fixed recipes under the
[methodological contract](refactor_plan.md#methodological-purpose-and-acceptance).
[WP29](Workpackage29.md) owns user-composed, validated pipeline graphs and in-app
editing. This package supplies their shared project/corpus configuration boundary
and proves a second domain. Reuse WP2/8/11 schema and registries. RG extraction
needs its resolved release configuration, not completion of an unrelated
second-domain demonstration. WP20 owns the narrow extraction
release/policy configuration, and WP21 owns its stage execution, using this same
schema rather than waiting for or duplicating full second-domain setup.

## Dependencies and plan references

Prerequisites: WP2 project/source identities. The generic corpus adapter/configuration slice proceeds alongside WP12-15; final cutover still follows [WP15](Workpackage15.md).
Relevant findings: **R2, R6, R14** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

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
- [test_branch_storage.py](../tests/application/test_branch_storage.py) — Branch behavior.
- [test_e2e_batch_parser.py](../tests/tooling/test_e2e_batch_parser.py) — Legacy reference/batch parsing.

## Implemented source-read slice

[CorpusSource and its installed adapter](../src/datamodel_workflow/projects/corpus_sources.py)
supply ordered text sections and an immutable revision independent of the text hash.
Preparation, linked records and accepted-example eligibility use one batched read
boundary. RG field layout stays in its adapter. A non-RG in-memory fixture proves
the shared contract with different IDs/revisions and Unicode/CRLF text. WP26 now
adds a persistent versioned adapter, correction history and installation-owned
read/edit policy for a configured non-RG project. This is not the second-domain
end-to-end proof or WP27 upload/onboarding flow.
See [runtime tests](../tests/generation/test_generation_runtime_loading.py) and
[source contract tests](../tests/generation/test_generation_source_texts.py).

## Scope amendment: corpus ownership

Own generic configuration and adapter selection here; corpus revisions belong to WP26, external I/O to WP27, mapping to WP28. No second source identity, generation loop or connector framework. Existing runs keep frozen configuration and exact source revisions.

[WP29](Workpackage29.md) owns the in-app composition/editor delivery over this schema:
versioned stage graphs, prompt sections, typed bindings and per-stage scoped tool grants.
Configurable pipelines are a core product requirement, not a developer-only YAML escape hatch.
The initial RG recipe must not define the limits of the engine.

## Implementation steps

1. Extend Workpackage2's schema, rather than defining a second one, for all section 3.2 settings: corpus/segments, module contracts, knowledge roles, annotations, tasks, prompts, allowed connections/budgets and export targets.
2. Keep code implementations in a static adapter/parser/validator/tool registry and user-tunable content in the existing configuration format. Validate project references on save and delegate pipeline order/bindings to WP29's resolver; freeze the resolved config revision in runs. The in-app editor writes this same configuration authority.
3. Finish moving repository paths and RG assumptions into the RG project adapter. Keep existing route/field naming through transport adapters.
4. Build a small annual-report-style fixture project from already extracted text, with different ID syntax, segment structure, ontology namespaces and an annotation-free task. Reuse [WP26](Workpackage26.md) source revisions and the upload slice of [WP27](Workpackage27.md); include one corrected OCR value. Do not build an OCR engine in the project adapter.
5. Run Mode A through generation, review, acceptance, catalogue checks and module publishing on both projects using the same engine.
6. Verify project-scoped authorization and cache/storage identity throughout. Configuration changes affect new runs only unless the user explicitly creates a new attempt.

## Acceptance and verification

- **W16-AC1:** The second fixture project runs end to end without RG-specific conditionals in generation, knowledge, contracts or threads.
- **W16-AC2:** Invalid corpus adapters, project grants, namespaces and source paths fail on project configuration save; WP29 validates cycles, stage bindings and tool grants when a pipeline is saved or run.
- **W16-AC3:** Changing config cannot alter replay of an existing run. Same document IDs across projects remain isolated.
- **W16-AC4:** Both RG legacy UI and the second project's API flow retain their respective reference/segment semantics.

Add proposed tests/application/test_project_config.py and a second-domain end-to-end fixture using mock provider and disposable persistence. Run RG regressions unchanged.

## Scope, cleanup and rollout

Delete leftover RG constants from core modules; retain RG-specific behavior only in the adapter. Do not add a plugin discovery framework or multi-customer tenancy.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

A fixture project proves architecture only. The 2026-09-24 scope amendment makes bring-your-own corpus a required product capability. WP26-28 deliver preparation, connectors and mapping; Workpackage24 reuses their onboarding and still needs a real project for ResearchSpace acceptance.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
