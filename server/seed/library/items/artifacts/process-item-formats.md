<!-- dmw-artifact/1 -->
<!-- item_id: 01a15806-d722-75c5-a78e-28c59ae9f530 -->
<!-- name: Process item formats -->
<!-- description: The exact formats of DMW's process items, for agents and people who read, validate and propose them. -->
<!-- media_type: text/markdown -->
<!-- schema: markdown -->

# Process item formats

The dmw-authoring skill bundles this reference. It describes every process item as `read_process_item` shows it and `validate_definition` checks it. When in doubt, read an existing item of the same kind and change a copy.

## References

- **Pinned:** `<item id>@<version>`, for example `01a153ae-…@3b18e5…`. Steps pin prompts, tools and skills; Workflows pin steps and sub-Workflows; skills pin bundled tools.
- **Floating:** `{"item": "<item id>"}`: the item as of the Thread's bound content version. Used for data: label lists, artifacts, ontology modules.
- **Pinned selector:** `{"version": "<item id>@<version>"}`: data at one exact version.
- Names inside a definition (placeholders, input slots, step keys, tool inputs and parameters) are lowercase words joined by `_`.

## Prompt (`dmw-prompt/1`)

Three header lines, one empty line, then the Markdown body, kept byte for byte.

```
<!-- dmw-prompt/1 -->
<!-- item_id: … -->
<!-- name: Annotate an entry for modelling -->

… {document} …
```

`{name}` is a placeholder; every placeholder needs exactly one source in the step. `{{` writes a literal `{`. No logic: no conditions, no loops.

## Step (`dmw-step/2`)

One JSON format with `kind` `agent`, `human` or `tool`. All fields are required; write `null` or `[]` where a field does not apply. A project's copy of a library step also has `derived_from`, the exact step versions it was derived from; leave it out otherwise.

**Agent step:** `name`, `description`, `prompt` (pinned), `placeholders` (each `{"source": "selector", "selector": …}` or `{"source": "input", "input": "<slot>"}`), `inputs` (slot → `{"accepts": [value kinds], "required": true|false}`), `skills` (`[{"skill": <pinned>, "use": "offered"|"requested"}]`), `tools` (`{"dmw": [MCP tool names], "item_tools": [], "skill_servers": []}`), `output`, `session` (`{"mode": "thread"|"isolated"}`), `context_compaction` (`{"method": "none"|"fit_to_budget", "version": 1, "parameters": {…}}`), `requirements` (`[{"capability": "tools", "equals": true}, {"capability": "context_tokens", "at_least": 32000}]`), `limits` (`null`, or `timeout_seconds`, `maximum_tool_rounds`, `maximum_tool_runs`).

Outputs: `{"kind": "text"}`; `{"kind": "annotations", "label_list_placeholder": "labels", "required": true}` (submitted with `submit_annotations`); `{"kind": "change_set", "allowed_item_kinds": […], "required": true}` (proposed with `propose_change_set`).

**Human step:** `name`, `description`, `instructions` (Markdown for participants), `inputs`, `response`: `{"kind": "text"}`, `{"kind": "choice", "options": [{"key", "label"}]}` or `{"kind": "review_output", "input": "<slot>", "comment": "optional"|"required"}`.

**Tool step:** `name`, `description`, `tool` (pinned tool, or `builtin:run_checks@1`), `inputs` (tool input → source, exactly the tool's inputs), `input_slots`, `parameters` (values for the tool's parameters; omitted ones take the tool's default), `propose` (`null`, or `{"output", "as": {"kind", "item", "name"}, "title"}` to propose an output as an item), `requirements`, `limits`.

**Selectors:** `subject_text@1` (`scope`, `render`: `plain`|`numbered_segments`), `label_list@1` (`label_list`, `include_guidelines`, `include_examples`: `all`|`matching_subject`|`none`), `ontology_terms@1` and `@2` (`term_kinds`, `modules`, `filter`, `render`; `@2` adds `annotation_properties`; `@3` adds `annotation_properties_from`), `competency_questions@1` (`tags`, `include_sparql`), `item@1` (`item`). As tool inputs they render as values: `text_units`, `item`, `term_cards`.

`ontology_terms@3` renders the same text as version 2. Its optional `annotation_properties_from` is an item selector (`{"item": "<artifact id>"}`) naming a `dmw-term-properties/1` artifact. It adds every role's IRIs, once each, after its own `annotation_properties`, and records the artifact version it read. Leave `annotation_properties_from` out when unset.

`item@1` (`{"kind": "item", "version": 1, "item": {"item": "<id>"}}`) reads any artifact. As a placeholder, a Markdown artifact renders as its text. As a tool input, it arrives as an `item` value with the item's `content`.

A step's `parameters` are fixed per step version. They hold only values that are the same for every project. A value that differs per project comes from a data item through a selector or binding.

**Output parts** later steps bind to: agent `answer`, `result`; human `comment`, `choice`, `result`; tool steps: each tool output by name, plus `result` when the step proposes.

## Workflow (`dmw-workflow/2`)

`name`, `description`, `structure` (`{"kind": "sequence"}`), `steps`, `exports`, `derived_from` (`null`, or the exact Workflow versions it was derived from).

- A step use: `{"key", "step": <pinned>, "role": "main"|"input", "start": "automatic"|"on_request", "input_bindings": {"<slot>": {"from_step": "<earlier key>", "part": "<part>"}}}`.
- A sub-Workflow use: `{"key", "workflow": <pinned>, "role": "input"}`. Its `exports` are its parts here.
- `exports`: `{"<name>": {"from_step", "part"}}`.
- `start` is the author's choice: `automatic` steps may spend money unasked.
- The material a Workflow works on, a document, a segment or selected corpus entries, is the Run's subject, which the start form asks for with the document picker. A step reads it through a placeholder with the `subject_text` selector, which gives the step the input `subject`. A slot in a step's `inputs` takes value kinds only, never a document.
- `declared_inputs`: values a person gives at the start for a step input. Each is `{"name", "label", "description", "accepts": [{"type": "<type IRI>", "many": true?}], "required", "default", "destination": "<step key>.<input>"}`; `destination` is the step input it fills. A required step input that no earlier step's part and no declared input fills is a problem `validate_definition` reports. "Annotate the entry" is a library Workflow that starts from a document: read it for a working example.
- `lifecycle` (optional; left out means active): `{"state": "draft"|"active"|"deprecated"|"retired"|"withdrawn", "reason", "replaced_by"}`. Other definitions hold the same field; prompts, skills and text artifacts hold it as the header lines `lifecycle`, `lifecycle_reason` and `replaced_by`.

## Tool (`dmw-tool/1`)

One script. Its first comment block, between `// /// dmw-tool` and `// ///`, holds TOML: `format`, `item_id`, `name`, `description` (one sentence), `runtime` (`node`), `model_use` (`none`), then `[inputs.<name>]` (`accepts`, `required`), `[parameters.<name>]` (`type`: `boolean`, `integer`, `number`, `string`, `enum`; `default`, bounds or `pattern` or `values`), `[outputs.<name>]` (`kind`), `[limits]` (`timeout_seconds`, `memory_megabytes`, `output_megabytes`). The code may import only Node's built-in modules and `./dmw-tool-sdk.mjs` (`readRequest`, `writeResult`). A tool runs only after a person merges it.

## Skill (`dmw-skill/1`)

Header lines `name` (lowercase words joined by `-`), `description` (one sentence), then `file:` lines (`references/x.md = artifact <item id>` or `scripts/x.mjs = tool <pinned>`), one empty line, then the Markdown body: imperative steps, when to stop, rules.

## Artifact (`dmw-artifact/1`)

Markdown (`media_type: text/markdown`, `schema: markdown`, optional `derived_from:` lines) or JSON (`format`, `item_id`, `name`, `media_type`, `schema`, `derived_from`, `content`), for example the abbreviation table with schema `dmw-abbreviation-table/1`.

`dmw-term-properties/1` is an `application/json` artifact with `schema: "dmw-term-properties/1"`. Its content is `{"roles": {"<role>": [IRI, ...]}}`: 1 to 20 roles and at most 50 distinct IRIs. DMW checks only the shape; the role names belong to the tool that reads it.

## Label list (`dmw-label-list/1`)

JSON: `name`, `description`, `labels`: each `key`, `name`, `description`, `guidelines`, `examples`, `ontology_terms` (IRIs). A new label needs its ontology terms.

## Value kinds

`text`, `choice`, `annotations`, `change_set`, `text_units`, `item`, `item_refs`, `term_cards`, `check_report`, `derived`. A binding is valid only if the slot accepts the part's kind.
