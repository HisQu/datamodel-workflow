# ADR-0008: Processes pin their definitions and bind data through typed selectors

- Status: accepted 2026-10-20 by Johannes ([verbatim](../sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim))
- Date: 2026-10-19, revised 2026-10-20
- Deciders: Johannes
- Requirements: FR-WF-1, FR-WF-2, FR-THREAD-2, FR-THREAD-5, FR-VERSION-1, FR-VERSION-4,
  NFR-4, NFR-16. Detail: [workflows.md](../components/workflows.md),
  [processes.md](../components/processes.md). Revised after
  [Johannes's answer of 2026-10-20](../sources/johannes-intent-2026-10-20.md#verbatim):
  skills, tools and tool building are process steps; the whole v1 development workflow,
  as data that can be changed, is the MVP acceptance criterion.

## Context

Everything a team's process consists of is versioned (FR-VERSION-1): prompts, label lists,
steps, Workflows, and now tools, skills and artifacts. Their file formats are stored for
good in project repositories, so their shape is hard to change. Three forces pull apart:

- A Workflow version must say exactly what runs (FAIR, NFR-16).
- A fork must be able to continue the same Workflow "with a newer datamodel, or another
  description of which annotation labels matter" (Johannes, Q-14).
- Johannes wants the process itself to be data the agent can read and change: skills that
  reference and condense artifacts such as the annotation guideline, artifacts built by
  redoable processes "probably even without prompts at all", and tool building as a step
  in which an LLM creates tools or skills. "The system basically selfreferencing makes it
  so much more versatile. But having the clean versioned artifacts in there makes is
  consistant"

## Options

1. **Everything by item ID,** resolved at run time. Flexible, but a Workflow version does
   not fix what it runs.
2. **Everything pinned by version,** data included. Exact, but every new ontology version
   needs a new Workflow version, and a fork with newer data needs an edit.
3. **Definitions pin definitions; data is bound per Thread.** A Workflow pins its steps
   and sub-workflows; a step pins its prompt, its tool and its skills; a skill pins its
   tools. All by `VersionRef`. What a step works on (ontology, corpus, label list,
   artifacts) comes from the Thread's exact bindings through typed selectors, each floating
   ("as of the Thread's content version") or pinned, and every turn records what each
   resolved to.
4. **A template language with logic** (for example Jinja), or tools and skills referenced
   by local names on the host's PC.

## Decision

Option 3, with a closed, versioned set of selector kinds and no logic in templates.

- Three step kinds in one format, `dmw-step/2`: agent, human and tool. A tool step runs one
  pinned tool version on frozen inputs, as a turn of the same runner.
- Tools, skills and artifacts are item kinds in the project content repository, reviewed
  like the ontology. A tool is one script with its interface in a header; a skill is one
  instruction file in the Agent Skills format with its bundled tools and artifacts named
  in its header.
- Workflows (`dmw-workflow/2`) may pin sub-workflows; the runner flattens them at Thread
  start. Each step has a role, `main` or `input`, for the view.
- Prompts and skills are Markdown with a line-based header; steps, Workflows, label lists
  and structured artifacts are canonical JSON; `dmw-step/1` and `dmw-workflow/1` stay
  readable.

## Consequences

- A Workflow version stays runnable for good and links only to exact versions, including
  the code of every tool it runs and the text of every skill it offers.
- Forks change data versions without editing Workflows, and every turn still names every
  version it used.
- Changing a prompt or a tool cascades into new step and Workflow versions, which the
  editor or the agent makes in one change set.
- The agent can read and propose changes to any part of the process through the same
  items and review, so "talk with the LLM about it and make it data" needs no special path.
- A new selector kind needs code and a selector version; a new tool or search does not.
- Where tools run, how skills reach agents and where derived data lives are separate
  decisions: [ADR-0015](0015-tools-run-on-the-hosts-connector.md),
  [ADR-0016](0016-skills-as-versioned-agent-skills.md),
  [ADR-0018](0018-curated-artifacts-and-local-derived-data.md).
