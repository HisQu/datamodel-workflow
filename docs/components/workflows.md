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

Not owned: which tools exist (the MCP endpoint, through the step catalogue port), how an
LLM's capabilities are known (module C's connector hub), review decisions (M5).

## Decisions

### W-1 · Four new item kinds in the project content repository

They join the kinds of content D-8 in the same repository, so one commit is one combined
version of data model *and* process (D-11), and one change set can carry an ontology change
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

<a id="w-3--one-generic-step-agent-and-human-are-its-two-kinds"></a>

### W-3 · One generic step; the agent step

A step has four kinds today, `agent`, `human`, `tool` and `talk`; the one list, with how each
runs and where it is placed, is [processes.md P-1](processes.md#p-1--four-step-kinds-one-runner).
This section defines the agent step.

`dmw-step/1` is one JSON format with a `kind` discriminator. There is no step-kind
registry in code (V1-K4 needed one because v1 had fifteen step kinds; here NER-like and
OPA-like work are configurations, W-8). An agent step:

| Field | Type | Meaning |
|---|---|---|
| `format`, `item_id`, `name`, `description` | | as for every item |
| `kind` | `"agent"` | |
| `prompt` | `VersionRef` of a `prompt` item | pinned (W-5); the task prompt |
| `agent_instructions` | `VersionRef` of a `prompt` item, optional | this step's own agent instructions, sent as written in its turn beside the run's (VA-05, D-2); the prompt has no placeholders; left out when unset |
| `placeholders` | map placeholder name → `PlaceholderSource` | one entry per placeholder in the prompt, no more, no fewer |
| `inputs` | map slot name → `InputSlot` | typed inputs the Workflow or the user binds (W-4) |
| `tools` | `ToolPermissions` | DMW tools, skill servers, agent skills the step may use |
| `output` | `OutputContract` | what the step produces (W-6) |
| `session` | `SessionPolicy` | `{"mode": "thread"}` continues the Thread's agent session; `{"mode": "isolated"}` runs in a fresh session that sees only this step's input |
| `context_compaction` | `CompactionMethod` | how the rendered input is fitted to its budget (W-9) |
| `required_capabilities` | `RequiredCapabilities` | what an LLM must be able to do (W-10) |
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
| `subject_text` | the Thread's subject document or segment, at its exact version | `scope`: `document` or `{segment_type}`; `render`: `plain` or `numbered_segments` | the text; `numbered_segments` prefixes each leaf segment with its segment path (`[subentry.2] …`), so the agent can cite segments. Version 2: a unit subject (a subentry) after its context (its head), which the agent may cite too ([threads.md, segment subjects](threads.md#as-built-segment-subjects-2026-10-20)) |
| `label_list` | one label list | `label_list`: `ItemSelector`; `include_guidelines`, `include_examples`: `all`, `matching_subject` or `none` | one block per label: key, name, description, guidelines, examples |
| `ontology_terms` | terms of the content version | `term_kinds` (`class`, `object_property`, `datatype_property`, `annotation_property`, `individual`), `modules`: list of `ItemSelector` (empty: all), `filter`: `all` or `labels_matching_subject`, `render`: `term_cards` or `turtle` | one card per term (IRI, labels, definition, parents, domain and range), or a Turtle slice |
| `competency_questions` | competency questions of the content version | `tags` (empty: all), `include_sparql` | a numbered list |

`ItemSelector` names a content item in one of two explicit ways:

- `{"item": "<item id>"}`: **floating**. Resolved at the Thread's bound content version
  when the step is prepared ([threads.md T-4](threads.md#t-4--turns-and-frozen-input)).
- `{"version": "<item id>@<blob id>"}`: **pinned** to one version.

`matching_subject` and `labels_matching_subject` keep only examples or terms whose text
occurs in the subject (case-insensitive). They are the deterministic form of v1 NER's
per-entry guideline filter (`legacy/pipelines/NER/src/ner/scripts/prompt_creation.py`,
`filter_and_simplify_guidelines`).

**As built ([ADR-0032](../adr/0032-typed-inputs-and-outputs.md) D1, D2;
accepted 2026-10-27, evening).** Slots keep `{accepts, required}` and selectors stay how
a step reads bound data. A step version may also store `declared_inputs`
(`{name, accepts, required, default, label, description}`) and `declared_outputs`
(`{name, produces}`). `accepts` and `produces` are type references, `{type, many?,
segment_type?, holds?}`, whose `type` is a class under `dmwp:Data` of the DMW process
ontology or of the project's pinned ontology modules, or a plain value's XML Schema datatype
the ontology lists (`xsd:string`, `xsd:decimal`, `xsd:integer`, `xsd:boolean`; ADR-0032 D1
and its [revision of 28 Oct](../adr/0032-typed-inputs-and-outputs.md#revision-28-oct-data-types-and-values-v2-v15);
`content/process/datatypes/`). An old version gets them derived on read, so its bytes and
version stay as they are. Each slot is an input with the types its stored value kinds mean
(`annotations` is `Annotation`, many). A `subject_text` read is the input `subject`: a
document or a segment, with the segment type when it renders one type, and several corpus
entries when it renders the selection. A step run may give values for its declared inputs; a value
fills the slot its placeholder reads (`content/process/declarations/`).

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
- A selector names its item in one of three ways: `{"item": "<id>"}` floats,
  `{"version": "<id>@<blob>"}` is pinned, and `{"role": "<name>"}` floats through the
  project's bindings (2026-10-20, [process-governance.md PG-5](process-governance.md#pg-5--modules-a-library-of-generic-items-projects-that-bind-them-by-role)).
  A library's Workflows read data only by role, so another project runs them unchanged
  with its own data. A Workflow version from a library the project pins runs like the
  project's own; floating IDs and roles resolve in the project's content first, then in
  its pinned libraries.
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
| human | `choice`, `result` | `choice`, `change_set` | for `review_change_set` responses: the curators' settling decision, and the change set at the head it was made on (ADR-0026 slice 2a) |
| human | `result` | `change_set` | for `propose_change` responses: the change set the person saved in the step's form (ADR-0031 D2, built provisionally) |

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
occurrence number, never offsets: LLMs count characters badly. The server finds the
span and stores half-open code-point offsets into the document text, like segments
(content D-4). Turning accepted annotations into curated, versioned data is review
(M5) and open in Q-43.

**As built ([ADR-0032](../adr/0032-typed-inputs-and-outputs.md) D2;
accepted 2026-10-27, evening).** A step's parts are its declared outputs, each with one
kind, and a proposal's `result` also lists the item kinds its change set may hold. A
reviewed slot that accepts several kinds is declared with the first in `ValueKind`'s order.
Wiring still checks the part's kinds, not the declaration.

### W-7 · A Workflow is a sequence now, with room for graphs

`dmw-workflow/1`:

| Field | Type | Meaning |
|---|---|---|
| `format`, `item_id`, `name`, `description` | | |
| `structure` | `{"kind": "sequence"}` | the only structure in the MVP |
| `steps` | list of `WorkflowStep` | in order |
| `derived_from` | `ThreadEntryRef` or `null` in `/1` and `/2` | set by "save as Workflow" (W-12); Corrected 2026-10-21: planned ancestry in [P-16](processes.md#p-16--derived-workflows-share-definitions-and-expose-ancestry) |

`WorkflowStep`:

| Field | Type | Meaning |
|---|---|---|
| `key` | `[a-z][a-z0-9_]{0,62}`, unique in the Workflow | the step's name in this Workflow; Thread entries carry it |
| `step` | `VersionRef` of a `step` | pinned |
| `start` | `automatic` or `on_request` | `automatic`: the runner starts it as soon as the previous step is done; `on_request`: it waits until a participant starts it. Required, no default (NFR-13): whether a step may spend money unasked is the author's explicit choice. |
| `input_bindings` | map slot → `{"from_step": key, "part": part name}` | wires the step's inputs to earlier steps' output parts |

- Validation on save: keys unique; every `from_step` names an *earlier* key; the input takes
  every type the bound part may give (amended by ADR-0043 D6, below); every required slot is
  bound, or given by a person:
  the Workflow declares it as an input (`declared_inputs`, destination `<step key>.<slot>`).
  An unbound required slot the Workflow does not declare is refused. DMW asks for a
  person-given input where it is needed: at its step, which does not start by itself until
  then, or recursively at a step waiting for it; the start may give it too. (Amended,
  accepted by Johannes, 27 Oct, after lunch: option B,
  [his words](../sources/johannes-intent-2026-10-27-frontend.md).)
- Data edges for a graph view (FR-UI-4, V1-S14) are derived from `input_bindings`; the
  order is the sequence.
- **Room for graphs:** a later `structure` kind `graph` adds explicit edges and branch
  conditions; the runner chooses its decision function by structure kind
  ([threads.md T-7](threads.md#t-7--the-runner-is-a-pure-decision-over-the-log)).
  Nothing in the step format changes.
- A Workflow never locks a Thread (FR-WF-4): participants can always talk, run any step
  ad hoc, skip, rerun or leave the path ([threads.md T-7](threads.md#t-7--the-runner-is-a-pure-decision-over-the-log)).

**As built ([ADR-0032](../adr/0032-typed-inputs-and-outputs.md) D3, D7;
accepted 2026-10-27, evening).** A Workflow version may store `declared_inputs`, each
with its `destination` (`<flat step key>.<input>`); its outputs are its exports. An old
version's inputs are derived from its flattened steps, never from unconnected ports: each
binding a step reads (the subject, the corpus, the source version), with the first step
that reads it as destination, and each required slot or parameter nothing fills. Optional
ones are not exposed. A Workflow can start from a context when the kinds at hand fill every
required context input; started from something, it must take it (F28). The process
service answers what fits (`compatible_processes`, `prepare`): eligible Workflows, each
input's value and source (run value, context, Workflow default, step default), readiness,
reason codes and a JSON Schema start form. Having every input defaulted never changes a
step's `start`. In the graph editor a person declares one with "Asked at the start" on a step
input nothing fills: the draft stores the inputs B lists for it, as a first default does, so a
schema made by hand takes a document at its start as a library schema does
(`workflowDraft.ts` `askAtStart`; 14 Dec).

**As built: defaults and wiring ([ADR-0032](../adr/0032-typed-inputs-and-outputs.md)
D4, D7; Johannes, 27 Oct, point 8 of [the morning decisions](../sources/johannes-intent-2026-10-26.md);
accepted that evening).** Module B plans each step (`process/declarations/input_sources.py`),
before a start and while a Thread runs. Each input gets a source, the most specific first:

1. this run's value;
2. the output of the earlier step it is wired to (`wired_output`);
3. for a binding, the Thread's context;
4. while the wired step has not run, that step (`wired_pending`: "Filled by ‹step› when it
   runs");
5. the Workflow's default;
6. the step's default.

A default also fills a wired input whose step ran and gave nothing. A step waits for the
steps that fill its pending inputs. The required inputs that nothing fills of those steps,
and of the steps they wait for, are asked at the step that waits (recursively, each step
visited once, so a cycle ends). A start takes values by exposed name or by destination. It
stores them in `thread_started`, and each step run takes its own as this run's values. Tool
steps take run values for their parameters and slots. A plan prefills what has a value
(F56): a wired input shows a preview of the output its step gave, and an agent step shows
its prewritten prompt (in a Thread's plans, and in `prepare` for the Workflow it names). The
web app renders the start's and the Thread's step plans (`POST
/projects/{id}/threads/start-preparation`; `POST /threads/{id}/step-plans`, which also takes
a run's draft values, so Run follows module B's answer for them) and decides none of it.
Started from documents, the chooser offers only the Workflows module B finds take them at
their first step (`POST /projects/{id}/threads/start-workflows`, F28, F123), before a pick.

**As built: abstract steps and typed wiring ([ADR-0043](../adr/0043-abstract-steps-bound-by-the-nesting-workflow.md)
E1, E6; accepted by Johannes, 3 Nov 2026).** A `WorkflowStep` may also be a sub-workflow use or
an abstract step, which the Workflow that nests it binds
([processes.md P-13](processes.md#p-13--sub-workflows-and-input-processes)). Validation on save
(`workflow_rules.py`) runs three groups of checks (ADR-0043 D4's two layers, the flat one split by
what an abstract Workflow can be checked for):

1. **Structural, for every Workflow:** keys unique, every wire points back, pins resolve, an
   abstract step accepts classes of definitions, and each use binds as P-13 says. The Workflow is
   flattened (an abstract one with its own abstract steps left open), so collisions, rewires and
   leftover wires are refused for both.
2. **On the flattened plan, for every Workflow:**
   - every flat wire fits by [ADR-0032](../adr/0032-typed-inputs-and-outputs.md) D7: the
     input takes every type its source may give. This replaces the kind-overlap check. A wire
     from the fork point stays exempt; the runtime checks it. An abstract Workflow checks only
     its own wires between concrete steps: a wire into or out of one of its abstract steps is
     checked in every Workflow that binds it, where the bound definition is known;
   - each outcome condition's kind, and every export of every Workflow of the tree (the part
     its resolved step gives; an export of an abstract step is checked where it is bound).
3. **On the flattened plan, for a concrete Workflow only:** every required slot is wired, a
   stored declared input of the Workflow or of one around its step, or defaulted (option B
   above); the review chain; and the destinations of the Workflow's own stored declared
   inputs.

A problem inside a nested version is reported at the draft's use that made the combination,
with where it is written. Wiring is typed by the content version's type model: the pinned
closure, and at save the ontology modules the commit writes (`DefinitionContext.types`).

Recorded Workflow versions that the typed rule refuses keep their validity (invariant 5),
because a fresh install replays them from the library's history: `typed_wiring_baseline.toml`
lists exactly those versions by content digest, and only their wiring is exempt. It is a
ratchet: an entry that fits, or that no seed holds, fails its test. A new version is checked in
full and fixed in content, never added to the list.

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
no non-reasoning LLM for reasoning, no non-text LLM for text, no LLM without MCP
or skills for steps that use them. Validation on save rejects contradictions instead of
filling them in silently: DMW tools listed, or a structured output declared, without
`tools: true`; `agent_skills` listed without `skills: true`. Matching against LLMs is
module C's ([connector.md CN-4](connector.md#cn-4--capability-discovery-and-reporting)).

### W-11 · Human steps

`kind: "human"` (one of the four kinds in [processes.md P-1](processes.md#p-1--four-step-kinds-one-runner))
with `instructions` (Markdown shown to participants), `inputs` (as for agent steps, to show
what is reviewed) and `response`, one of ten kinds. Their fields and validation are defined
once, in `server/src/dmw/content/process/step_responses.py` and `steps.py`; here is what each
asks for:

- `text`: a free-text answer (part `comment`).
- `choice`: one option (part `choice`), with an optional comment.
- `review_output`: the participant confirms or edits a structured input; the edited result is
  validated like an agent's submission and becomes part `result`. Where that input is an agent
  step's content annotations, the Thread proposes this result, not the agent's
  ([threads.md, As built](threads.md#as-built-content-annotations-after-review-2026-10-26)).
  It may offer a talk step for while the review waits (F105).
- `workspace_file`: one file in the host's workspace, by its relative path (Q-81); the file
  stays on the host's PC.
- `review_change_set`: curators approve, request changes, scrap or merge a change set through
  module B's review rules (ADR-0026 D2).
- `decide_results`: a curator accepts or rejects a knowledge-data result through module D's
  curation rules (ADR-0026 slice 3a).
- `propose_change`: the participant edits in the step's view and answers with the change set
  they saved (ADR-0031 D2).
- `release_part`: one part of a release, filled in its form (ADR-0026 slice 3b).
- `keep_memory`: the participant keeps passages as a memory (ADR-0031 D5).
- `review_memory`: a participant who may approve confirms or discards a proposed memory
  (ADR-0031 D5).

**The common review part** (Johannes, 3 Nov: "review steps share a common class right?";
workflow design proposal 0.8, O1). `review_output`, `review_change_set`, `decide_results`
and `review_memory` are one review (`ReviewResponse`, `dmwp:ReviewResponseKind`) with its own
decisions: the reviewed `input`, a `comment` rule (`required`: every answer carries a comment;
absent: the kind's own decisions say, such as a reason to reject; `review_output` names it,
as every stored one does) and the one `talk` it may offer (TA-2). Module C checks the comment
rule once for every kind, the change set review's answers included. A review stored before
the common part reads and writes back unchanged.

Human steps cost nothing, so `automatic` makes them due at once. Who may answer: any
participant who may write in the Thread (Q-42); the answer records its author.

### W-12 · Validation, the step catalogue port, and the library

- B validates formats and cross-item links on every commit (`definition_invalid`, 422,
  with `details.problems: [{path, message}]`): placeholders match the prompt exactly;
  pinned `VersionRef`s resolve in the same repository to an item of the right kind;
  selectors, compaction methods and tool names exist (through the port below); outputs,
  tools and capabilities agree (W-6, W-10); Workflow wiring (W-7), typed on the flattened
  plan with abstract steps and their bindings resolved (amended by ADR-0043 D4, D6).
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

### W-13 · Build-out and its derived extraction Workflow

**Corrected 2026-10-21.** Two Workflows were decided in Q-80 (h), then
[restated by Johannes](../sources/johannes-intent-2026-10-21.md#verbatim).
STRICT/SUGGEST prompt versions did not implement that decision. The design below
supersedes that switch; the library correction is [planned separately](../demo/rg/v1-parity.md#corrective-library-plan-corrected-2026-10-21).

- **Build-out** (`annotate_and_model`): experts select 1–N entries, regests or whole
  petitioners' vitae through `source_scope@1`. Freeze the ordered, deduplicated references,
  corpus/content versions and scope digest before running. Keep every entry's document
  and segment identity throughout preparation and annotation; a multi-entry scope is not
  one concatenated document or a changed corpus. The expert supplies what to model.
- Shared preparation expands abbreviations, selects accepted dense examples (C2/D4),
  renders conventions and ontology context, and annotates the selected entries. Build-out
  adds human annotation review, an optional **SUGGEST-only** plan, proposals for missing
  terms and a consolidated change set with the supporting ABox examples. Experts resolve
  duplicate or conflicting suggestions in review before merge. Competency questions are
  developed by the separate `draft_competency_questions` Workflow against the resulting
  data model and expert intent. There is no current STRICT plan version.
- **Extraction** (`extract_instance_data`): derive a separate Workflow from the vetted
  build-out version when the data model is ready. Reuse exact shared step, sub-Workflow,
  skill and prompt versions where their behaviour is the same. Replace term planning and
  proposal with one or more instance-modelling steps. The new Workflow records
  `derived_from` to that exact build-out version (P-16); this is provenance, not dynamic
  inheritance. Updating the parent never changes an existing extraction version.
  **Readiness remains open:** per-run selection of a pinned data model and vetted Workflow,
  with no project-wide "complete" flag, remains proposed, awaiting Johannes's answer.
- Extraction permits **no new classes, properties, shapes or other data model terms**.
  It creates individuals and ABox assertions using the pinned data model. Gaps are reported
  for a later build-out run, never filled with a nearest term or a new TBox declaration.
  The step contract is `instance_data` and the submission tool is `submit_instance_data`
  ([M3-4](../mvp3/build-plan.md#lane-x--ontology-base-extraction-and-release)). Data model
  edits and `propose_change_set` are absent from extraction agent permissions. Validation
  rejects data model declarations and predicates/types outside the bound data model; quotes and
  shapes are checked before recording. This replaces STRICT's old prompt rule.

```mermaid
flowchart TB
  subgraph B[Build-out Workflow]
    BS[Select 1-N entries and expert intent] --> BP[Prepare and expand]
    BP --> BA[Annotate] --> BR[Expert review]
    BR --> BL[Optional SUGGEST plan] --> BM[Propose and consolidate terms with ABox examples]
    BR --> BM
    BM --> BC[Checks and curator review]
    BC -.-> CQ[Separate CQ Workflow]
  end
  subgraph E[Derived extraction Workflow]
    ES[Frozen source scope] --> EG[Plan the batches: tool]
    EG --> EV[Review and freeze unit plan before extraction calls]
    EV --> EU[Materialise unit plus vita head] --> EP[Prepare and expand] --> EA[Annotate]
    EA --> EM[Instance modelling steps: submit_instance_data]
    EM --> EC[Evidence and shape checks]
    EC -.-> UR[Separate unit ABox review]
    EC -->|all vita parts complete| AS[Assemble the vita] --> ER[Vita ABox checks and review]
    EC -. earlier-part output refs .-> RP[Context for the next part]
    RP -.-> EU
  end
  CT[Shared context: pinned model, conventions, accepted dense examples]
  CT -.-> BL & BM & EM
  BP -. same pinned definition .-> EP
  BA -. same pinned definition .-> EA
  ES -. derived_from: exact build-out version .-> BS
```

The two paths use the same runner and item references; they differ in editable outputs
and review purpose. Single-subject W-8 remains the one-entry case. Selected-set inputs,
multi-entry annotation/submission contracts and W-14 grouping need runtime support;
the existing one-child-per-document batch runner below does not yet supply them.

### W-14 · Batch extraction, cached context and resume

**Corrected 2026-10-21; design, not a claim of implementation.** Vet extraction on a
few runs, then orchestrate the fixed Workflow over the larger scope (UC-8).

**Corrected 2026-10-21, batching follow-up.** Johannes requires configurable batching
because vitae vary in size and complexity, including splitting a vita with its head
repeated and context from earlier runs. His
[batching answer](../sources/johannes-intent-2026-10-21.md#server-keys-batching-memory-profiles-source-control-same-morning-verbatim)
supersedes the earlier assumption that every execution group contains only whole vitae.

- **Plan the batches** (`plan_batches`): a tool step reads the frozen selected vitae's
  document/segment structure, head refs, sizes and estimated token counts, plus optional
  expert complexity hints, context budgets, conventions and examples. Provisional choice:
  a deterministic tool, because these measurements and legal boundaries are reproducible
  and need no paid planning call. Structural density and hints approximate complexity;
  they are not a semantic judgement. An expert can revise the reviewable plan.
- **Configurable limits:** `batch_size` remains an integer ≥ 1, default 1, the maximum
  distinct vitae in one call, independent of concurrency and `items_per_change_set`.
  Input/output budgets and complexity hints may require smaller units. The planner emits
  one vita per unit, several small vitae together, or one vita in ordered parts (for
  example two or three). Multi-step extraction retains that unit's membership throughout.
  Pin parameter values, explicit run overrides, estimator/tool versions and reasons.
- **Legal parts and coverage:** split only at existing regest/sub-entry boundaries;
  retain original order and cover every selected non-head segment exactly once.
  Append that vita's head to every part. Count the repeated head, stable prompt prefix,
  earlier-result context allowance and output reserve in each unit's budget. Never split
  arbitrary characters or discard text. If even one legal part plus its context cannot
  fit, report it as unplannable for a revised budget or reviewed source segmentation;
  make no extraction call for it.
- **Review before extraction:** emit a batch-plan artifact (P-17) listing unit IDs,
  vita/part membership, original segment refs, head refs, predecessor dependencies,
  budgets and reasons. A human `review_output` step confirms or edits it; validate
  coverage, boundaries, acyclic dependencies and budgets again, then freeze its bytes
  and digest. Vet representative whole/grouped/split units before the large run
  (FR-DATA-1). No paid extraction unit starts without its reviewed plan (FR-WF-6).
  Plan revisions are explicit; running work is never silently repartitioned.
  Admission lives in C's `threads/batches/services/plan_sources.py::reviewed_plan`,
  called by `BatchPlanning.create` for merged artifacts and confirmed review entries.
  It re-freezes B's `SourceScopeSelector.for_documents` through existing `SourceInputs` at the plan's
  pinned content/corpus versions and requires the original `scope_digest`. Each source
  must retain every configured regest boundary; matching sources and units alone is
  insufficient. To select fewer documents, explicitly freeze that smaller selection
  and plan it anew. Dropping a segment inside a selected document is not narrowing.
  Admission rejects mismatches before batch items or child Runs are created. Existing
  admitted batches retain their stored plan on resume; no stored-data format changes.
- **Earlier-part context:** the plan fixes which predecessor units/step outputs a later
  part reads and the versioned renderer/budget for their reference material. Parts of one
  vita wait for these outputs; independent units can run concurrently. Future result
  refs do not exist at planning: resolve the declared slots to exact completed output
  refs and bounded reference material at unit preparation, then freeze them in the turn.
  Pass existing individual IRIs and assertion/evidence refs explicitly. Prior LLM output
  is reference context, never a new source quotation or permission to add terms. A result
  that exceeds its context allowance needs explicit plan revision, not silent omission.
- **Shared cached prefix:** render pinned data model context, conventions, guidelines and
  vetted accepted examples first, then entry texts and changing step inputs. Freeze the
  example set for each prefix group; per-entry retrieval, if requested, forms another
  prefix group. Cache rendering by exact input/renderer digests. Keep prefix bytes
  identical across compatible calls for provider caching; record cache hits/tokens where
  the route reports them, otherwise unknown. A data model, convention or example change makes
  a different prefix. Record the requested/actual LLM identity too; cache reuse is only
  across compatible LLM routes and tool definitions. Isolated sessions share the
  prefix, not conversation state (W-3).
- **Resume per unit:** persist the reviewed plan digest, Workflow/data model bindings,
  per-unit resolved context/prefix digests and per-step output/turn IDs. Use
  `(run, plan digest, unit, step, attempt)` with the existing connector journal. Reuse
  completed calls, submissions and assembly outputs, including after a stop before the
  review manifest is proposed. An uncertain paid call waits for explicit resolution;
  an explicit retry is a new attempt. Revising a predecessor result creates a recorded
  new dependency version; downstream outputs become stale for that revision, not silently
  re-run. Completed outputs remain available under the old plan.
- **Modular output:** `submit_instance_data` records M3-4 instance data and evidence
  with exact source references for every statement, including when one call contains
  several vitae or a part. Each unit has an immutable ABox batch item (P-17) referring
  to its results and the pinned data model, separately reviewable in the
  [ABox view](abox-view.md#what-daniels-issue-asks-for), following Daniel's #115: readable
  statements, source passages, comments and questions; Turtle on request.
- **Assemble the vita** (`assemble_vita_abox`): a tool unions each part's final checked
  output belonging to that vita, preserving assertion-to-source membership and provenance.
  Intermediate drafts and replaced outputs stay in history, outside the assembled graph.
  For a grouped unit, select assertions by recorded vita membership, not graph reachability.
  Scope blank nodes by producing result before union; deduplicate identical triples,
  retaining all supporting evidence. Reuse explicitly supplied earlier IRIs; never infer
  that differently named individuals are identical (Q-118). Incompatible assertions go
  to checks/review, not last-writer wins. Record the assembly digest and all part refs.
  Until all required parts succeed the vita stays partial; its complete ABox is a separate
  reviewable result/item, checked against the pinned data model, without a TBox change.
  Only an explicitly reviewed promotion makes it a referenceable few-shot example.
- **Anchors:** head copies and expanded unit text keep source maps to the original
  document version and segment paths, never offsets into concatenated prompts. Resolve
  submitted quotes to those original spans. Every statement retains its exact source,
  evidence and producing part through assembly. A repeated head points to the same span;
  prior-part context carries its original evidence refs. It cannot masquerade as text in
  the current part.
- **Vetting evidence:** exercise single/grouped vitae and a two-/three-part vita, head
  anchors, cross-part context and graph assembly; check ABox-only enforcement and missing
  parts; interrupt/resume per unit without another completed paid call; review unit and
  complete-vita outputs separately; find derivation links in the library.

The as-built batch runner below remains historical evidence: it schedules one subject per
child Thread and groups annotation proposals. That is not multi-vitae LLM calls or
independently reviewable ABox batches. These are explicit follow-ups, not seed-only fixes.

#### Proposed: shared prefix groups for batch units (E5, 2 Nov)

Design only; engine change E5 of the
[workflow design proposal](../workflow-design-proposal.md#102-six-engine-capability-changes-needed),
to be built as one package after tonight's batch steps (E4). It makes "Shared cached prefix"
above buildable. Johannes: "we might be able to make efficient use of caching and have a bunch
of vitae extracted together" (WI-9.1, `sources/johannes-intent-2026-10-21.md:96`); "inside the
step and review process we need to make sure to hit cache!" (WI-11.4,
`sources/johannes-intent-2026-10-26.md:1528`); FR-DATA-8: "Shared context is cached".

**Owner and level.** Module C: `threads/preparation/` owns a turn's prefix and its cache key,
as it owns the turn's frozen input (T-4); `threads/batches/` reports per group. The connector
and the server-key route only carry the key and report usage, as they do. GTA is unchanged.
DMW adds no cache of its own: the provider's prompt cache is the cache; DMW keeps the bytes and
the key the same where they can be.

**Reused contracts** (proposal §10.1): stable prefix first and its prompt warning (processes.md
P-15 E-4); renders by version digest, so the same versions give the same bytes (E-7, E-9); the
plan executor, one child Thread and one isolated session per unit (W-15 E-1 to E-6, TA-5); the
usage record's `cached_input_tokens` and `cache_write_input_tokens`, `null` when not reported
(`threads/protocol/turns.py:270`); input purposes versioned by a protocol feature
(`STEP_INSTRUCTIONS_FEATURE`, `turns.py:85`).

**The gap.**
- The prompt cache key is a hash of the Thread ID ([connector.md, Caching](connector.md)). Each
  unit has its own child Thread, so compatible units get different keys, and a provider that
  routes its cache by key spreads them apart.
- Two copies compute that key: `connector/src/gta/gtaRequests.ts:35` (`promptCacheKeyOf`) and
  `server/src/dmw/threads/server_keys/turns.py:399` (`_prompt_cache_key`).
- Nothing records which units share a prefix, how long it is, or what the provider reported.

**SP-1 · A prefix group.** A unit turn's group is the digest of its project ID, its flat step key
and pinned step version, the LLM route's kind and resolved LLM ID, the tool definitions as sent
(sorted by name), the agent and step instruction blocks, and the step prompt's bytes up to its
first unit-varying placeholder (SP-2). Same digest, same group. Basis, conventions and
guideline enter through those bytes; nothing is grouped by a hint. The project ID keeps keys
apart across projects.

```python
# threads/preparation/prefix_groups.py (new; module C)

@dataclass(frozen=True, slots=True)
class PrefixIdentity:
    group: Sha256Hex
    """SP-1's digest."""
    prefix_digest: Sha256Hex
    """The stable bytes only: instructions and the prompt up to `varying_from`."""
    prefix_characters: int
    varying_from: str | None
    """The first unit-varying placeholder; `None` when the whole prompt is stable."""

def prefix_identity(
    project: ProjectId,
    step: FlatStep,
    route: ResolvedRoute,
    tools: Sequence[ToolDefinition],
    blocks: Sequence[InputBlock],
    prompt: RenderedPrompt,
) -> PrefixIdentity: ...

def cache_key_of(identity: PrefixIdentity) -> str:
    """`dmw-` and the first 32 hex of the group digest."""
```

**SP-2 · Which placeholders vary per unit.** A placeholder varies when its source reads the
subject or the selection (`subject_text@1`, `earlier_results@1`, any `matching_subject` or
`labels_matching_subject` filter), or is wired from a step output of the unit's own run (its
examples, its slice). Every other source reads pinned versions only and renders the same bytes
for every unit (E-9). `RenderedPrompt` is new: the filled step prompt with each placeholder's
character span, recorded where `threads/preparation/turn_builder.py` fills the placeholders
(`_Placeholders`). So the boundary comes from the fill, never from searching the text.

**SP-3 · One key, from the server.** A turn request carries `cache_key` under a new protocol
feature `prompt_cache_group/1`. A unit turn gets SP-1's key; any other turn gets today's
Thread-derived key, now computed by the server. The connector's GTA requests and the
server-key route send it as `prompt_cache_key`, and their own key functions go. A connector
without the feature gets no `cache_key` and keeps its Thread key. Agent (ACP) routes get no
key: the agent caches as it does, and DMW sends the same bytes in the same order.

**SP-4 · What is recorded.** The turn's requested entry records `prefix: PrefixIdentity`,
optional and left out when absent, so old logs keep their bytes. The batch read gives, per
group: its units, `prefix_characters`, input tokens and cached input tokens, and "not
reported" where a route reported `null`. Identical bytes are never reported as a cache hit
(proposal §3.5).

**SP-5 · What it never does.** Keep a session open across units (TA-5; P-15 E-5); share
conversation state; reorder, cut or merge a unit's text; put unit text, earlier results or
evidence into the prefix; or change which examples a unit gets. Section 0.4 of the proposal
retrieves examples per unit, so they come after the prefix (see the question below).

**SP-6 · On screen.** The existing batch view gets one line per group: "12 units · 18,400 of
61,000 input tokens from the cache", or "Cache not reported". In English and German. No new
page.

**Acceptance case** (fictional vitae, an API-key route against GTA's local fake provider, a
disposable test database):
1. Three compatible units of one plan send the same `cache_key`, and their requests are
   byte-identical up to `prefix_characters`; their unit text differs after it.
2. A unit under a changed instruction block or another Basis version gets another group and
   key.
3. The same Workflow run in two projects never shares a key.
4. The fake reports cached tokens for the second and third unit; the batch read shows them
   for that group. A route that reports none shows "not reported", never 0.
5. A connector without `prompt_cache_group/1` keeps today's Thread key; nothing fails.
6. A single Run's key is the same as today's for that Thread.
7. Two units with different examples share a group when the examples placeholder comes after
   the stable part, and their examples stay their own.

**Size**, an estimate, not measured: about 200 lines in module C, a protocol field in
[connector-protocol.md](connector-protocol.md), about 30 lines in the connector, and 250 of
tests. One Opus lead, about 3 hours with its sol-loop.

**Question for Johannes; his intent reads two ways.** Section 0.4 retrieves an extraction
unit's examples per unit; "Shared cached prefix" above freezes one example set per group.
- *A · Per unit (section 0.4):* each vita gets its most similar examples; the cache covers
  instructions, conventions and tools only.
- *B · Per group (W-14):* one example set per group, cached for every unit; some vitae get
  less similar examples.

*Recommended: A*, the agreed section 0, and decide B only on the pilot's SP-4 numbers: if the
cached share is low and examples are a large part of each unit's input, B pays. Until he
answers, A applies and the "Freeze the example set" clause above waits.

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
4. Every flat wire's input takes every type its source part may give (ADR-0032 D7; amended
   by ADR-0043 D6, 3 Nov 2026). Versions recorded before keep the rule of their commit
   (invariant 5; `typed_wiring_baseline.toml`).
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

## As built: batch runs (FR-WF-5, AUD-59; 2026-10-20)

"Run on many documents": one Workflow version over the documents or segments of a source
scope, one child Thread per item, on the starter's own connector (C-3, kept by Johannes,
audit D-1). Code: `server/src/dmw/threads/batches/` (`domain/` pure rules, `persistence/`,
`service/`), routes `server/src/dmw/api/routes/threads/batches.py`, web app
`frontend/src/features/batches/`. Built from the brief of 2026-10-20. The shape below did not
go through `/architect`'s two-candidate round and awaits Johannes's review.

- **The batch only decides which item starts when.** Each child Thread runs its Workflow
  with its own runner, exactly like a Thread started by hand on that document or segment.
  The batch reads the child's folded log and moves the item to match. The log stays the
  truth (T-1); the item is a projection of it.
- **Its Workflow takes each unit.** A scope batch's unit is its child Thread's subject.
  Planning refuses the batch (`invalid_value`, field `scope`) unless the Workflow takes
  every kind of unit the scope resolves to: a Run's start on such an entry, prepared, may
  not miss its subject (`BatchPlanning.takes_units`, `Readiness.lacks_subject`). The scope
  preview answers the same question for a named Workflow (`workflow_takes_units`), and the
  Run's preparation waits for it before it offers Start (F101).
- **States.** Batch: `planned → running ⇄ paused → completed | failed | cancelled`.
  `failed` means "finished, some items failed"; retrying one runs the batch again. Pause
  reasons:
  - `requested`: the starter paused it.
  - `connector_offline`: ends by itself when the connector is back.
  - `route_blocked`: a refused key or no credit (Q-93).
  - `repeated_failures`: `pause_after_consecutive_failures` items failed in a row, so a
    shared problem does not fail the rest. Interruptions of the PC do not count.

  Item: `pending → running ⇄ waiting_for_human → done | failed | cancelled`;
  `failed → pending` is a retry. Both are kernel `StateMachine`s. Every write is
  conditional on the state and revision that were read (RC-2).
- **Identity (RC-1).** An attempt's key `(batch, item index, attempt)` is the child
  Thread's creation key, so starting the attempt again after a crash finds the same
  Thread. Inside it, the runner requests each step once (T-7) and the connector accepts
  each turn ID once (T-11, CN-12). So the key of every paid call is
  `(batch, item, step, attempt)`, and each item lists its turns with that key. A retry is
  a new attempt: a new Thread and a new call, only when someone asks. Each chunk has the
  identity `(batch, chunk number)`. It is written `proposing` before its change set opens,
  and after a stop it looks for that change set by origin.
- **Scheduling.** A round runs on the clock (every 2 s, and at startup), after a child's
  entry, and after each control. No item starts while the connector is offline, its route
  is blocked or rate-limited, or a backoff holds. Otherwise items start until
  `concurrency` children have work. `concurrency` is the batch's own setting, or the
  connector's reported `maximum_concurrent_turns` (its agents at once; the cap alone when the
  PC owner set it unlimited), capped by `[threads.batches] maximum_concurrency`. Waiting
  human steps hold no slot. Rounds for
  one batch never overlap in one process. Across processes the conditional writes keep
  the records right, but the limit holds per process. Syncs of one item never overlap
  either: an entry that lands while its item syncs makes that sync read the log once
  more, so every entry is synced after it lands.
- **Provider refusals.** A turn refused before any work (`provider_rate_limited`,
  `provider_insufficient_credits`, `provider_authentication_failed`) requeues its item as
  a new attempt, up to `maximum_automatic_attempts`. A rate limit holds new starts for
  `rate_limit_backoff_seconds`; a refused credit or key pauses the batch. Every other
  failure, and every turn whose provider may have been reached, waits for an explicit
  retry (T-11).
- **Route budget (seam).** Before it starts an item, the scheduler asks the `RouteBudget`
  port when the batch's route may take its next call. Until then the batch holds
  (`held`, `held_until`): it fails no item and counts no failure, and it waits until the
  next day if a daily quota is used up. The budget belongs to the route, with one owner:
  the route's own configuration on the PC, next to its key (audit §9.1). Today every
  route is unlimited (`UnlimitedRouteBudget`); declaring and reporting the budgets is a
  follow-up.
- **Human steps.** `queue`: the item waits as `waiting_for_human` in its child Thread and
  finishes once answered. `skip` ("review at the end"): the batch skips each waiting human
  step. To make this possible, a waiting human step that is `in_progress` may now be
  skipped (FR-WF-4: `in_progress → skipped`, and the request is withdrawn). A due
  `on_request` step waits for a person too, to start it; `skip` skips it as well (F-3,
  provisional). A step with an open turn still cannot be skipped. If a later step is
  bound to the skipped step's output, it fails, and its item with it.
  *Since 15 Nov (the draft record "A step can be skipped only when no later step needs
  what it delivers", D3; built provisionally, awaiting acceptance):* the batch **defers**
  these steps through its own command (`Hosting.defer_step`), by a person's skip rules;
  the log still records today's `skipped` event, as a deferral of its own name needs a
  stored value not yet accepted. Two kinds of step are never deferred, and the item
  waits with them. A step whose output a later step requires waits to be answered or
  run (D1), so no later step goes without it. A step that accepts knowledge data
  (`decide_results`), requested or not, waits for its curators: the outline marks it
  from its pinned definition, and `defer_step` refuses it. There the deferred review is
  taken up: a result whose reviews were all skipped or deferred, a review of a review
  included, is reviewed at its acceptance step (`require_reviewed`), as a vita's part
  already was (E4).
- **Change sets.** `per_item`: each child proposes its annotations as any Thread does
  (Q-43). `chunked` (`items_per_change_set`): the children propose none of their own
  (`ProposalGrouping`). Instead the batch proposes the same `dmw-annotation-set/1`
  artifacts (`annotation_set_edit`, shared with the per-Thread path) as one change set per
  chunk of done items, plus one for the rest when the batch finishes. Its origin is every
  entry the sets were saved from: the output entry, or the answer of a `review_output`
  step that reviews it ([threads.md, As built: content annotations after
  review](threads.md#as-built-content-annotations-after-review-2026-10-26)). Only content annotations are grouped; knowledge-data outputs and
  tool proposals keep their own paths.
- **Scope.** The document and segment forms of V-1's `source_scope@1` are built in module
  B (`content/corpus/source_scopes.py`, `content.source_scopes.resolve`): `corpus`,
  `documents` (keys or `VersionRef`s), `metadata`, `segments {type, within}`,
  `segment_refs`, `union`, `intersection` and `except`. They resolve in reference order,
  with a digest. The item and term forms are refused until they are built. The batch pins
  the corpus version, content version and Workflow version, and keeps the scope's digest.
  Its items are planned again only if the scope still resolves to the same units.
- **Progress.** Counts per state; usage of every attempt (tokens, and cost per currency
  where the route reports it; unknown stays unknown, T-12); the mean item time and an
  ETA; the connector's presence; the route's condition; and the chunks.
- **HTTP.**
  - `POST /projects/{p}/batches/scope-preview`
  - `POST /projects/{p}/batches` (idempotent by `client_request_id`)
  - `GET /projects/{p}/batches`: the batches of several documents the reader reads, never a
    Run's own step on one document, each group newest first by creation, then ID. `unfinished`
    comes whole up to `maximum_entries_per_page`; `older.unfinished` says if there are more,
    which this list can't open. `finished` is paged: `before`, a finished batch, answers only
    the finished ones older than it. A cursor deleted or retried since starts them at the newest
    again, and the answer says so (`restarted`). A batch that finishes while someone
    pages can be missing from the pages already read; a reload shows it. `total` and `own` (the
    reader's unfinished batches that wait for a person, are paused, are running) count beyond
    what is listed.
  - `GET /batches/{b}`, `GET /batches/{b}/items`
  - `POST /batches/{b}/start|pause|resume|cancel`
  - `POST /batches/{b}/items/{i}/retry`
  - `PATCH /batches/{b}/settings`: concurrency and human steps; the grouping is fixed at
    planning.

  Planning and controls need `propose_change`, and only the starter controls a batch.
- **Web app.** A batch starts in the Run's preparation, the one start surface (F31, SB-21):
  the person picks the Workflow and its inputs as for one Run and switches on one Run for each.
  From a Run (**Run on many documents**), the preparation opens with that Run's Workflow version,
  content version and corpus version, and with its permission profile and tools, shown
  and kept unless the person switches them off (UC-8: vet on a few documents, then run them
  all). Without a vetted Run, the batch starts with a start's defaults. The person:
  - runs on the documents chosen above by default; folded: the whole corpus or a metadata value;
  - optionally runs once per unit of a type the corpus declares, such as each regest;
  - previews the units;
  - picks the LLM in the one picker, which suggests a route that can run every turn,
    API-key routes first (a metered quota of their own), then the vetted Run's own;
    subscription agents stay allowed;
  - sets concurrency, human-step handling and grouping, folded.

  The plan sends the routes over the settings, or over a start's defaults (`thread_settings`
  absent), and the Workflow's input values every child Run starts with.

  `/batches/<id>` shows the progress, the controls, the change sets, and the items with
  links to their Threads and a retry for failed ones.

  One list shows a project's batches in two places (`features/batches/list/BatchList.tsx`):
  folded in the Runs sidebar, five rows and then twenty more at a time, and open on the
  Documents page, with all that is served. Its heading counts them. Under it stands what the
  person's own batches need, the first of: input, paused, running. Every place in a window
  shares one read (`projectBatches.ts`): every 20 seconds while the window is visible, on
  focus, and after a start or a change here, each within 10 seconds. A read that fails or
  takes longer takes the rows away and says so. A batch's page has the Runs sidebar beside it.
- **Configuration** `[threads.batches]`: `maximum_items_per_batch` (2000),
  `maximum_concurrency` (16), `maximum_automatic_attempts` (3),
  `rate_limit_backoff_seconds` (60), `pause_after_consecutive_failures` (3).
- **Tests.**
  - `tests/threads/batches/test_batch_rules.py`: state machines, rounds, item rules, keys, ETA.
  - `tests/threads/batches/test_batch_runs.py`: the concurrency limit; a server restart mid-batch
    with no turn sent twice; a start cut off before its Thread was linked; an offline
    connector past the host grace; a failed item and its retry; chunked change sets;
    queued and skipped human steps; the failure breaker; two days offline with a call in
    flight and a restarted connector; a spent route budget that holds the batch.
  - `tests/content/corpus/test_source_scopes.py`, `tests/api/routes/threads/test_batch_routes.py` and
    `frontend/src/features/threads/prepare/run/batch/batchForm.test.ts`.
- **Live check (2026-10-20, disposable stack, Codex).** The setup:
  - "Annotate a document" from the text-corpus starter, over the 18 scenes of *Julius
    Caesar* (Project Gutenberg);
  - 3 at once, human review skipped, change sets of 6;
  - Codex's context size asserted by a reviewed override, as the MVP 2 runbook does.

  The connector was stopped hard after 7 scenes, with 3 turns in flight. The batch paused
  (`connector_offline`) 30 s later, stayed paused through a server restart, and resumed
  within seconds of the connector's return. Of the 3 turns in flight, the connector
  delivered one and reported two as `turn_interrupted`; those two were retried by hand.

  Result:
  - 18 of 18 scenes done, in 20 child Threads.
  - 20 turn requests, 20 distinct turn IDs, and 20 turns in the connector's journal, each
    `delivered` once. No step was requested twice in any Thread.
  - 494,285 input and 19,955 output tokens; Codex reports no cost.
  - 9 min wall time, including 3 min offline; 56 s per scene.
  - Four change sets (6, 6, 4 and 2 items).

  A first run on the agent's default LLM failed every item with `capability_mismatch`
  within seconds and made no call. That is why the failure breaker exists.
- **Left for scale.**
  - The concurrency limit holds per server process; several processes need a lease.
  - A round reads the log of every running and waiting item; thousands of waiting items
    need paging and change streams.
  - Planning resolves the scope and inserts every item at once (bounded by
    `maximum_items_per_batch`).
  - Route budgets are a seam only. The follow-up: `requests_per_minute` and
    `requests_per_day` in each route's connector configuration; the connector reports
    them, and the calls it started, in its capability report; and a `RouteBudget` that
    reads them. GTA's `batch.*` is not used.
  - Chunked grouping covers content annotations only.

## As built: the Workflow view shows the whole process (P-14; 2026-10-20)

The Workflow page and a Thread's graph draw the same graph model (`workflowGraph`), read by the
same loader, so the page shows everything the Thread shows.

- **Inputs.** Each step's selectors are read with what they name: `{"item"}`, `{"version"}`
  and `{"role"}` (W-5). A role resolves through the project's bindings artifact (PG-5) to
  the item's latest version. Artifacts are drawn as before. A `label_list`,
  `competency_questions` or `few_shot_examples` selector is an **item selection** node;
  `subject_text` and `ontology_terms` read the Thread's bound content and get no node.
- **Input Workflows.** An artifact opens to the Workflow whose run made its version. If a
  person made it (seeded, or edited by hand), it opens to the project's Workflow whose step
  proposes that item (`propose.as.item`), labelled "built by". So the RG guideline opens
  to "Build the annotation guideline".
- **Step numbers.** A step's number is its place in its Workflow, in run order. A
  sub-workflow's steps are numbered within it: `1` Prepare the entry, `1.1` Expand
  abbreviations, `2` Annotate … `7` Talk to the process assistant. The graph, the list view
  and a Thread's step list use these numbers. Artifacts and selections are not steps and
  have none; neither do the steps of an artifact's producing Workflow, which run in
  another Thread.
- **Optional steps.** A step started `on_request` has a dotted card, a dotted edge into it
  and an "Optional, on request" chip, in both views.
- **Canvas.** On the Workflow page the canvas fills the window below it. The graph opens
  fitted, but never below 80 % zoom; a larger graph opens at its top left and pans. The
  zoom controls sit in a strip beside the canvas, so they cover no node; "fit" returns to
  the opening view.
- **Open.** No route returns a project's bindings, so the view reads the project's
  artifacts until it finds them. Roles resolve at the latest content version, also in a
  Thread, where the run used its bound version.

## As built: named ports and settings on the card (P-14, D14; 2026-10-26)

Johannes accepted the graph design (D14, [johannes-intent-2026-10-26.md](../sources/johannes-intent-2026-10-26.md))
with its defaults: ports named by each step's own input and output names (D1), the entry
being worked on listed in the card's settings rather than drawn (D2), settings opened on
the card (D3), and outputs no later step uses drawn hollow (D4). He added: "maybe make the
view a bit configurable for information density, in form of some usersettings that are
also saved in the cloud database for the user". This replaces the edges and cards above.

- **Ports and edges.** Every edge runs from a named output to a named input
  (`graphPorts.ts`): one edge per input. An input filled from the band above (a source, or
  an input step's result) is a tab on the card's top edge, named by its slot or
  placeholder; an input an earlier pipeline step fills, or that nothing fills ("(empty)"),
  is a row on the left edge; outputs are rows on the right edge of a pipeline card and dots
  on an input's bottom edge. Solid: an earlier step's result into the input it fills.
  Dashed: read from the project or prepared beforehand. Thin: "then", two pipeline steps
  that follow each other with nothing passed; dotted when the next runs on request. An
  edge that skips steps runs under the row, in a lane of its own; each level, and each
  open frame, holds its lanes, and the canvas fits the edges as well as the cards. An
  agent's `answer` is drawn only where a later step uses it. The legend says the same.
- **Inputs.** Ontology terms a step reads (`ontology_terms`) and an item other than an
  artifact that an `item` selector names (by role too) are input nodes, like a label list.
  A source read by several steps of a level is one node with an edge per reading input;
  its key fact names only the read settings all of them share (`nodeText.ts`). Questions
  with other tags, examples by other tags or ranking, and terms under another filter are
  other sources.
- **Cards.** Number, kind, name and one key fact, at fixed line counts, so the port rows
  line up along the top-aligned pipeline (`cardGeometry.ts`). The chevron opens a card in
  place: 380 px wide, its settings as readable lines in a block that scrolls inside
  (`detailLines.ts`), then Open the step, Edit… and Ask the agent. Edit… opens the
  Workflow's editor with that step's form (`?step=`), so the new step version and the
  Workflow pinned to it go into one change set; artifacts and label lists open their own
  forms. An input that holds steps (a sub-workflow, an artifact with a producer) opens into
  its frame instead, whose header carries Edit… and Ask the agent. Opening a card keeps the
  zoom and moves the graph only enough to keep it in view; if the whole graph was in view
  and no longer is, it zooms out just enough, never below 80 %.
- **Density.** Compact (kind and name), standard (and the key fact) and detailed (and what the
  step does; every input starts expanded). It belongs to the view (F76): the graph's toolbar
  sets it for the Workflow page it sits on, in the address (`?density=`), and the user's
  setting kept with the account ([accounts.md](accounts.md), As built: each user's view
  settings) is the default for a view not yet set. As GitHub Projects and Linear keep display
  options per view. Edit mode draws the page's density; the editor in a person step, which
  has no toolbar of its own, draws the user's default.
- **Edges meet their ports.** An edge's path comes from the same anchors the card draws its
  ports at (`edgeRoutes.ts`), not from where React Flow measured its handles. React Flow
  measures a handle once and divides by its own zoom only, so in a page its host scales
  (CSS zoom 1.25, as a preview at Windows 125 % may do) edges started about 23 px off their
  cards at 60 % of their height, the pattern in Johannes's screenshot. Hidden-tab loads
  were not the cause here: emulated, they attached before and after. `edgeRoutes.test.ts`
  checks the routing; `just check-graph-ports <workflow> [project]` checks a running app in
  a browser, loaded directly, while hidden, in a 1.25-scaled host and with a card open
  (in the editor: a step selected), and fails if an edge end lies more than 2 px from its
  port, or if an edge runs out of the canvas along an axis where every card is in view.
- **Fit.** At 1920 × 1080 the demo's six steps open at about 107 %, and at 1536 × 864 at
  80 %, all in view. The DMW library's eight steps fit at 80 % with the Workflows sidebar
  closed; with it open, the last step is off the canvas and the graph pans.
- **One canvas, one card** (component audit G10; Johannes's D16). The read view and the
  editor draw the same `WorkflowCanvas`, `ProcessCard` and ports (`NodePorts`), from the
  same graph model and edge routes; the editor's own card, canvas and edge mapping are gone. The
  editor passes an explicit adapter (`CanvasEditing`): a part dragged onto an input slot
  binds it, a main step dragged along the row moves, a palette item dropped above the
  pipeline is an input step and below it a pipeline step; its cards show the selected
  step, "changed" and their problems, and their name selects the step for the inspector,
  which stands in for the card's settings. What a card offers (its name's action, the
  chevron, marks, the state link, binding and moving) is decided once at the canvas
  boundary (`cardInteraction`); the card renders that and has no editing flag. The canvas
  reports only where a drop landed; the editor decodes the palette item (`paletteDrop`).
  `useGraphActions` throws without its provider, which only the read view gives. Only bindable ports take a connection: a step's
  input slots and output parts, not a selector's placeholder or a source's output. The
  editor shows every part, an unused `answer` too, and now gets the read view's fit, zoom
  controls and screen-reader labels; a card being dragged takes its edges' ends along.
  Two placeholders reading one source are two edges into two named tabs, in both views.
  `just check-graph-ports` takes the editor as `"<workflow>?mode=edit"`.

## As built: resources and context on the Workflow page (2026-10-21)

Johannes ([intent 2026-10-21](../sources/johannes-intent-2026-10-21.md), "On tools and the
sandbox"): the Workflow graph should show how tools access resources, with their
properties, so he can judge whether context is managed efficiently. **Resources and
context** beside the Graph/List tabs turns on a map of that, read-only.

### Design

- **Where.** The graph stays as it is; a panel beside the canvas lists every numbered step
  in run order. Each step card gets one context line: an agent step's known tokens and
  tool count, a tool step's embedding model use and timeout. The panel has a legend.
- **Per step.** *Reads* and *writes*, each with its resource, access mode, the placeholder
  or input it comes through, its limits, and its size where known. For agent steps: known
  tokens, the prompt's sections with the placeholders each holds and their own text in
  tokens, compaction (budget, and which placeholder is reduced first), session mode,
  required context window, step limits, and the MCP tools offered for reading on demand.
  For tool steps: tool, sandbox runtime, embedding model use (none or local embedding) and limits
  (timeout, memory, output; the step's own limits override the tool's).
- **Resources.** Corpus, workspace files, reference vocabularies, data model (ontology modules,
  competency questions), examples, label list, artifact, earlier step, Thread history,
  skills, process items, change sets, step output.
- **Access modes.** `whole` (rendered in full), `selection` (a selector within its limit,
  such as `few_shot_examples` at most 3), `search` (an MCP tool called on demand; only its
  results enter the context), `step_input` (an earlier step's output), `session` (earlier
  turns kept by a `thread` session), `file` (a tool reads a workspace file itself; nothing
  enters an LLM's context). Chips colour them: whole warns, search and file are calm.
- **Sources, no new server data.** Everything comes from what the server already serves: each
  step's definition, its prompt, its tool item's manifest (`GET /content/items/…`), the
  step catalogue, and the project's item listing (counts). Two additions: the catalogue's
  DMW tools now say which resource each reads or writes (`resource`, `writes`; one source
  for the step catalogue, the skill tools and this view), and
  `GET /projects/{id}/content/reference-vocabularies` returns the vocabularies bound by
  role with their term counts (the service `search_reference_vocabularies` reads,
  mcp-endpoint.md).
- **Estimates.** Tokens are characters ÷ 4, the default of
  `threads.preparation.estimated_characters_per_token`. Known tokens count the prompt's own
  text and whole reads of known size; inputs and selections are known only in a run.

Code: `frontend/src/features/workflows/context/` (`stepContext.ts` and `resourceAccess.ts`
pure, `loadContextSources.ts` the reads, `ContextPanel.tsx`). Screenshots on a fictional
project: `.local/screens/2026-10-21-context/`.

### Assessment: the RG modelling Workflow's context

"Modelling mode: annotate and model" as the library defines it, with the RG's bindings.
Sizes are the RG seed's.

```mermaid
flowchart LR
  G[Guideline 29 KB] -- whole --> A[2 Annotate]
  L[Label list with guidelines and examples 20 KB] -- whole --> A
  T[(Taxonomy 624 KB)] -- file --> F[4 Find term candidates]
  F -- candidates: whole definitions --> P[7 Plan] & M[8 Propose]
  Q[All competency questions] -- whole --> M
  P -- thread session --> M
```

| ID | Where | What loads more than it needs | Proposal |
|---|---|---|---|
| CTX-1 | 2 Annotate | The guideline (`annotation_guideline`, 29 KB ≈ 7,400 tokens) and the label list with `include_guidelines` and all matching examples (20 KB ≈ 4,900 tokens) are both whole. The guideline is rendered from that label list, so most of it is there twice. | Read one of the two whole. Keep the label list's labels and definitions; let the guideline's per-label examples come from a search tool or from `include_examples: matching_subject` only. |
| CTX-2 | 4 → 7, 8 | `{candidates}` carries every candidate's whole definition, all trigger forms and named parents. The RG taxonomy's definitions run to 1,000 characters; twenty candidates for a few annotations is easily 10,000 tokens, in both Plan and Propose. | A shortlist (IRI, label, score, matched form) in context; whole definitions on demand through `read_reference_concept` and `read_term_cards`. The prompt already asks the agent to read strong candidates' definitions before mapping. |
| CTX-3 | 7 Plan, 8 Propose | Both run in a `thread` session and both render the document, annotations, corpus description and candidates. Propose sees them twice when Plan ran. | Give Propose `isolated` with the plan as an input, or drop the repeated placeholders when the session already holds them. |
| CTX-4 | 8 Propose | `{questions}` renders every competency question (`tags: []`), and `read_competency_questions` is offered too. | Filter by tag, or leave them to the tool. |
| CTX-5 | 8 Propose | The prompt's own text is ≈ 1,300 tokens; "Term alignment" and "How to work" are ≈ 1,080 of them, the same every run. | Move them into the `ontology-lookup` skill, read on demand. |
| CTX-6 | 7, 8, 10 | The taxonomy itself never enters a context: only the matcher reads it, by reference (`reference_vocabularies@1`, TR-B1b-01, 29 Oct). But no agent step offers `search_reference_vocabularies`, so an agent cannot check a candidate beyond what the matcher listed. | Offer `search_reference_vocabularies` and `read_reference_concept` to Plan and Propose, and name them in the `ontology-lookup` skill. |

Well handled already: the taxonomy (file, never in context), few-shot examples (at most
3, reduced first), the data model (term cards on demand through `read_term_cards`,
`read_ontology_slice` and `find_term_usage`), and the step budgets (`fit_to_budget` at
60,000 tokens).

These are proposals, awaiting Johannes; nothing in the library was changed.

## As built: instance-data extraction (M3-4, lane X; 2026-10-21)

Built provisionally where it decides who may accept results (knowledge-data.md K-9); the rest
follows the two-Workflow design above.


**Found by the end-to-end test.**

`server/tests/api/test_extraction_workflow.py` seeds the library in process and pins it
from a fictional project. It binds `corpus_description`, `annotation_guideline`,
`abbreviation_table` and `ontology_conventions` (the assistant's skills read the last).
A fake connector returns the preparation tool's identity expansion, then submits instance
data through MCP. Human confirmation records a second proposed extraction. Its
`entity_root`, triples and evidence keep the first result's individual IRIs (Q-118).
The extraction turn cannot call `propose_change_set` and refuses a data model term declaration.
The assistant stays due until requested; this test does not run that assistant.

**Defect: PCQ-5 checks unused library Workflows** (resolved 2026-10-21, provisional: bindings may name the library Workflows a project runs, `workflows`, written as `dmwp:bindsWorkflow` (named `runsWorkflow` before `dmw-process` 3.0.0); PCQ-5 checks only those and the project's own Workflows; the test below now merges cleanly). The library question
`01a158ff-b22d-7758-b3a3-0caf8b575066` (`pcq-5-unbound-roles.json`) starts with any
`dmwp:Project` and any `dmwp:Workflow` in the process graph. It never joins the Workflow
to the project's selected roots. A project pinning the library therefore gets missing-role
findings for unrelated Workflows, even with every extraction role bound. The minimal
project cannot merge without acknowledging these findings. The runnable test asserts
that PCQ-5 alone fails, that none of its findings names this extraction Workflow, and
acknowledges that known defect through the normal review API. The check for a clean
minimal-project merge is skipped with this reason. No library item was changed.

**Proposed fix for the library owner.** Scope PCQ-5 to the Workflows selected for the
project and their reachable steps, sub-Workflows and skills. Distinguish an available
library Workflow from one the project runs. Keep the missing-role finding for any role
that a selected Workflow actually reads. Do not require dummy bindings for unused
modelling Workflows just to run extraction.


- **Built.** The output contract `instance_data` and the MCP tool `submit_instance_data` (M3-4);
  the library items "Extract instance data from an entry" (prompt), "Extract instance data from
  the entry" (agent step: terms of the pinned data model by `ontology_terms@3` filtered by the subject,
  `read_term_cards`, `search_ontology_terms`, the submission tool; no data model-editing tool, so the
  step cannot change the data model), "Review the instance data" (human `review_output`) and the
  Workflow "Extraction: extract instance data", which records `derived_from` the build-out
  Workflow "Modelling mode: annotate and model" at the exact version in the library and reuses
  its "Prepare the entry" sub-Workflow. It runs one entry per Thread
  (the single-entry case of W-8). `types` is left out: the library has no project data model class
  to type it with.
- **Built and wired.** `builtin:plan_batches@1` reads frozen document `text_units`
  from `source_scope@1` on the server. It estimates segment tokens with
  `chars_div_4@1` and calls the unchanged pure `plan_batches` function. Its `plan`
  output is an `item` artifact of schema `dmw-batch-plan/1`, with source references,
  context heads, scope digest, data model/Workflow references, parameters and plan digest.
  Artifact validation checks regest coverage and earlier-unit dependencies.
  `builtin:assemble_vita_abox@1` calls the unchanged pure assembler. Its `assembly`
  output is a `dmw-abox-batch/1` item manifest, with required units, ordered output
  references, completeness, statement membership and assembled digest. It copies no
  graph and makes no LLM call. The plan and assembled digests are `sha256-jcs:`
  (content D-4); the plan digest covers the plan without its head roles. The scope digest
  is the frozen source scope's (`sha256:` of its listing). Both tools are library independent.
- **Current adapter limits.** Planner inputs select whole document versions; each needs
  exactly one head of the configured type. Defaults are context 32768, prefix 0,
  output 4096, earlier context 1024, batch size 1 and complexity 1.0. Per-document
  `complexity_overrides` is a JSON object encoded in a string because tool parameters
  currently support scalar values only. Assembly takes `outputs` as `item_refs`:
  each `ref` is a same-Thread entry and its `label` is the plan unit ID (`score` is
  ignored). Only the completed turn's final checked `instance_data` output for the
  requested vita and pinned data model is accepted. Missing units keep it partial;
  unplannable vitae cannot be assembled. A reviewed artifact can use the existing
  human review and artifact change-set paths; dedicated plan review/freezing is pending.
- **Built since** (W-15, As built: S-1 to S-4 and E-1 to E-6, 2026-10-21): the unit executor
  that runs a frozen plan in dependency order with earlier-part context and resumes
  completed calls; multi-document Thread subjects and submission; per-vita ABox manifests
  and the ABox view. **Still not built** (spec sweep, FR-DATA-8): shared context managed as a
  frozen cache across units, and a plan-and-review sequence in the shipped extraction
  Workflow. The shared cached prefix is only as good as the existing render order
  (data model terms and guideline come before the entry text in the prompt).

## As built: inputs bound to the fork point (W-11, M3-7; 2026-10-21)

An input binding may name `@fork_point` instead of an earlier step (`FORK_POINT_STEP`):
`{"from_step": "@fork_point", "part": "result"}`. In a Thread forked at an entry, it binds
the structured result that entry holds: a human step's reviewed result at its
`human_input` entry, or an agent step's result at its `step_output` or `turn_finished`
entry. It does not depend on which step or Workflow made the result, so a correction of an
already reviewed or corrected result reviews that result and not the latest output of some
step key. A fork at an entry without a result binds nothing. Definitions accept it at any
place (its kind is known only at the fork); the process graph draws no data link for it.
The library Workflow "Correct knowledge data" uses it. A human `review_output` step whose
reviewed input accepts only `instance_data` now `dmwp:proposes dmwp:ExtractedStatements` in the
process graph, because its confirmed result is knowledge data (K-1, K-9; PS-2 counts it).

## W-15 · Selected entries and the plan executor (lane X design, 2026-10-21)

Lane X owns these module C pieces (orchestrator, 2026-10-21). This design implements
W-13's "1–N entries as one subject" (FR-MODEL-9) and W-14's unit executor (FR-DATA-8).
It reuses the Thread runner and the batch runner; it adds no second runner.

**Selected entries (FR-MODEL-9).**

- **S-1 Binding.** `ThreadBindings.selection`: 0 to 200 references, ordered and distinct, each
  a document `VersionRef` or a `SegmentRef` at the bound corpus version. No entry lies inside
  another. Left out of the log when empty, so existing logs keep their bytes. When it is set,
  `subject` is its first entry, a navigation reference only. It is checked when the Thread
  starts and kept by forks.
- **S-2 Rendering.** `subject_text@1` accepts `scope: "selection"` (an additive value). It
  renders each entry in order under `## Entry k · <document key> (<reference>)`, with its
  numbered segments and their real paths. Without a selection it renders the subject as one
  entry.
- **S-3 Anchors.** Items of `submit_annotations` and evidence of `submit_instance_data` may
  name `document`. The default is the selection's only document, else the subject's
  document. An anchor must lie inside one selected entry, or inside the context of a selected
  unit (its head, #104, [threads.md, segment subjects](threads.md#as-built-segment-subjects-2026-10-20));
  otherwise its index is listed.
- **S-4 Outputs.** `AnnotationSet` and `InstanceDataSet` gain `documents`: the sorted,
  distinct documents their items anchor to, left out when it equals `[document]`.
  `document` stays the navigation document. Knowledge data gets the same field. Every anchor
  lies in one of them; provenance derives from each, and a release's source graphs include
  each.

**As built: web entry selection (2026-10-21).** Thread start supports key/title search, optional segment paths, and ordering up to 200 distinct, non-overlapping entries (FR-MODEL-9).

**As built: S-1 to S-4 (2026-10-21).** Thread starts validate the ordered selection
against the bound corpus. Forks retain it. `subject_text@1` renders `scope: "selection"`
with each entry's own heading and segment paths. Both submission tools check every
anchor against the selection and record all anchored documents. Knowledge provenance
and release source graphs include those documents. Empty selections and single-document
results omit the new fields from stored records. The frontend has type compatibility
changes only; choosing entries came with web entry selection (above). Fictional integration tests cover
rendering, forks, refused anchors, provenance and release graphs.

**As built: the library reads the selection (2026-10-21, history `13-`).** The steps
that read the Thread's subject (annotate for modelling, plan, propose, extract instance
data, expand abbreviations, and the four rankings) use `scope: "selection"`, so build-out
and extraction work on every selected entry. The Workflows that pin them are repinned. A
Thread without a selection renders its subject as one entry, under an "Entry 1" heading, so
those runs get a new input digest. Choosing 1–N entries in the web app's Thread start is
built (web entry selection, above; `frontend/src/features/threads/prepare/run/DocumentSetField.tsx`).

**The plan executor (FR-DATA-8, W-14).**

- **E-1 Source.** A batch is made from a scope (as today) or from a reviewed, frozen
  `dmw-batch-plan/1` (the plan's item version, or the Thread entry of its confirmed
  `review_output`). The batch records the plan reference and digest. Its items are the plan's
  units in plan order. Unplannable vitae make no item and are listed on the batch.
- **E-2 Start.** A unit's child Thread binds the plan's versions and a `selection`. For each
  of its vitae, that is the head (as context) and the unit's regests. Its subject is the
  first entry.
- **E-3 Order.** An item starts only when every unit it `depends_on` is `done`. If a
  predecessor fails, its dependents fail with `predecessor_failed` when the batch would
  otherwise finish. Independent units run concurrently within the batch's concurrency.
- **E-4 Earlier-part context.** When the item starts, the batch resolves each predecessor's
  final checked `instance_data` output entry. It freezes them into the child Thread's
  bindings as `context_outputs` (`ThreadEntryRef`s). A selector `earlier_results@1` renders
  them as reference material: statements with the individuals' local names and IRIs, marked
  as context, never as a source to quote. It reads them for one person: a preview for its
  viewer, an asked step for who asked, an automatic step for the Run's host now, a plan
  unit's binding for its batch's starter (its child's own steps then as any other's). That
  person must be able to read the project now (else `project_access_ended`) and each Run an
  output is in. Only outputs that the Run's own project stored count; every other reference
  is refused alike, and the step does not run (`earlier_results_unavailable`). After access
  is given back, Run or Try again reads them; a failed unit needs a new attempt. Its size
  counts against the plan's `earlier_context_tokens` (characters / 4). Over budget, the item
  fails with `context_over_budget`; nothing is cut silently.
- **E-5 Identity and resume.** These are unchanged: one Thread per
  `(batch, item, attempt)`, each step requested once, each turn accepted once. With the
  plan digest on the batch, that is W-14's `(run, plan digest, unit, step, attempt)`. A
  revised plan is a new batch.
- **E-6 Assembly.** When the last unit of a vita is done, the batch runs the pure
  `assemble_vita` over the parts' final outputs. It stores a `dmw-abox-batch/1` manifest per
  vita on the batch, with its digest, and lists partial vitae as partial. The ABox view
  reads these manifests and the result per unit.


**As built: E-1..E-6 (2026-10-21).** The existing batch runner now accepts a scope
or a plan source: a merged artifact version (including retained older merged versions),
or a confirmed `review_output` entry of a Run of the same project that the planner reads (any
other Run answers as a missing plan). It stores the validated plan, reference and digest. Items retain ordered unit definitions, vita parts, dependencies
and context heads. Child Threads bind the plan and ordered head/regest selection.
The scheduler waits for completed predecessors and fails blocked dependents with
`predecessor_failed` after independent work finishes. Earlier outputs resolve from the
child's folded path, including a human review's result. `context_outputs` omits empty
values from old logs; `earlier_results@1` renders triples, local names, stable IRIs and
evidence references as reference context. Context over budget fails before a Thread or
turn starts. Thread creation identity and completed-turn resume remain unchanged.

Vita manifests use the existing pure `assemble_vita`, filtering grouped statements by
their recorded source evidence. Conditional batch writes retain partial and complete
`dmw-abox-batch/1` manifests. A conflicting final manifest write retries before completion.
Batch reads expose units, heads, dependencies, unplannable
vitae, manifest completeness, missing units, part-output references and digests. The batch
page lists plan dependencies and assemblies in English and German. No library was edited.

Files: `threads/batches/domain/source.py`, `batches/service/plan_sources.py` and
`plan_execution.py`, batch planning/persistence/scheduler, `preparation/earlier_results.py`,
Thread bindings and selector catalogue, batch routes and bodies, and frontend batch views
and selector compatibility. `content/services/project_content.py` checks exact merged
item versions. Fictional integration tests in `tests/threads/batches/test_plan_executor.py`
cover a three-vita split/grouped plan, dependency ordering, frozen/rendered context,
human-reviewed context, predecessor failure, budget refusal before a turn, partial and
complete assemblies, conditional manifest-write conflicts, confirmed plan-review sources,
and completed-call identity after module restart.

**As built: corpus pinning.** New batch plans record the turn's bound corpus collection
version. The executor uses that version and rejects requests naming a different corpus
version, reporting both references. Earlier plans without the optional field retain the
request's exact corpus version. The existing batch read route exposes vita manifests;
the assemblies list links to each vita's combined ABox view and its part results.

**As built: batch operations as Workflow steps (E4, 2026-11-02; R10 built provisionally,
awaiting acceptance).** The Extraction root of
[the agreed design](../workflow-design-proposal.md#04--the-five-workflows-step-by-step-canonical)
runs `plan` → `review_plan` → `run_units` → `assemble` → `check_vita` → `review_vita` as
ordinary steps. No second scheduler: the batch runner above runs the units.

- **`builtin:run_plan_units@1`** (on request). It reads the plan a `review_output` step of
  the same Run confirmed (the frozen plan, E-1). Input `workflow`: the exact unit Workflow,
  as a pinned `item` selector, so repinning, the process graph and lifecycle checks read
  it (a tool parameter is no reference, ADR-0032 D8). Optional input `intent` (text): every
  unit's Run starts with it as its Workflow input `intent` (R4), stored once on the batch
  as `child_inputs`. It starts, or finds again, the one batch keyed by Run, unit Workflow,
  plan digest and those inputs (`batches/domain/parent.py`), each unit a child Thread
  (sub-Run).
  Outputs: `units` (item_refs: each unit's final output entry, labelled with its unit) and
  `run` (`dmw-batch-run/1`: the batch, each unit's sub-Run and output, the pilot).
- **Waiting.** The step's turn stays open while its batch runs. The tool hands the turn's
  claim to the batch (`parent`: Run, turn, fencing token). Each batch round renews the
  lease with that token. Once the batch is final, the batch records the turn's result
  with it: the outputs when every unit is done, a failure naming the units otherwise.
  After a stop, the existing take-over runs the tool again under a newer claim. It finds
  the same batch and links it, or returns its result. So a resume reaches the same child
  Threads, and no completed paid call is made again. Running the step again after a
  failure retries only the failed units. Cancelling the step cancels its batch.
- **One decision for a vita in one unit.** In a batch a step runs, a unit holding only
  whole vitae skips its own human steps ("review at the end"), so `review_vita` decides it
  once. The parts of a split vita keep their reviews.
- **Currency.** A part is current while it is its unit's final output, made from current
  earlier parts (`stale_units`). `assemble_vita_abox@1` now takes parts from this Run's
  sub-Runs too, and counts a stale part as missing (`stale_units` in `dmw-abox-batch/1`).
  It also outputs the assembled statements as `abox` (`instance_data`), for `check_vita`.
  Its `vita` may be left out for a plan with one plannable vita.
- **Acceptance.** `decide_results` may read an assembled vita (`item`). It claims and
  decides every part with the one answer. Accepting needs a complete assembly whose parts
  are still current at the decision. A part whose own review the batch left to the vita
  review is reviewed there.
- **The Run's selection as a scope.** `{"selection": "bound"}` freezes the whole documents
  of the entries the Run was started on, once each (in reference order, as for every
  scope), or its subject's document when it selected none. So `plan` plans exactly the vitae being vetted (WI-9.2).
  Module B's grammar holds it; module C resolves it beside `corpus: bound`; a batch's own
  scope refuses it, since a batch has no Run.
- **R10, large batches.** Where the project's rule `large_batch_pilot_above` is on
  (accounts.md ST-1; off by default, a member starts any batch alone), a plan with more
  plannable documents than its number runs only at a content version that passes the
  release gate (V14). It also needs a pilot: an earlier completed batch of this project's
  steps at the same unit Workflow and content version, with a result a curator accepted.
  The batch records its pilot. No release registry exists yet to ask whether a version was published, so the
  release gate stands in for it.

## As built: talk with the agent (F105; 2026-10-28)

Built provisionally, awaiting acceptance. Johannes's decision (F105 as corrected,
[his words](../sources/johannes-intent-2026-10-27-frontend.md#talk-with-the-agent-after-any-review-step-f105)):
a general step that attaches to an earlier agent step and its review, feeds the review's
changes and a prompt back to the same agent thread, and asks for a new output for the
reviewed item, after any review step.

- **TA-1 · The talk step kind.** `dmw-step/2` gains `kind: "talk"`
  (`content/process/talk_steps.py`; `dmwp:TalkStepDefinition`): name, description and a
  pinned prompt whose placeholders are exactly `changes` and `request`, its declared inputs
  (both text). It gives no output of its own and pins no tools: those of the reviewed agent
  step apply, so one talk step fits any review. The library ships "Talk with the agent".
- **TA-2 · Attachment.** Every review response (the common review part, W-11) may name a
  talk step (`talk`, `dmwp:offersTalk`; E2 of the workflow design proposal, 2 Nov, and its
  0.8, O1). The agent step it talks with is the one whose output the reviewed input derives
  from: the output it is wired to, or, where tool steps (consolidate, check) stand between,
  the agent output those tool turns read, as each recorded its inputs
  (`talk_turns.reviewed_agent_turn`). A person's answer or a fork point's result ends that
  trace. A talk step is never placed in a Workflow (a definition rule; the placeable-step
  listing leaves it out): a sequence step would hold the Workflow until skipped, and the
  talk is wanted instead of confirming. The library's reviews of agent output (annotations,
  extraction, instance data) offer it. A review request offers its talk only when exactly
  one agent turn made what it reviews: none for a tool's or a fork point's result, none when
  two agent steps feed it.
- **TA-3 · The run.** While the review waits, the person sends their edited result and a
  request (`POST /threads/{id}/talks`). The talk is a run of the reviewed agent step: the
  waiting review is withdrawn (RF-03), the step's output updates, every later step reopens,
  so the tool steps between it and the review (consolidate, check) run again on the new
  output, and the review asks again with what they made (D22 (1)). An answer to the
  withdrawn request is refused, so only the revision that was checked is decided. In a
  change-set review the person's edits are the commits module B saved on the change set,
  which B checks at the new head: the talk names the change set at its current head, refuses
  an older one (`content_version_conflict`), and its prompt lists B's item changes since the
  head the review showed (`project_change_sets.changes_between`). The turn records `talk` (`TalkUse`): the talk step, the review, the
  earlier turn, the reviewer's edit, the request and how the session continued. Its tools,
  output contract, skills, limits and agent setup are the earlier turn's; its prompt is the
  talk step's, filled with what the review changed (`threads/preparation/review_changes.py`:
  against what the review showed: annotations by span, instance data by statement, a change
  set's saved commits item by item, other outputs whole; deterministic, no
  model summary, E-3) and the request. A talk never owes an output (M8 F1, 2 Dec): one that
  ends with an answer only, such as a question back, leaves the step done with the result it
  had (`path_view.fold_path`), and the review asks again on that result, showing the request
  and the agent's answer. That talk then stands for the agent turn
  (`reviewed_agent_turn`), so the next talk continues its session.
- **TA-4 · The session.** It follows the earlier turn's:
  - a step in the Thread's session talks in that session, chosen as for any step (T-5);
  - an isolated step's own session is **resumed**: `{mode: "resume", key, resumes}` names
    the earlier session key, when the same agent ran it on the PC the Thread is attached to.
    The connector journals each session key's agent session ID (processes.md E-2) and
    reopens it in the same working folder with ACP `session/resume`, or `session/load`
    (its replay reaches no turn), as that adapter's `initialize` advertises. Claude Code's
    adapter 0.93.0 and Codex's 2.2.2 both advertise both (28 Oct). The session closes after
    the turn, as an isolated one does;
  - otherwise it is **rebuilt**: a new isolated session gets the earlier exchange (each
    earlier turn's own prompt, answer and result, `earlier_exchange@1`), then the talk. A
    resume the connector refuses before any provider contact (`agent_session_unavailable`:
    no journal entry, an agent that offers neither, or one that refuses the ID) comes back
    once as the same talk, rebuilt (the T-5 retry, carrying the talk). API-key routes keep
    no session after an isolated turn, so they are rebuilt at once.
  The log says which: "In the agent's own session", "In the Thread's session", or "The
  agent's session couldn't be continued; it was given the earlier exchange instead."
- **TA-5 · Batches.** Each item runs in its own child Thread with its own isolated session
  key, so a talk on an item resumes that item's session; no adapter process is held while
  items wait for review.
- **TA-6 · From the chat** (Johannes, 25 Nov 14:16, "why is that not possible for the agent
  by default"). While a review that offers a talk waits, a reply may call the DMW tool
  `correct_reviewed_result`, whatever other reply tools the Run has, unless its route is
  reported to lack tool calls; the turn note says when. Once the reply has ended, the runner
  requests that review's talk, the messages the call named verbatim as its request, planned as
  their own talk is (`turns/talk_plans.planned_talk`), with its checks for that person on the
  Run as it then is: one submit path, one proposal path. The named messages must be the
  person's own, covered by the reply and newer than the review. A reply
  that only answers calls nothing, and the review keeps waiting. Anything that opens a turn
  or answers or asks a person step first ends the hand-over (`domain/path_corrections.py`).
  Chosen over giving the reply the step's submit tool, which would be a second way to record
  the step's output, and over making every message the talk, which would rerun the step for
  a plain question. Built provisionally, awaiting acceptance.
- **TA-7 · Try again.** Running a step again whose latest attempt was a talk that failed
  runs that talk again (`turns/talk_plans.failed_talk`), from the step's Try again and from "Try
  with DMW only", which rebuilds it in a new session with DMW's setup. The renewed review
  shows the question and the agent's answer first, whatever it reviews (`WaitingStepView`).
- **TA-8 · Correct a statement** (Johannes, 25 Nov 15:16, N-A, "Yes!"). On a result waiting
  for acceptance whose review offers a talk the viewer may start, a chosen statement's action
  is "Korrektur anfordern", not "Frage stellen": it opens that talk begun with the
  statement's words (`chatReferences/statementCorrection`). A selection's question still
  goes to the chat, whose box then says it holds a question. The chosen action, the talk
  opened or the chat holding a question, is outlined in the theme's red (Bärbel's session,
  26 Nov: the two former names, "Mit dem Agenten korrigieren" and "Im Chat fragen", read as
  contradicting each other).
- **Rejected:** keeping isolated sessions alive for a later talk (one adapter process per
  waiting item, lost on a connector restart; E-5 says isolated steps reuse processes, never
  sessions), and "Run again with a note" (his "No", F105).
