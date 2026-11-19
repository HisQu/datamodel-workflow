# MVP 2 · Authoring processes in the UI

Status: proposed, 2026-10-20 · Part of [MVP 2](scope.md) · Builds on
[processes.md](../components/processes.md) (P-12, P-13, P-14), [workflows.md](../components/workflows.md)
(W-5, W-12) and the existing web app · Mockups: [new step](mockups/new-step.html),
[new artifact](mockups/new-artifact.html), [Workflow editing](mockups/workflow-editor.html)

Today the Workflow view is read-only. Steps, prompts, tools, skills, artifacts and
Workflows are created by the agent (skill `dmw-authoring`, MCP `validate_definition` and
`propose_change_set`) or through the content API. MVP 2 must show three things in the
browser: creating process steps, creating versioned artifacts, and linking Workflows. This
document decides what the demo needs and how it looks.

## Decisions

| ID | Decision |
|---|---|
| AU-1 | Two paths, one result. The agent in a Thread and simple forms both end in a **change set**, reviewed on the existing review page. Nothing in the UI writes to `main`. |
| AU-2 | The **agent path stays first**: it exists and shows "the process is data you can talk about". MVP 2 adds entry points to it from every process item and graph node ("Ask the agent"). |
| AU-3 | **Forms** for three things only: a step, an artifact, and a Workflow's wiring in the graph. They share one draft model, live validation by the server, a definition preview and the change-set picker. |
| AU-4 | The **step form** covers agent, human and tool steps; tools offer only their declared inputs and parameters. |
| AU-5 | **Artifacts** get a form with editors for known schemas (Markdown; table editors for `dmw-term-glossary/1` and `dmw-disclosure-checklist/1`; raw JSON otherwise) and an artifact page that shows versions, who or what made each one, and what reads it. |
| AU-6 | **Graph editing** is an edit mode of the existing React Flow view. It edits the Workflow's steps, roles, start policy, input bindings and exports. It never edits inside a sub-workflow, and never changes the structure kind (sequence only, W-7). |
| AU-7 | A **library** of process items (Workflows, steps, prompts, tools, skills, artifacts) with "New …" buttons replaces the Workflows-only list. |
| AU-8 | The **review page** shows process items readably: field-level diffs for JSON definitions and a small graph diff for Workflows. |
| AU-9 | Two thin **server reads** for the forms: definition validation over HTTP and the step catalogue over HTTP. No new logic: both call module B functions that MCP already uses. |

## AU-1 · One result: a change set

```mermaid
flowchart LR
  subgraph A[Agent path, exists]
    T[Thread: 'Improve this process'<br/>or any Thread with dmw-authoring] --> V1[validate_definition] --> P1[propose_change_set]
  end
  subgraph F[Form path, new]
    FS[Step form] & FA[Artifact form] & FG[Graph edit mode] --> D[Draft in the browser] --> V2[POST definitions/validate] --> P2[Add to change set:<br/>new or own open one]
  end
  P1 & P2 --> CS[(Change set branch)] --> R[Review page:<br/>diff, checks, conflicts, curators] --> M[Merge: new versions]
  M --> RUN[Threads start or fork<br/>on the new Workflow version]
```

- The pin cascade of W-5 holds in both paths: editing a prompt makes a new prompt
  version, a new step version and a new Workflow version, and the form puts all three in
  the same change set. The form says so before saving ("This also creates new versions of
  the step 'Annotate the chapter' and of 2 Workflows that pin it").
- Item tools proposed in a change set never run before merge (P-5). The form marks such a
  tool "runs after review".
- The change-set picker is the one the ontology already uses
  (`features/ontology/proposals/ChangeSetPicker.tsx`); it moves to a shared feature folder
  so process authoring and ontology proposals use the same component.

## AU-2 · The agent path and its entry points

*Entry points superseded by [web-app.md WA-11](../components/web-app.md#wa-11--starting-work-the-thread-view-in-preparation)
(proposed 2026-10-27, F34, F37): every entry point opens the Thread view in preparation; no dialog.*

The agent path needs no server work. Three entry points make it reachable from where
people look at a process:

1. Every process item page and every graph node has **Ask the agent**. It opens the
   project's "Improve this process" Workflow in a new Thread (or the current one, if the
   user is in such a Thread) with the item referenced in the first message: "About the
   step *Annotate the chapter* @ 6685aa…: ".
2. The step form has **Write it with the agent instead**, which carries the draft so far
   into that message.
3. In free conversation, `/dmw-authoring` requests the skill for the next reply (P-9).

The agent reads the items (`read_process_item`), validates (`validate_definition`), and
proposes one change set. The Thread shows the proposal card with a link to the review.

## AU-3 · Forms: shared behaviour

- **Draft in the browser.** A form edits a local draft of one definition, starting from
  "new" or from the version the user looked at. Nothing is saved until "Add to change
  set". Closing asks before dropping changes.
- **Live validation.** On change (debounced, 400 ms) the draft goes to
  `POST /api/projects/{id}/content/definitions/validate` with `{kind, content}`. Problems
  come back as `{path, message}` (W-12's `definition_invalid` details) and appear next to
  the field with that path, and on the graph node it belongs to.
- **What the form offers comes from the server.** Selector kinds and their parameters,
  value kinds, compaction methods, DMW tool names and built-in tools come from
  `GET /api/projects/{id}/content/step-catalogue`; reviewed tools and their declared
  interfaces, skills, prompts, label lists and artifacts come from the process items
  reads the Workflow view already uses. No list is hardcoded in the frontend (NFR-13).
- **Definition preview.** A side panel shows the canonical stored file the draft will
  become (JSON for steps and Workflows, the header-and-body file for prompts and artifacts),
  and its diff to the base version. People see that a step is data.
- **Add to change set.** Title prefilled ("Add step: Find candidate passages"); target a
  new change set or one of the user's open ones. Several drafts can go into one change set
  in a row, which is how a step, its prompt and the Workflow that uses it are reviewed
  together.

## AU-4 · The step form

One form, three kinds ([mockup](mockups/new-step.html)). Common fields: name, description.

| Kind | Fields |
|---|---|
| **Tool** | Tool: picker over reviewed tools and built-ins, with the tool's description and interface; tools only proposed in an open change set are listed as "runs after review". **Inputs**: one row per input the tool declares, each wired either to a selector (kind, version and parameters, from the catalogue; the value kind must fit what the input accepts) or to an input slot that a Workflow binds. **Parameters**: a control per declared parameter (boolean, integer with range, number, string with pattern, enum), the tool's default shown. **Propose** (optional): which `item` output to propose, as a new or an existing artifact, with a title. **Limits**: optional, below the tool's own. |
| **Agent** | **Prompt**: pick an existing prompt version or write a new one in a Markdown editor. Placeholders found in the text (`{name}`) appear as rows, each wired to a selector or an input slot (exactly one source per placeholder, W-2, W-4). **Tools**: DMW tools as checkboxes, item tools from reviewed tools. **Skills**: pick skills, each `offered` or `requested`. **Output**: text, annotations (which placeholder holds the label list; destination content change set or knowledge data) or change set (which item kinds). **Session**: thread or isolated. **Requirements**: capabilities from the discovered vocabulary. **Compaction** and **limits**. |
| **Human** | **Instructions** (Markdown); **inputs** shown to the participant; **response**: text, choice (options) or review of an input (comment optional or required). |

A Workflow's own fields per step (`start`, `role`, input bindings) are not part of the
step; they are set where the step is placed, in the graph (AU-6).

## AU-5 · The artifact form and the artifact page

[Mockup](mockups/new-artifact.html).

**Form:** name; media type (Markdown or JSON); schema (a known name or a new one matching
the pattern); content editor by schema:

| Schema | Editor |
|---|---|
| `markdown` | Markdown editor with preview |
| `dmw-term-glossary/1` | table: key, label (from the project's label list), German terms, English terms, note; import from CSV |
| `dmw-disclosure-checklist/1` | table: ID, requirement, reference, part type, labels, XBRL concept |
| any other | JSON editor with syntax check |

Table editors write canonical JSON; their row checks (unique keys, labels that exist in the
label list) are frontend validation of the schema, shown as hints; the server checks the
artifact format itself. `derived_from` is empty for hand-made artifacts and set by the
server for artifacts proposed by a step (P-7).

**Artifact page** (after merge): the current version and a list of versions, each with its
diff; **Made by**: a person in a change set, or a Workflow version and the Thread entry
that proposed it (origin, R-8), with a link; **Derived from**: the exact versions it was
made from (for example the guideline's label list and content version), so an outdated
artifact is visible; **Read by**: the steps whose selectors name it and the skills that
bundle it (from the conflict check's item-usage scan, as `find_term_usage` does for
terms); **Ask the agent** and **Edit** (a new draft of the next version).

**Tool page** (19 Nov, [intent map](../intent-map.md) IM-WORKFLOW-LISTS, "A tool is a
script one can read and edit as code"): the description; **What it takes** (inputs with what
they accept and whether required, settings with type, range and default), **What it
gives**, **Limits** and, for Python, **Packages it uses** (the item body's `environment`,
which the server reads from the code's PEP 723 block); the **Code** in the shared code
view, in the tool's language, without wrapping; the **Stored file** behind a closed fold,
with its download. No stored JSON. The Run's "Code" fold shows the same view. Who uses
the tool follows in its own package ("Who uses this item").

## AU-6 · Editing a Workflow in the graph

[Mockup](mockups/workflow-editor.html). The Workflow page gets **Edit** next to "Show the
definition". Edit mode keeps the layout rules of P-14 (main row, inputs above, dashed data
edges) and adds:

| Action | Effect on the draft |
|---|---|
| Drag a step or a Workflow from the **palette** onto the main row or the input lane | adds a `WorkflowStep` with a new key, role `main` or `input`; a Workflow becomes a sub-workflow (pinned) |
| **New step…** in the palette | opens the step form in a drawer; the new step goes into the same change set |
| Drag from an **output port** (a step's parts, a sub-workflow's exports) to an **input port** (a step's input slots) | adds an input binding; refused with a reason if the kinds do not fit or the source is not earlier |
| Drag a main step along the row | reorders; bindings that would point forward are flagged |
| Node menu: start `automatic` or `on request`; role; remove; **Edit step…**; **Ask the agent** | edits the `WorkflowStep`, or opens the step form for a new step version |
| Drop an **artifact** on a step's input that accepts `item` | edits that step's selector: a new step version, said on the node ("step changes: new version") |
| **Exports** panel | names exported parts (`{name: {from_step, part}}`), so other Workflows can use this one as a sub-workflow |

- **Pure model.** A reducer `workflowDraft(definition, action) → definition` (plain
  TypeScript, tested), next to the existing `workflowGraph`. React Flow only renders and
  reports gestures. Port compatibility uses the value kinds from the catalogue.
- **Sub-workflows** show their exports as output ports and expand read-only in place, as
  today. Editing inside one opens that Workflow's own page.
- **Validation** marks nodes with problems; the toolbar shows the count and "Add to
  change set" stays possible (a change set may be work in progress), but the review shows
  the problems.
- **Linking Workflows** therefore means: a sub-workflow node, a binding from its export to
  a later step, and artifact sources whose producing Workflow opens from the node. That is
  all MVP 2 shows; no new format.

## AU-7 · The library

*Superseded by F36 (27 Oct): the Library overview goes; steps and resources are reached from
within the Workflows, and "New …" opens the Thread view
([ADR-0031](../adr/0031-work-happens-in-threads.md) D3, proposed).*

The Workflows sidebar becomes a library with tabs: Workflows, Steps, Prompts, Tools,
Skills, Artifacts. Each tab lists the items at the project's `main` and in the user's
open change sets (marked "proposed"), with search. "New …" opens the matching form;
"New tool" and "New skill" open the agent path, because tool code and skill instructions
are written and reviewed as text (no code editor in the UI in MVP 2). Each item opens its
item page (the existing generic `ItemPage`, extended with versions, made by, read by,
Edit, Ask the agent).

## AU-8 · Review of process changes

The review page already lists process items in a change set. MVP 2 adds readable diffs:

- JSON definitions (steps, Workflows, label lists, JSON artifacts): a field-level diff,
  `path: old → new`, with pinned references shown by item name and short version.
- Workflows: a small graph diff above the field diff: added nodes and edges in green,
  removed in red, changed nodes outlined.
- Prompts, skills, tools, Markdown artifacts: the existing line diff.

## AU-9 · Server needs

| Endpoint | Calls | Notes |
|---|---|---|
| `POST /api/projects/{id}/content/definitions/validate` | `process_items.validate_definition(kind, content)` | same problems as the MCP tool; read-only; project read permission |
| `GET /api/projects/{id}/content/step-catalogue` | the `StepCatalogue` port | selector kinds and versions with parameter schemas, value kinds, compaction methods, DMW tool names, built-in tools; cacheable by server version |
| (exists) `POST /api/projects/{id}/content/change-sets`, `POST /api/content/change-sets/{id}/commits` | | item edits of any project kind |

Both new endpoints are thin and owned by module B's API layer; the MCP tool and the HTTP
route share the function.

## What MVP 2 leaves out

- Editing tool code or skill bodies in the browser (the agent or a file upload does it).
- Trial runs of unreviewed tools (Q-82, with the WASM runtime).
- Non-sequence Workflow structures; branching and loops.
- Editing selectors other than artifacts by drag and drop (the step form does it).
- "Use in my project" copying of Workflows between projects (W-12's library copy): MVP 2
  loads reused MVP 1 items through the seed ([build plan](build-plan.md)); the copy with
  re-pointing of label lists and artifacts follows.
