# Workpackage24: Real project setup and ResearchSpace integration

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): implementation specification; not implemented. Reviewed 2026-09-22.
Owner: DMW project owner, frontend owner and ResearchSpace operator.
Original plan mapping: **WP17**. Workpackage numbers intentionally differ from the draft's WP numbers.

A second real project can be configured and connected to its ResearchSpace deployment using the existing platform boundaries.

## Dependencies and plan references

Prerequisites: [Workpackage16](Workpackage16.md), [Workpackage22](Workpackage22.md),
[Workpackage23](Workpackage23.md). [Workpackage17](Workpackage17.md) is required
only when the deployment uses personal API connections; an instance-key project
does not depend on them. Real source-led modelling/extraction acceptance remains
the [shared methodological gate](refactor_plan.md#methodological-purpose-and-acceptance).
Relevant findings: **R2, R13, R14** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [0. Goals and non-goals](refactor_plan.md#0-goals-and-non-goals)
- [3.2 Project configuration](refactor_plan.md#32-project-configuration)
- [4.3 Export to triple stores and ResearchSpace](refactor_plan.md#43-export-to-triple-stores-and-researchspace)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [auth.py](../src/datamodel_workflow/auth.py) — Preserve existing authentication.
- [regests.py](../src/datamodel_workflow/routes/regests.py) — Document link/lookup boundary.
- [Drawer.tsx](../frontend/src/components/Drawer.tsx) — Existing navigation.
- [MainContent.tsx](../frontend/src/components/MainContent.tsx) — Existing document workspace.
- [Profile.tsx](../frontend/src/components/auth/Profile.tsx) — Connections/setup UI.
- [OntologyBranchContext.tsx](../frontend/src/ontologyBranch/OntologyBranchContext.tsx) — Existing branch-context pattern.
- [api.ts](../frontend/src/config/api.ts) — API configuration.
- [AuthContext.tsx](../frontend/src/auth/AuthContext.tsx) — Authentication integration boundary.

## Corpus and pipeline scope amendment (2026-09-24)

Reuse [WP26](Workpackage26.md) exact source revisions, [WP27](Workpackage27.md) external
inputs and [WP28](Workpackage28.md) reviewed mappings. [WP29](Workpackage29.md) lets users
compose supported stages/prompts and grant scoped corpus tools in DMW. Keep this package's
existing release/execution/export responsibility; do not introduce another import pipeline,
source authority or RG-specific engine. Freeze source, mapping, pipeline and permission
revisions in the run/release provenance as applicable. Existing evidence is never rebound
to a corrected or refreshed source silently.

## Implementation steps

1. Start only when a second real project's corpus, datamodel, users and export target are known. Reuse Workpackage16 config validation rather than inventing a general onboarding framework.
2. Expose project list/display terms and setup checks for corpus access, module snapshot, prompt/task readiness, model connection and export target. Return actionable missing-step results.
3. Add a small project switch/setup flow in the existing frontend; preserve branch and draft identity when switching context.
4. Define stable links between DMW documents/threads and ResearchSpace entities using the exported identifiers and actual target deployment.
5. Verify shared identity-provider support in both applications. Implement shared login only when supported and required; keep existing DMW auth as the fallback instead of replacing it.
6. Document installation ownership, recovery and connection checks for the real deployment. Preserve the one-customer-per-installation model.

## Acceptance and verification

- **W24-AC1:** A representative user configures the second project, opens source documents, completes a thread and follows an exported entity link to ResearchSpace.
- **W24-AC2:** Switching projects never exposes another project's draft/configuration accidentally; broken links and unavailable stores show recoverable errors.
- **W24-AC3:** Connection checks explain missing permissions/configuration without revealing secrets.
- **W24-AC4:** If shared login is implemented, login/logout/session expiry work across the actual identity-provider deployment; otherwise the limitation is explicitly documented.

Run existing frontend/auth regressions and a deployment-specific end-to-end acceptance checklist with the real project operator.

## Scope, cleanup and rollout

Reuse project, export and connection services. No multi-customer tenancy, duplicate search UI, new auth platform or ingestion subsystem.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

A second real project and verified ResearchSpace/identity-provider capabilities are mandatory start conditions. This is a conditional roadmap item, not a blocker for the RG refactor.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
