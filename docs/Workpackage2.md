# Workpackage2: Minimal project context, identities and settings

Status: implementation specification; not implemented. Reviewed 2026-09-22.
Owner: DMW backend; MongoDBAPI contract owner.
Original plan mapping: **early parts of WP12 and WP16; D11**. Workpackage numbers intentionally differ from the draft's WP numbers.

Generation and storage receive one explicit project/run context from the beginning. Only the RG configuration and neutral interfaces needed by the first workflow are implemented here.

## Dependencies and plan references

Prerequisites: [Workpackage1](Workpackage1.md).
Relevant findings: **R2, R3, R6** in the [implementation review](ImplementationReview.md#critical-findings).

- [2. Target architecture](refactor_plan.md#2-target-architecture)
- [3.1 Concepts](refactor_plan.md#31-concepts)
- [3.2 Project configuration](refactor_plan.md#32-project-configuration)
- [3.3 Datamodel versions and imports](refactor_plan.md#33-datamodel-versions-and-imports)
- [9.2 Data model in MongoDB (D8)](refactor_plan.md#92-data-model-in-mongodb-d8)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [settings.py](../src/datamodel_workflow/settings.py) — Existing environment-based defaults.
- [env.py](../src/datamodel_workflow/env.py) — Runtime environment boundary.
- [app.py](../src/datamodel_workflow/app.py) — Composition and startup.
- [branch_storage.py](../src/datamodel_workflow/branch_storage.py) — BranchContext and existing repositories.
- [ontology_refs.py](../src/datamodel_workflow/ontology_refs.py) — Reuse version/ref validation.
- [ontology_identity.py](../src/datamodel_workflow/services/ontology_identity.py) — Current single-file resolution.
- [api_models.py](../src/datamodel_workflow/api_models.py) — Existing identity aliases.
- [auth.py](../src/datamodel_workflow/auth.py) — Existing authentication and authorization.
- [test_settings.py](../tests/test_settings.py) — Defaults regression tests.
- [test_generation_request_contract.py](../tests/test_generation_request_contract.py) — Legacy identity compatibility.

## Implementation steps

1. Define small immutable Document/Segment references, ProjectConfig, RunContext and DatamodelSnapshot metadata in proposed projects/models.py and projects/rg.py. Distinguish project, branch, module version, closure hash, document text revision, task and draft revision.
2. Keep BranchContext as the RG storage adapter. Include project identity in new repositories and indexes now; do not rename existing collections or create a new ORM.
3. Define the minimal validated YAML fields required for RG: corpus adapter, module sources, owned namespaces, knowledge properties, prompt/task references and instance connection policy. Reject unknown executable plugin names; use a static code registry.
4. Introduce one pydantic-settings object at process startup. Migrate touched new paths; leave old environment behavior behind an explicit compatibility boundary until cut-over. Do not scatter settings singletons across modules.
5. Write a scope/permission matrix for project reads, own threads, team review, publishing and personal connections using current auth identities. Check scope inside application services as well as HTTP handlers.
6. Specify document/segment text hashes and offset units. Preserve the current browser's UTF-16 offsets at its boundary; use one documented core representation and explicit conversion if it differs.

## Acceptance and verification

- **W2-AC1:** Two projects with the same document ID, branch name and version cannot resolve to each other's data or cache entries.
- **W2-AC2:** Legacy ontology_identity and loose fields still coalesce; conflicting identities fail before I/O.
- **W2-AC3:** Invalid YAML, unknown stage/adapter names and missing required settings produce actionable field errors.
- **W2-AC4:** RG references round-trip through one resolver; a fixture containing a supplementary Unicode character round-trips spans across Python and browser representations.

Extend tests/test_settings.py and tests/test_generation_request_contract.py; add proposed tests/test_project_context.py and shared Unicode/reference fixtures.

## Scope, cleanup and rollout

Reuse existing branch/version normalization and auth dependencies. Remove duplicated constants only from touched paths; full neutral storage migration belongs to Workpackage23.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Approve the initial permission matrix and offset representation. Snapshot bytes/hash construction are implemented in Workpackage4.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](ImplementationReview.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](ImplementationReview.md#implementation-order) · [Overall plan](refactor_plan.md)
