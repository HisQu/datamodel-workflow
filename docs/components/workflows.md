# C-B2 · Steps and Workflows

Status: draft for M3 · Owner: module B (`dmw.content`) · Container: DMW server ·
Language: Python 3.13

The part of project content (module B, [content.md](content.md)) that stores prompts,
label lists, steps and Workflows as versioned items. How a step runs is module C's
([threads.md](threads.md)); this document fixes what a step *is*.

## Responsibility

Store every prompt, label list, step and Workflow as an immutable versioned item, so that
a Workflow version names exactly what runs and a Thread can record exactly what it used.

## Satisfies

FR-WF-1 (one generic step), FR-WF-2 (saved, versioned Workflows; a library), FR-WF-3
(save as Workflow: format and link; built in M5), FR-WF-4 (definitions never force a
path), FR-WF-5 (one runner: human steps are steps), FR-MODEL-7 (label lists as items;
annotation as a step configuration), FR-CONN-6 (required capabilities), FR-VERSION-1;
NFR-4, NFR-13, NFR-16 for its part.

## Owns

- The item kinds `prompt`, `label_list`, `step` and `workflow`, their on-disk formats
  `dmw-prompt/1`, `dmw-label-list/1`, `dmw-step/1`, `dmw-workflow/1`, and their validation.
- The *declaration* schemas of selectors, inputs, outputs, tool lists, compaction and
  required capabilities. Their *meaning at run time* (resolution, rendering, compaction)
  is module C's ([threads.md T-4](threads.md#t-4--turns-and-frozen-input)).

Not owned: which tools exist (the MCP endpoint, through the step catalogue port), how a
model's capabilities are known (module C's connector hub), review decisions (M5).

## Decisions

### W-1 · Four new item kinds in the project content repository

They join the kinds of content D-8 in the same repository, so one commit is one combined
version of model *and* process (D-11), and one change set can carry an ontology change
with the label list and step that belong to it (FR-VERSION-4).

```
prompts/<shard>/<item id>.md            dmw-prompt/1
label-lists/<shard>/<item id>.json      dmw-label-list/1
steps/<shard>/<item id>.json            dmw-step/1
workflows/<shard>/<item id>.json        dmw-workflow/1
```

| Kind | Content | Display name |
|---|---|---|
| `prompt` | a prompt template: text with `{placeholders}` | `name` |
| `label_list` | annotation labels with descriptions, guidelines, examples and linked ontology terms | `name` |
| `step` | one generic step: an agent step or a human step (W-3, W-11) | `name` |
| `workflow` | an ordered structure of steps with their input wiring (W-7) | `name` |

The kind names are the curator scopes module A stores ([accounts.md](accounts.md#concepts)),
so "who curates Workflow X" works without new concepts (FR-ACCESS-3). JSON files follow
content D-4 (canonical JSON). Edits use the existing `ItemEdit`s with four new content
types: `PromptContent`, `LabelListContent`, `StepContent`, `WorkflowContent`.

### W-2 · Prompts are Markdown files with a fixed header

A prompt is read and diffed by people, also on a mirror with plain Git tools
(FR-VERSION-2, FR-VERSION-8). JSON would put the whole prompt on one line.

```markdown
<!-- dmw-prompt/1 -->
<!-- item_id: 0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a -->
<!-- name: Annotate entities -->

You annotate one document of a fictional corpus.

Labels you may use:
{labels}

The document, one segment per line:
{document}

Submit every annotation with the tool submit_annotations.
```

- **Header:** exactly three comment lines (format, item ID, name), then one empty line.
  The name may not contain `-->` or a line break. Resolution checks the item ID (D-2).
- **Body:** everything after the empty line, stored byte for byte, like document text
  (D-4). No normalisation.
- **Placeholders:** `{name}` where `name` is `[a-z][a-z0-9_]{0,62}`. Any other brace is
  literal text, so JSON examples such as `{"label": "person"}` need no escaping. `{{`
  writes a literal `{` where a placeholder would otherwise be read (`{{labels}}` is the
  text `{labels}`).
- **No logic.** No loops, conditions or expressions. Everything that varies comes from
  selectors and inputs (W-4, W-5), which are typed and validated. A template language
  with code would make a prompt's effect depend on more than its bytes.

v1 kept prompt sets as YAML in Git with defaults never overridden (V1-D14/D15,
[v1 digest](../carry-over/v1-requirements-digest.md)); this keeps the "prompts are
versioned data" part and drops the format.

### W-3 · One generic step; agent and human are its two kinds

`dmw-step/1` is one JSON format with a `kind` discriminator. There is no step-kind
registry in code (V1-K4 needed one because v1 had fifteen step kinds; here NER-like and
OPA-like work are configurations, W-8). An agent step:

| Field | Type | Meaning |
|---|---|---|
| `format`, `item_id`, `name`, `description` | | as for every item |
| `kind` | `"agent"` | |
| `prompt` | `VersionRef` of a `prompt` item | pinned (W-5) |
| `placeholders` | map placeholder name → `PlaceholderSource` | one entry per placeholder in the prompt, no more, no fewer |
| `inputs` | map slot name → `InputSlot` | typed inputs the Workflow or the user binds (W-4) |
| `tools` | `ToolPermissions` | DMW tools, skill servers, agent skills the step may use |
| `output` | `OutputContract` | what the step produces (W-6) |
| `session` | `SessionPolicy` | `{"mode": "thread"}` continues the Thread's agent session; `{"mode": "isolated"}` runs in a fresh session that sees only this step's input |
| `context_compaction` | `CompactionMethod` | how the rendered input is fitted to its budget (W-9) |
| `required_capabilities` | `RequiredCapabilities` | what a model must be able to do (W-10) |
| `limits` | `StepLimits` or `null` | `timeout_seconds`, `maximum_tool_rounds`; `null` uses `[threads]` defaults |

`isolated` is what batch extraction wants: the input is exactly the rendered prompt, so
the call depends on recorded versions only. `thread` is what modelling talk wants: the
agent remembers the conversation.

### W-4 · Placeholders are filled by selectors or by inputs

A `PlaceholderSource` is one of:

- `{"source": "selector", "selector": Selector}`: data read from exact content versions.
- `{"source": "input", "input": "<slot name>"}`: the output of an earlier step or a human
  answer, wired by the Workflow (W-7) or, for an ad-hoc step, by the user.

An `InputSlot` is `{"accepts": [PartKind, ...], "required": bool}`. `PartKind` is one of
`text`, `choice`, `annotations`, `change_set` (W-6). Any output part of a kind a slot
accepts can feed it (v1 V1-K6).

**Selectors** are a closed, typed set. Each has a `kind` and a `version`: the version
names the rendering code, so the same selector version over the same content versions
always gives the same text (NFR-4). New kinds and versions are added in code; old
versions stay.

| `kind` | Reads | Parameters | Renders as |
|---|---|---|---|
| `subject_text` | the Thread's subject document or segment, at its exact version | `scope`: `document` or `{segment_type}`; `render`: `plain` or `numbered_segments` | the text; `numbered_segments` prefixes each leaf segment with its segment path (`[subentry.2] …`), so the agent can cite segments |
| `label_list` | one label list | `label_list`: `ItemSelector`; `include_guidelines`, `include_examples`: `all`, `matching_subject` or `none` | one block per label: key, name, description, guidelines, examples |
| `ontology_terms` | terms of the model version | `term_kinds` (`class`, `object_property`, `datatype_property`, `annotation_property`, `individual`), `modules`: list of `ItemSelector` (empty: all), `filter`: `all` or `labels_matching_subject`, `render`: `term_cards` or `turtle` | one card per term (IRI, labels, definition, parents, domain and range), or a Turtle slice |
| `competency_questions` | competency questions of the model version | `tags` (empty: all), `include_sparql` | a numbered list |

`ItemSelector` names a content item in one of two explicit ways:

- `{"item": "<item id>"}`: **floating**. Resolved at the Thread's bound content version
  when the step is prepared ([threads.md T-4](threads.md#t-4--turns-and-frozen-input)).
- `{"version": "<item id>@<blob id>"}`: **pinned** to one version.

`matching_subject` and `labels_matching_subject` keep only examples or terms whose text
occurs in the subject (case-insensitive). They are the deterministic form of v1 NER's
per-entry guideline filter (`legacy/pipelines/NER/src/ner/scripts/prompt_creation.py`,
`filter_and_simplify_guidelines`).

### W-5 · Definitions pin definitions; data is bound at run time

- A Workflow names its steps, and a step names its prompt, by `VersionRef`, never by item
  ID alone. A Workflow version therefore fixes every step and prompt it runs, and stays
  runnable forever (FR-WF-2), and following any of its links gives the exact version
  (NFR-16).
- What a step works *on* (the ontology, the corpus, a label list) is data. It is chosen
  per Thread as exact versions (the Thread's **bindings**: a content version, a corpus
  version, a subject) and reaches the prompt through selectors. A floating selector says
  "this label list as of the Thread's content version". It is a declared parameter, not a
  link; the turn records the version it resolved to.
- So a fork can continue the same Workflow version on a newer ontology or label list
  (Johannes's fork examples, Q-14) without editing the Workflow, and every turn still
  names every exact version it used (FR-THREAD-5).
- Changing a prompt makes a new prompt version, then a new step version, then a new
  Workflow version. The editor makes the three edits in one change set, so they are
  reviewed together (FR-VERSION-4).

```mermaid
flowchart LR
  WF[workflow @ blob] -->|pins| S1[step annotate @ blob]
  WF -->|pins| S2[step feedback @ blob]
  WF -->|pins| S3[step propose @ blob]
  S1 -->|pins| P1[prompt @ blob]
  S3 -->|pins| P3[prompt @ blob]
  S1 -.->|selector, floating| LL[label list]
  S3 -.->|selector| ON[ontology terms]
  B[(Thread bindings:<br/>content version, corpus version, subject)] -.->|resolve at preparation| LL & ON
```

### W-6 · Outputs have named parts of typed kinds

Every step output has named **parts**; later steps bind to a part (W-7).

| Step kind | Part | Part kind | Comes from |
|---|---|---|---|
| agent | `answer` | `text` | always: the agent's final message |
| agent | `result` | the `OutputContract`'s kind | only if the contract declares one |
| human | `comment` | `text` | the participant's comment, if any |
| human | `choice` | `choice` | for `choice` responses |
| human | `result` | as the reviewed input | for `review_output` responses: the edited or confirmed result |

`OutputContract` of an agent step:

- `{"kind": "text"}`: only the answer.
- `{"kind": "annotations", "label_list_placeholder": "<name>", "required": bool}`: the
  agent submits annotations with the `submit_annotations` tool, anchored to the subject
  document and checked against the label list that placeholder resolved to
  ([mcp-endpoint.md](mcp-endpoint.md#tools)).
- `{"kind": "change_set", "allowed_item_kinds": [...], "required": bool}`: the agent
  proposes a change set with `propose_change_set`; the result is that change set at its
  head.

Structured results come in through tools, not by parsing the final text, because a tool
call is validated while the turn runs and the agent can correct a rejected one in the
same paid turn. `required: true` means a turn that ends without a valid submission
leaves the step `failed` with reason `output_missing`; nothing reruns by itself.

**Annotations** are stored as `{document: VersionRef, label_list: VersionRef, annotations:
[{segment: SegmentRef, start, end, quote, label, note}]}`. The agent sends a quote and an
occurrence number, never offsets: models count characters badly. The server finds the
span and stores half-open code-point offsets into the document text, like segments
(content D-4). Turning accepted annotations into curated, versioned data is review
(M5) and open in Q-43.

### W-7 · A Workflow is a sequence now, with room for graphs

`dmw-workflow/1`:

| Field | Type | Meaning |
|---|---|---|
| `format`, `item_id`, `name`, `description` | | |
| `structure` | `{"kind": "sequence"}` | the only structure in the MVP |
| `steps` | list of `WorkflowStep` | in order |
| `derived_from` | `ThreadEntryRef` or `null` | set by "save as Workflow" (W-12) |

`WorkflowStep`:

| Field | Type | Meaning |
|---|---|---|
| `key` | `[a-z][a-z0-9_]{0,62}`, unique in the Workflow | the step's name in this Workflow; Thread entries carry it |
| `step` | `VersionRef` of a `step` | pinned |
| `start` | `automatic` or `on_request` | `automatic`: the runner starts it as soon as the previous step is done; `on_request`: it waits until a participant starts it. Required, no default (NFR-13): whether a step may spend money unasked is the author's explicit choice. |
| `input_bindings` | map slot → `{"from_step": key, "part": part name}` | wires the step's inputs to earlier steps' output parts |

- Validation on save: keys unique; every `from_step` names an *earlier* key; the bound
  part's kind is accepted by the slot; every required slot is bound.
- Data edges for a graph view (FR-UI-4, V1-S14) are derived from `input_bindings`; the
  order is the sequence.
- **Room for graphs:** a later `structure` kind `graph` adds explicit edges and branch
  conditions; the runner chooses its decision function by structure kind
  ([threads.md T-7](threads.md#t-7--the-runner-is-a-pure-decision-over-the-log)).
  Nothing in the step format changes.
- A Workflow never locks a Thread (FR-WF-4): participants can always talk, run any step
  ad hoc, skip, rerun or leave the path ([threads.md T-7](threads.md#t-7--the-runner-is-a-pure-decision-over-the-log)).

### W-8 · NER-like annotation and OPA-like proposal are two configurations

FR-WF-1's acceptance criterion. Both use the format above and no step-specific code.

Annotation (v1 NER, `legacy/pipelines/NER`):

```json
{
  "format": "dmw-step/1", "item_id": "0192f0c1-…", "kind": "agent",
  "name": "Annotate entities",
  "description": "Mark the entities of one document with labels from the label list.",
  "prompt": "0192f0c2-…@5b1f…",
  "placeholders": {
    "document": {"source": "selector", "selector": {"kind": "subject_text", "version": 1,
      "scope": "document", "render": "numbered_segments"}},
    "labels": {"source": "selector", "selector": {"kind": "label_list", "version": 1,
      "label_list": {"item": "0192f0c3-…"}, "include_guidelines": true,
      "include_examples": "matching_subject"}}
  },
  "inputs": {},
  "tools": {"dmw": ["read_source_text", "search_ontology_terms", "submit_annotations"],
            "skill_servers": [], "agent_skills": []},
  "output": {"kind": "annotations", "label_list_placeholder": "labels", "required": true},
  "session": {"mode": "isolated"},
  "context_compaction": {"method": "fit_to_budget", "version": 1,
    "parameters": {"maximum_input_tokens": 24000, "reduce_in_order": ["labels"]}},
  "required_capabilities": {"text": true, "tools": true, "reasoning": false,
    "skills": false, "image_input": false, "minimum_context_tokens": 32000},
  "limits": null
}
```

Proposal (v1 OPA, `legacy/pipelines/OPA`):

```json
{
  "format": "dmw-step/1", "item_id": "0192f0c4-…", "kind": "agent",
  "name": "Propose classes",
  "description": "Propose ontology changes that cover the reviewed annotations.",
  "prompt": "0192f0c5-…@9e02…",
  "placeholders": {
    "annotations": {"source": "input", "input": "annotations"},
    "feedback": {"source": "input", "input": "feedback"},
    "ontology": {"source": "selector", "selector": {"kind": "ontology_terms", "version": 1,
      "term_kinds": ["class", "object_property", "datatype_property"], "modules": [],
      "filter": "all", "render": "term_cards"}},
    "questions": {"source": "selector", "selector": {"kind": "competency_questions",
      "version": 1, "tags": [], "include_sparql": false}}
  },
  "inputs": {"annotations": {"accepts": ["annotations"], "required": true},
             "feedback": {"accepts": ["text"], "required": false}},
  "tools": {"dmw": ["search_ontology_terms", "read_ontology_slice", "read_competency_questions",
                    "propose_change_set", "run_checks"],
            "skill_servers": [], "agent_skills": []},
  "output": {"kind": "change_set", "allowed_item_kinds": ["ontology_module", "shapes",
             "competency_question", "label_list"], "required": true},
  "session": {"mode": "thread"},
  "context_compaction": {"method": "fit_to_budget", "version": 1,
    "parameters": {"maximum_input_tokens": 60000, "reduce_in_order": ["questions", "ontology"]}},
  "required_capabilities": {"text": true, "tools": true, "reasoning": true,
    "skills": false, "image_input": false, "minimum_context_tokens": 128000},
  "limits": null
}
```

A human feedback step between them, and the Workflow that wires the three:

```json
{"format": "dmw-step/1", "item_id": "0192f0c6-…", "kind": "human",
 "name": "Review annotations", "description": "A participant checks the annotations.",
 "instructions": "Check the annotations. Correct them, or confirm them, and add a comment.",
 "inputs": {"annotations": {"accepts": ["annotations"], "required": true}},
 "response": {"kind": "review_output", "input": "annotations", "comment": "optional"}}
```

```json
{"format": "dmw-workflow/1", "item_id": "0192f0c7-…", "name": "Annotate and model",
 "description": "Annotate a document, review it, then propose model changes.",
 "structure": {"kind": "sequence"},
 "steps": [
   {"key": "annotate", "step": "0192f0c1-…@a41c…", "start": "automatic", "input_bindings": {}},
   {"key": "review", "step": "0192f0c6-…@77d0…", "start": "automatic",
    "input_bindings": {"annotations": {"from_step": "annotate", "part": "result"}}},
   {"key": "propose", "step": "0192f0c4-…@c3a8…", "start": "on_request",
    "input_bindings": {"annotations": {"from_step": "review", "part": "result"},
                       "feedback": {"from_step": "review", "part": "comment"}}}],
 "derived_from": null}
```

### W-9 · Context compaction is a named, versioned method

Johannes lists "a better compaction method" among the things a fork changes (Q-14), so
the method is part of the step and recorded per turn.

- `CompactionMethod` is `{"method": name, "version": int, "parameters": {...}}`. Methods
  are a small registry in module C's preparation code; the step catalogue port (W-12)
  tells B which names, versions and parameters exist, so an unknown one fails on save.
- MVP methods: `none@1` (render everything; over the step's budget the turn is not
  requested and a `context_limit_exceeded` problem is recorded) and `fit_to_budget@1`
  (shrink the placeholders named in `reduce_in_order`, one at a time, by each selector's
  own reduction ladder, until the estimate fits `maximum_input_tokens`). Reduction
  ladders: label lists drop examples, then guidelines; ontology terms drop definitions,
  then everything but IRI and label; competency questions drop SPARQL, then all but the
  first N. This is v1 OPA's `_fit_context_to_budget`
  (`legacy/pipelines/OPA/src/opa/create_prompt.py`) as data instead of code.
- The report (what was cut, estimated tokens before and after) is part of the frozen
  input ([threads.md T-4](threads.md#t-4--turns-and-frozen-input)).
- Compaction the *agent* does on its own context (Claude Code's auto-compaction, ACP
  `compaction_update`) is not DMW's; the connector records that it happened. Skills that
  condense context (FR-THREAD-9) act through tools, such as `read_ontology_slice`.

### W-10 · Required capabilities are explicit and checked for consistency

`RequiredCapabilities`: `text`, `reasoning`, `tools`, `skills`, `image_input` (booleans)
and `minimum_context_tokens` (integer or `null`). This is Johannes's first sort (Q-25):
no non-reasoning model for reasoning, no non-text model for text, no model without MCP
or skills for steps that use them. Validation on save rejects contradictions instead of
filling them in silently: DMW tools listed, or a structured output declared, without
`tools: true`; `agent_skills` listed without `skills: true`. Matching against models is
module C's ([connector.md CN-4](connector.md#cn-4--capability-discovery-and-reporting)).

### W-11 · Human steps

`kind: "human"` with `instructions` (Markdown shown to participants), `inputs` (as for
agent steps, to show what is reviewed) and `response`, one of:

- `{"kind": "text"}`: a free-text answer (part `comment`).
- `{"kind": "choice", "options": [{"key", "label"}]}`: one option (part `choice`), with an
  optional comment.
- `{"kind": "review_output", "input": "<slot>", "comment": "optional"}` (or `"required"`): the
  participant confirms or edits the structured input; the edited result is validated
  like an agent's submission and becomes part `result`.

Human steps cost nothing, so `automatic` makes them due at once. Who may answer: any
participant who may write in the Thread (Q-42); the answer records its author.

### W-12 · Validation, the step catalogue port, and the library

- B validates formats and cross-item links on every commit (`definition_invalid`, 422,
  with `details.problems: [{path, message}]`): placeholders match the prompt exactly;
  pinned `VersionRef`s resolve in the same repository to an item of the right kind;
  selectors, compaction methods and tool names exist (through the port below); outputs,
  tools and capabilities agree (W-6, W-10); Workflow wiring (W-7).
- **Step catalogue port** (`StepCatalogue`, injected at composition like the check
  engine): the tool names and which output kinds they submit, the selector kinds and
  versions, the compaction methods and their parameter schemas. B never imports the MCP
  endpoint or module C.
- **Library (FR-WF-2):** every Workflow in a project the user can read is in the library.
  "Use in my project" copies the Workflow, its steps and prompts into the user's project
  as one change set, so every pinned reference resolves in the project's own repository.
  The copies keep the same bytes, so the blobs, and therefore the versions, are the same.
- **Save as Workflow (FR-WF-3, built in M5):** from a Thread, the user picks step turns on
  its path; their step versions become `WorkflowStep`s in path order, input bindings are
  read from the entries each turn actually used, and `derived_from` names the Thread entry
  it was saved at. A free message can first become a prompt and a step ("save as step").
  Talk stays in the Thread (overview §3). As built:
  [reviews.md R-8](reviews.md#r-8--save-as-workflow-fr-wf-3-workflows-w-12).

## Provided interface

Additions to `dmw.content` (same services, same errors as [content.md](content.md#provided-interface)):

| Service · operation | Input | Output | Errors | Idempotent |
|---|---|---|---|---|
| `project_change_sets.*` with the four new contents | as today | as today | `definition_invalid` added | as today |
| `process_items.open_prompt` · `open_label_list` · `open_step` · `open_workflow` | `VersionRef` | typed, parsed item | not found, `stored_content_invalid` | yes |
| `process_items.resolve_item` | `CollectionVersionRef`, `ItemSelector`, kind | `VersionRef` | not found | yes |
| `process_items.list_workflows` | project, version, optional text filter | `WorkflowListing` | not found | yes |

The reads module C needs for selectors and tools are in [threads.md](threads.md#required-interfaces-ports)
and [mcp-endpoint.md](mcp-endpoint.md#what-each-tool-needs-from-the-modules).

## Invariants

1. A Workflow version reaches only pinned step and prompt versions; resolving it never
   depends on the current state of any branch.
2. Every placeholder in a step's prompt has exactly one source, and every source fills a
   placeholder.
3. A selector of a given kind and version, over the same content versions and subject,
   renders the same text.
4. Every bound input part has a kind the slot accepts.
5. A committed step, prompt, label list or Workflow passed validation at its commit.

## Configuration

Section `content`, new settings: `maximum_prompt_characters` (default 200000),
`maximum_labels_per_list` (2000), `maximum_workflow_steps` (100). Compaction and
rendering settings are module C's (`[threads.preparation]`).

## Testing

Offline: parsing and canonical form of the four formats; placeholder parsing, including
JSON text and `{{` escapes; every W-12 validation rule with one passing and one failing
example; the two W-8 configurations validate against the same schema; a Workflow
version keeps resolving after its steps get newer versions on `main`.

## Open points

Q-43 (where accepted annotations live), Q-44 (what a DMW skill is), Q-49 (one subject
per Thread). Few-shot examples are an item kind since M5; their selector is Q-69.

**Extended (proposed 2026-10-20):** [processes.md](processes.md) adds tool steps, tools,
skills, artifacts, `dmw-step/2` and `dmw-workflow/2` (sub-workflows, roles), and replaces
`tools.agent_skills` and the fixed `required_capabilities` object; W-1 to W-12 otherwise
stand.

## Carry-over

None. v1's NER guideline filter and OPA budget fitting are cited as evidence for W-4 and
W-9; nothing is carried.
