<!-- dmw-artifact/1 -->
<!-- item_id: 01a158a5-a008-7435-93ec-bfd724a218dd -->
<!-- name: Process modelling conventions -->
<!-- description: How to build process items in DMW: reuse first, bind data by role, and choose between a step, a parameter, a skill and an artifact. -->
<!-- media_type: text/markdown -->
<!-- schema: markdown -->

# Process modelling conventions

Use these conventions to reuse and change process items so each turn produces a result a person can check.

## Reuse first

Before creating anything, search with `find_process_items` for existing steps, sub-Workflows, tools, skills and artifacts by purpose and interface. Read promising matches with `read_process_item`. Before changing an item, call `item_usages` with its bare ID to identify every consumer, its version, target version and binding or pin.

Prefer, in order: use an item unchanged; bind it to different data; add a parameter or new version for the same purpose; create an item only for an unmet purpose. Never copy an item to change it slightly. Every change set description names what was reused and why anything new was needed.

For a review's **possible duplicate** finding, compare the suggested match's purpose, inputs, outputs and consumers. Reuse or extend it if it fits; otherwise explain the distinct need before merge. Similar names alone do not decide duplication.

## Step, parameter or binding

Use a binding when data changes, a parameter for a stable behaviour option, and a new step when the action or checkable output changes. For example, bind another label list to a checking step; parameterise its fixed example limit; add a human step to approve its report.

Generic items read context-specific data only through selectors and bindings, never through names or IDs embedded in prompts or code. Parameters hold only values that are the same for every context; varying data arrives through inputs and bindings. Each prompt placeholder has exactly one source. Put labels in label lists.

A library candidate must run unchanged with another project's role bindings. Keep project names, ontology conventions, namespaces, source paths and corpus artifacts in project data. Historical implementation references belong in provenance metadata, not operational instructions. Validate the complete pinned closure before promotion. A green model check is not evidence that process checks ran.

## Sub-Workflow

Make a sub-Workflow for a reused, coherent sequence with clear inputs and exported outputs. For example, “Prepare the text” normalises text and exports the result to several Workflows. Pin that sub-Workflow rather than copying its steps.

## Skill or prompt

A prompt states a task using supplied inputs; it contains no conditions or loops. Text repeated in two prompts becomes a skill for shared instructions or an artifact for shared reference material. For example, extract lookup instructions into a skill and a style guide into a bundled artifact.

## Artifact, tool or agent step

Use an artifact for reference material, a tool for deterministic computation, and an agent step for interpretation or judgement. For example, store a glossary as an artifact, count missing entries with a tool, and ask an agent to explain ambiguous wording.

Tools reuse pinned HisQu packages, including Embedding and the other packages, rather than reimplementing them. Check package and runtime interfaces first. If the runtime cannot load a required package, report that gap instead of writing a local imitation.

## Granularity

One step is one turn with one output a person could check. For example, “Draft the summary” produces a summary; “Review the summary” is a separate turn. Split independently reviewable results into separate steps.

## Names and descriptions

Generic items carry no project, corpus or version words in their names, descriptions or text.

Workflow and step names are sentence-case verb phrases of at most 60 characters: “Check the references”. Tool names and Workflow keys use `snake_case`: `check_references`, `review_summary`. Skill names follow Agent Skills: 1–64 lowercase letters or digits separated by single hyphens, with no leading or trailing hyphen: `reference-checking`.

Give each item a one-sentence description of at most 200 characters saying what it does and what for: “Check the references against the glossary to flag missing entries for review.” Put the one-sentence description in the item's description field or supported description header. Payload prose and opening sentences do not become process metadata. Validate definitions before proposing. Run the bound library's process checks on the proposed head and again after the final revision.

## Versions and lifecycle

Keep an item's purpose stable. Extend it with a new version for that purpose; deprecate it with a named replacement when superseded. Never edit it into a different purpose. For example, deprecate “Check the references” with replacement “Resolve the references” rather than changing the old item's meaning.

Retire what a change replaces, in the change set that brings its replacement, so whoever merges sees both. An active item goes to deprecated first: one commit sets `lifecycle` to `{"state": "deprecated", "reason": "…", "replaced_by": "<the new item's ID>"}`, and a second commit to the same change set sets `"state": "retired"`. A retired item starts no new work, and neither does a Workflow that still pins it, whichever version it pins; Runs already going finish on their pinned versions. So first move what still uses it (`item_usages`) to the replacement, in the same change set. A project does not retire a library item; it derives its own copy instead (the dmw-authoring skill, step 5).

Follow changed definition pins up through steps and parent Workflows in the same change set. Floating data selectors and bundled artifact references resolve at each Thread's bound content version; data changes alone need no new consumer definition.

Preserve unrelated keys, start modes, wording and interfaces. List only needed tools and skills; widen tools or proposal kinds only when requested. Validate each changed item and fix problems before proposing one change set. Changes and new tools run only after a person merges them, in a new Thread or a fork.

For ontology module boundaries and naming, see the project's ontology modelling conventions (the artifact the ontology-lookup skill bundles).
