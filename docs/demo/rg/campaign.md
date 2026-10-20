# The RG process campaign: building the v1 workflow inside DMW

Status: brief, 2026-10-20. Run once the RG project's foundation, the binding mechanism and
the vector-search framework are in place.

## Why

Johannes wants the processes built **with the app**, not written as seed files: "using the
app to build the process tools with the workflows and apps feature as a proof that this
concept works". It should carry over v1's intent, not its code, with "better modularity and
organization", and it may improve on v1: "cut down steps that are convoluting it or create
better skills or overall improve the guidance on when to create new ontology modules"
([verbatim](../../sources/johannes-intent-2026-10-20.md#the-process-engineer-and-the-bar-for-the-rg-campaign-same-day-verbatim)).

## Who does what

- **The process engineer** is the in-app agent: Claude Code or Codex through the connector,
  in Threads of the RG project, using the `dmw-authoring` skill and the MCP tools
  (`read_skill`, `validate_definition`, `propose_change_set`). It proposes every new or
  changed item as a change set.
- **The curator** reviews and merges in the web app. For this campaign Claude (the
  orchestrating agent) acts as curator and **audits each change**. Johannes checks the
  result afterwards and can change or correct anything through the same review flow.
- **Framework gaps** found on the way (a missing form, an unclear error, a missing MCP tool)
  are recorded in "Findings" below. Small ones get fixed in code; larger ones go to
  [roadmap-inputs.md](../../roadmap-inputs.md).

## The bar

**Minimum (must be shown):** v1's two-step process works end to end on a few real RG
entries:

1. **Annotate.** The agent marks what each entry is about, using the bound RG label list and
   guideline; a person checks the marks.
2. **Model.** The agent checks whether the core ontology (`core@d9cb1be6`) can say all of
   it, and proposes **a few general classes and properties** that extend the core modules
   where it can't, with the reasons. Equivalent-term candidates from the core ontology and
   the historians' taxonomy (reference only) are shown before review.
3. **Check and review.** Consistency, SHACL (once the RG shapes are merged) and competency
   questions run; the curator audits and merges.

"A few examples" means 3–5 entries from different volumes and petition types, chosen so the
modelling step has something real to add.

**Beyond the minimum, in priority order:**

1. Few-shot examples chosen by similarity (v1 C2) instead of tags.
2. Term matching against the core and the taxonomy before review (v1 D10).
3. The first RG SHACL shapes, drafted from
   [rg-shapes-brief.md](../../research/rg-shapes-brief.md) (core terms only).
4. Better guidance: when to create a new ontology module versus extend an existing one; an
   improved modelling-conventions artifact; skills that replace long prompt text.
5. Simplifications: v1 steps that add little, merged or dropped, each with its reason.
6. Trigger coverage, the guideline-lookup skill, and "Find similar entries".

## Task 0: teach the process engineer to reuse first

Johannes: "when building processes in the DMW itself, it uses and builds on stuff already
there" ([verbatim](../../sources/johannes-intent-2026-10-20.md#reuse-first-when-building-processes-in-dmw-same-day-verbatim)).
The engine gives the agent `find_process_items` and `item_usages`, and reviews show a
"possible duplicate" check (being built). In the app, the process engineer proposes an
improved `dmw-authoring` skill: before creating anything, search for existing steps,
sub-Workflows, tools, skills and artifacts; prefer composing or binding them; extend an item
through a new version or a parameter rather than copy it; reuse pinned HisQu packages in
tools; say in the change set's description what was reused and why anything new was needed.

## First task: make the generic items binding-driven

The engine supports it (commit `ea716599`; [processes.md, Bindings](../../components/processes.md)):
an `item@1` selector reads a project artifact, and `ontology_terms@3` reads its annotation
properties from a `dmw-term-properties/1` artifact. The process engineer proposes, as change
sets in the app:

1. Two new artifacts: **Corpus description** (Markdown: what the documents are, their
   language, how segment paths look) and **Term properties** (roles `trigger`, `example`,
   `note`).
2. The four prompts (annotate, extract, propose model change, draft competency questions):
   a `{corpus}` section, neutral wording instead of "invented register of petitions", no
   literal segment path, and no class list in extract (use `{labels}`).
3. The four matching steps: a `corpus` input (`item@1` → corpus description); neutral
   descriptions.
4. `render-guideline`: `terms` at version 3 with `annotation_properties_from` → term
   properties; drop `trigger_property`; add a `properties` input.
5. `render_annotation_guideline` and `check_trigger_coverage` tools: read the roles from the
   `properties` input (`trigger` is a list); drop the hardcoded IRIs.
6. RG binds its own corpus description and term properties (`trigger` =
   `https://hisqu.de/ontology#stringInRG` and `#stringInRGX`, plus `skos:example`,
   `skos:editorialNote`).

Known framework gap: item IDs are unique per server, so a second project still needs
ID-remapped copies of the generic items (`server/seed/rg/derivation.toml`). Binding a data
item by its *role* in the project would remove the copies; record it as a finding and in the
roadmap.

## Principles (acceptance criteria)

- **Processes are data.** Generic items take everything corpus-specific from bindings. RG
  binds the label list, guideline, corpus description, abbreviation table, embedding
  settings, ontology pin and the taxonomy reference. No RG-specific code in the server,
  connector or web app.
- **Intent, not code.** v1 is evidence of what each step was for
  ([v1-workflow-as-processes.md](../../components/v1-workflow-as-processes.md)); the new
  items are designed for DMW, smaller and composable.
- **Core and provenance first.** New classes and properties extend the core modules; the
  historians' taxonomy is consulted, never carried over.
- **Everything recorded.** Each authoring Thread, its change sets and the runs become saved
  example runs in the RG project (Thread import), so anyone can see how the processes came
  about.
- **Reuse first.** Every new item says what it reuses; a new item that duplicates an existing one is sent back. The "possible duplicate" check runs on every change set.
- **Reusable output.** Merged generic items are exported with `dmw-seed-export` into
  `server/seed/library/`; RG keeps only its bindings.
- **Governed as a data model.** Follows
  [process-governance.md](../../components/process-governance.md) once accepted: its
  conventions (GW-0) from the start, its process shapes and questions as soon as they
  exist.

## Audit checklist for each change set (curator)

- Does it follow the principles above? Any corpus words in a generic item?
- Do the definitions validate, and do the checks pass?
- For ontology changes: is the new class or property general (not tied to one entry)?
  Does it fit the core's existing hierarchy and naming conventions? Is a near-equivalent
  already in the core? Does the historians' taxonomy say something that changes the choice?
  Is each one supported by at least two entries?
- Does it reuse what exists? Is any new item really needed, or would a new version, a parameter or a binding of an existing item do? Does the "possible duplicate" check flag anything?
- Is the change the smallest one that does the job?

## Findings

(Filled in during the campaign.)
