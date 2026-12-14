<!-- dmw-skill/1 -->
<!-- item_id: 01a15d32-8daa-72ad-b0a3-c7717ff9573a -->
<!-- name: workflow-authoring -->
<!-- description: Create a Workflow or derive a variant of one that shares the unchanged steps, and propose it with all its pins as one change set. -->
<!-- file: references/process-formats.md = artifact 01a15806-d722-75c5-a78e-28c59ae9f530@a694045a7eb28b22280efad2b80ffa8b2b6342ad -->
<!-- file: references/process-modelling-conventions.md = artifact 01a158a5-a008-7435-93ec-bfd724a218dd@b959421064074fe0cb5f837f2d81dd0c18405a7b -->

# Workflow authoring

Use this skill when someone wants a new Workflow, or a variant of an existing one: "the same as modelling, but propose no new terms", "a batch version of this", "split this into reusable parts". A variant shares what stays the same and differs only where it must, so a fix in a shared part reaches every variant and a reviewer sees the difference at a glance.

Read the Workflow and Step sections of `references/process-formats.md` and the sections "Step, parameter or binding", "Sub-Workflow", "Granularity" and "Versions and lifecycle" of `references/process-modelling-conventions.md` first.

## Tools

| Tool | Use it to |
|---|---|
| `find_process_items` | find Workflows, sub-Workflows and steps by purpose (`kinds: ["workflow", "step"]`) |
| `read_process_item` | read a Workflow and its steps exactly as stored |
| `read_process_graph` | see a Workflow's steps, bindings and roles as triples (`about` its item ID) |
| `item_usages` | list every Workflow that pins a step or sub-Workflow you change |
| `describe_corpus` | learn what the corpus holds: documents, segments by type, metadata keys |
| `search_corpus`, `read_source_text` | see the documents the Workflow will work on |
| `validate_definition` | check every new and changed item before proposing |
| `propose_change_set` | propose everything together; add commits to it on review |

## Steps

1. **State the purpose** of the Workflow and its result, one sentence each. For a variant, also name the Workflow it varies and the difference in one sentence. If either is unclear, ask one question and stop.
2. **Search and read.** Search this project's and its libraries' Workflows, steps, prompts, tools and label lists for the purpose, and read the closest Workflow whole, with its steps. Read the process graph about it to see which roles its steps read. Look at the material the Workflow will work on (`describe_corpus`, then `search_corpus` and `read_source_text`) so its steps fit it. Prefer the closest Workflow as the original of a variant, even for a request that says "new"; write one from nothing only when none comes close, and say why.
3. **Choose the cheapest variation** that gives the difference:
   1. other data only: no new Workflow; say which role to bind to which item, and stop;
   2. a behaviour option of one step: a parameter, in a new version of that step;
   3. one step differs: a new Workflow that pins every other step unchanged and the different step;
   4. several steps in a row are shared by both: make them a sub-Workflow, pinned by a new version of the original and by the variant. Do this only when both use it now.
4. **Map the steps.** List each step use of the original as same, changed, dropped or added, with a reason for each that is not "same". Same steps keep their exact pins and input bindings.
5. **Write the Workflow:** step keys in `snake_case`; a sentence-case name of at most 60 characters; a one-sentence description of at most 200 characters; each input binding from an earlier step's part of a kind the slot accepts; `start: "on_request"` for agent steps unless the requester asked for automatic starts, because automatic steps may spend money unasked; the `exports` its result needs. The document it works on is the Run's subject, which a step reads through a `subject_text` placeholder; a `declared_inputs` entry is for each further value a person gives at the start. For a variant, the description names the Workflow it derives from by name. Every role a step reads needs an item in this project: where the process graph shows a role this project binds to nothing, such as its label list, its guidance or its corpus description, choose or create the item and add its binding to the project's bindings in the same change set.
6. **Follow the pins.** For every item you change, call `item_usages` on its bare ID and add new versions of the Workflows that pin it to the same change set, up to the top. For an item of a pinned library, one `derive` edit within the Workflow the request is about does this (the dmw-authoring skill, step 5).
7. **Validate** every new and changed item; fix the problems and validate again, until every required input is filled and the Workflow runs from its start to its end.
8. **Propose one change set.** Give the change set a title that names the Workflow. Read the process check findings in the result and fix them in a commit to the same change set.
9. **Retire what it replaces.** A Workflow of this project that the new one replaces is retired in the same change set ("Versions and lifecycle" in the conventions), so whoever merges sees both. A library Workflow the project derived is replaced by the copy; it is not retired.
10. **Answer**, as the change set's record, since this turn is its origin: the purpose, the original's name and item ID, the step map from step 4, what is reused and shared, what is retired, what to check before merging, and that the person who asked can merge it alone; it runs only after the merge, in a new Thread or a fork.

## Worked example: a nested Workflow

"Annotate the entry" is a Workflow of its own and the first part of both "Annotation mode: annotate the entry" and "Modelling mode: annotate and model" (step 3, case 4). It holds the step `intent`, then "Select similar examples", itself a sub-Workflow, then the steps `annotate` and `check_annotations`, with the same pins and bindings the modes had for them. It exports what later steps read:

```json
"exports": {
  "annotations": {"from_step": "annotate", "part": "result"},
  "check": {"from_step": "check_annotations", "part": "report"},
  "intent": {"from_step": "intent", "part": "comment"}
}
```

Each mode replaces those steps with one use, `{"key": "annotation", "role": "main", "workflow": "<item id>@<version>"}`. Its later steps bind the exports like parts: `{"from_step": "annotation", "part": "annotations"}`. Use `role: "main"` for a sub-Workflow whose steps are the pipeline's, and `"input"` for one that only prepares an input, as "Select similar examples" is here.

A run flattens the tree, so the inner keys become `annotation.annotate` and `annotation.examples.<its step>`. The Workflow view numbers them within their part: `1` Annotate the entry, `1.1` its intent step, `1.2` Select similar examples, `1.2.1` its first step, `1.3`, `1.4`, then `2`. A review later in the mode reads the part's exports like any step's outputs. Keys change with the nesting, so a fork of an earlier Run onto the new version keeps none of its steps; say so in the change set's record.

## Limits today

- A Workflow, and a step, records the exact version it was derived from in `derived_from`; the step map is still the link reviewers and later agents read, so write it.
- A Workflow cannot yet be typed with a term from the project's vocabulary. Say in the description which kind of Workflow it is, in the project's words.

## Rules

- Never copy one of this project's steps to change it slightly. A changed step is a new version of it, or a parameter. A library step is changed by deriving it, which makes the project's copy.
- A variant that differs only in data is a binding, not a Workflow.
- Keep unrelated keys, start modes, wording and interfaces as they are.
- One step is one turn with one output a person could check.
