# ADR-0008: Steps and Workflows pin their definitions and bind data through typed selectors

- Status: proposed
- Date: 2026-10-19
- Deciders: Johannes
- Requirements: FR-WF-1, FR-WF-2, FR-THREAD-2, FR-THREAD-5, FR-VERSION-1, FR-VERSION-4,
  NFR-4, NFR-16. Detail: [workflows.md](../components/workflows.md).

## Context

Prompts, label lists, steps and Workflows are versioned items (FR-VERSION-1). Their file
formats are stored for good in project repositories, so their shape is hard to change. Two
forces pull apart: a Workflow version must say exactly what runs (FAIR, NFR-16), and a fork
must be able to continue the same Workflow "with a newer datamodel, or another description
of which annotation labels matter" (Johannes, Q-14).

## Options

1. **Everything by item ID,** resolved at run time. Flexible, but a Workflow version does
   not fix what it runs.
2. **Everything pinned by version,** data included. Exact, but every new ontology version
   needs a new Workflow version, and a fork with newer data needs an edit.
3. **Definitions pin definitions; data is bound per Thread.** A Workflow pins its steps and
   a step its prompt by `VersionRef`. What a step works on (ontology, corpus, label list)
   comes from the Thread's exact bindings through typed selectors, each either floating
   ("as of the Thread's content version") or pinned, and every turn records what each
   selector resolved to.
4. **A template language with logic** (for example Jinja) instead of typed selectors.

## Decision

Option 3, with a closed, versioned set of selector kinds and no logic in templates.
Prompts are Markdown files; steps, label lists and Workflows are canonical JSON; all four
live in the project content repository.

## Consequences

- A Workflow version stays runnable for good and links only to exact versions.
- Forks change data versions without editing Workflows, and every turn still names every
  version it used.
- Changing a prompt cascades into new step and Workflow versions, which the editor makes in
  one change set.
- A new selector kind needs code and a selector version, not a template trick; the
  rendering of a given selector version never changes.
- One change set can carry a model change with the label list and steps that belong to it.
