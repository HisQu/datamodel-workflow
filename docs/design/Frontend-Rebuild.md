# Frontend baseline and integration

**Johannes's binding decision, 2026-10-08:** use Patrick's working frontend as
the baseline. Remove the separate `frontend-next` application and rebuild the
workflow integration inside `frontend/`. This replaces the earlier recommendation
to build a separate shell.

Keep the familiar top bar, document drawer, Regest / Split / Ontology navigation,
branch selection, language and theme controls, profile, ontology viewer, annotation
editor and merge review. Add Thread and Pipeline views using the same components
and theme tokens. The older dialogs specify required functionality; generation and
recorded human actions belong in the work area rather than new popup workflows.

## Ownership

- `application/` composes the retained shell and URL navigation.
- `documents/` reads exact neutral sources and accepted results using Patrick's viewers.
- `discussions/` owns the private inbox, conversation and recorded human input.
- `pipeline/` owns graph editing, immutable recipe selection, preview and run controls.
- `components/ontology`, `components/ner`, `components/ui` retain the proven viewers,
 editors and shared controls.
- `auth/` supplies one authenticated transport; generated OpenAPI contracts supply
 the API types. New views do not create another auth session or runner.

Patrick's frontend in `origin/dev` at `ec5e7522` is the reference. German label
preference, annotation-to-ontology selection and the resizable merge review are
integrated selectively, preserving the refactor's existing backend contracts.
Onboarding full-text search and a historical combined viewer need their corresponding
backend contracts before activation; they are not simulated in the UI.

There is one frontend in the launcher, build and CI. Fictional corpus fixtures remain
available in an isolated backend profile for safe tests; they do not define a second
interface. Real corpus access and visual/user acceptance remain separate checks.

The workflow and provenance requirements in [Workflow-System-Design.md](Workflow-System-Design.md)
remain applicable. [UX-Foundation.md](UX-Foundation.md) guides the new workflow views;
where its separate-shell layout disagrees with this decision, Patrick's baseline wins.
