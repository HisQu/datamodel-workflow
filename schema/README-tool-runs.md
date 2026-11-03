# Tool runs and processes as data: WP0 contract

Status: **WP0 is complete** (2026-10-20). The connector, web and seed agents can generate
from these files. Design: [processes.md](../docs/components/processes.md), plan:
[processes-build-plan.md](../docs/components/processes-build-plan.md).

## Connector protocol (feature `tool_runs/2`, 3 Nov 2026)

`tool_runs/1` (inline inputs by content kind, `ToolTurnStart`, `ToolTurnFinished`) is
retired; a connector without `tool_runs/2` gets no tool turn (connector-protocol.md, "As
built: the tool-agnostic connector").

- Regenerate with `npm run protocol:generate` in `connector/` (it runs
  `uv run --directory ../server dmw-export-schemas ../schema`).
- Feature names may carry a version: `FeatureName` is `^[a-z][a-z0-9_]{0,62}(/[1-9][0-9]{0,5})?$`.
  The connector lists `tool_runs/2` in `auth.response.features`; the server answers with
  the agreed features in `connection.welcome.features` and sends tool runs only then.
- `turn.start` payload is `TurnStart` (agent) **or** `ToolRunStart` (tool run), told apart by
  the required `run` field. Route `{kind: "tool_runtime", runtime: "node" | "python"}`.
- `run` holds the tool file, the server's tool SDK (`sdk`: version and files, each named
  `dmw_…` or `dmw-…`, `.py` or `.mjs`), `request.json`'s text (`dmw-tool-request/2`, written by the server for its
  SDK), the declared outputs (an `upload` declaration or none; no kind), the limits, the
  workspace files to copy and the file sets. The connector writes `run.json` (`dmw-run/1`,
  `run-file.schema.json`) and one listing per file set (`staged-file.schema.json`); the tool
  reads all of them only through the SDK.
- `turn.finished` payload is `TurnFinished` (agent) **or** `ToolRunFinished`, told apart by
  the required `run_report` field: each output's `{value, digest}`, the runtime identity with
  `sdk_digest`, `memoized`, `usage` and `input_files`. A failed run names its problem:
  `tool_timed_out`, `tool_failed`, `tool_output_too_large`. A refusal by the PC owner's
  profile is `turn.rejected` with `item_tools_denied` (not retriable). Under the PC's
  `approval` `ask_in_app`, a tool version or SDK its owner has not approved yet is
  `turn.rejected` with `tool_consent_required` (retriable; connector.md TA-6). `turn.start`
  names the version's author and reviewers in `provenance`, and the PC's `approval`, outside
  `run`, so `input_digest` covers neither.
- Digests: `input_digest` is the JCS (RFC 8785) SHA-256 of `run`; each output's `digest` is
  the JCS SHA-256 of its `value`; `run_digest` is the server's memo key. `sdk_digest` is the
  JCS SHA-256 of `{file name: "sha256:<its bytes>"}`. A file set's digest is `sha256:` over
  each entry's RFC 8785 form and a line feed (`file-set-page.schema.json`). Numbers follow
  ECMAScript (`1.0` → `1`), so `JSON.stringify`-based JCS gives the same bytes.
- `ToolFile.blob_id` is the Git blob ID (SHA-1 of `blob <length>\0<bytes>`) of `text`'s
  UTF-8 bytes; check it before running.
- Examples: `connector-protocol/examples/turn.start.tool_run.json` and
  `turn.finished.tool_run.json` (true digests). Every example validates with Ajv 2020 strict.

## Python tools, workspace files and uploads (2026-10-19)

- Runtime `python` (`ToolRuntimeKind`), `ToolFile.file_name` `<name>.py`. The runtime
  identity adds `environment_digest` (`sha256:` of the tool environment's lock file;
  `null` for Node).
- An input the server marks `workspace_file` in `request.json` names a path relative to the
  host's workspace. The connector reads the file only with the profile's
  `item_tools_workspace` (else `turn.rejected` `workspace_access_denied`), copies and hashes
  it, and reports `run_report.input_files: {input: {path, sha256, size_bytes}}`. A missing
  file: `tool_input_unavailable`.
- An output declared with `upload` (`{field, media_type, maximum_bytes}`; a corpus import's
  `documents`) goes to `ToolRunStart.output_upload`, `{url, token}` (outside `run`, so the
  input digest stays stable across attempts). The tool writes `{"file": <path under out/>}`
  in the field; the connector PUTs the file to `<url>/<output>` with `Authorization: Bearer
  <token>`, gets `{sha256, size_bytes}`, and puts that into the value. Failure:
  `tool_output_upload_failed`. An environment that cannot be installed:
  `tool_environment_failed`. A local model the tool names that could not be fetched to the PC
  (feature `tool_model_provisioning/1`; its bytes arrive as `model_download` progress):
  `tool_model_unavailable`.

## Item formats (module B, `server/src/dmw/content/process/`)

| Kind | Path | Format | Parser |
|---|---|---|---|
| tool | `tools/<shard>/<id>.mjs` or `.py` | `dmw-tool/1`: `// /// dmw-tool` … `// ///` (Python: `# `) TOML header, then code; a Python tool's code starts with its pinned PEP 723 `# /// script` block | `tools.parse_tool` |
| skill | `skills/<shard>/<id>.md` | `dmw-skill/1`: line header, `file:` lines, empty line, body | `skills.parse_skill` |
| artifact | `artifacts/<shard>/<id>.md` or `.json` | `dmw-artifact/1`; Markdown with `media_type`, `schema`, `derived_from` lines, or canonical JSON | `artifacts.parse_artifact` |
| step | `steps/<shard>/<id>.json` | `dmw-step/2` (`/1` still read) | `definition_files.parse_definition` |
| workflow | `workflows/<shard>/<id>.json` | `dmw-workflow/2` (`/1` still read) | `definition_files.parse_definition` |

`definition_files.parse_definition(bytes)` reads every process kind. The API content
models (`ItemContent`) are in the OpenAPI document (`npm run api:generate` in `frontend/`).

Decisions the seed and web work can rely on:

- Tool header `[inputs.*]` and `[parameters.*]` may be absent (empty); `[outputs.*]` (at
  least one) and `[limits]` (all three) are required. Optional `description` on inputs,
  parameters and outputs.
- `dmw-step/2` agent step: `skills: [{skill: VersionRef, use: offered|requested}]`,
  `tools: {dmw, item_tools, skill_servers}` (`agent_skills` is gone; `/1` files drop it),
  `requirements: [{capability, equals} | {capability, at_least}]` with keys `text`,
  `reasoning`, `tools`, `skills`, `image_input`, `context_tokens`; `limits` adds
  `maximum_tool_runs`. Skills, DMW tools, item tools or a structured output need
  `{capability: "tools", equals: true}`.
- Tool step: `{kind: "tool", name, description, tool: VersionRef | "builtin:<name>@<n>",
  inputs: {<tool input>: {source: selector|input, …}}, input_slots, parameters,
  propose: {output, as: {kind, item: ItemSelector | "new", name}, title} | null,
  requirements, limits: {timeout_seconds, memory_megabytes, output_megabytes} | null}`.
  Its parts are the tool's output names, plus `result` (the change set) when it proposes.
- **Annotation destination (Q-43), new required field:** an agent step's annotations
  output is `{"kind": "annotations", "label_list_placeholder", "required", "destination":
  "content_change_set" | "knowledge_data"}`. `content_change_set`: when the turn
  completes, the server proposes the submitted set as an artifact (`schema:
  dmw-annotation-set/1`, `derived_from` = content version, document, label list) in a
  change set, origin the `step_output` entry; module D's handoff skips it (and skips a
  human review of it). `knowledge_data`: the K-1 handoff to module D, as before.
  `dmw-step/1` files read as `knowledge_data`. Set `content_change_set` on the modelling
  `annotate` step and `knowledge_data` on `extract-knowledge`.
- Content annotations a tool outputs (`annotations` outputs of tools) must be proposed, as
  an artifact (Q-43).
- `dmw-workflow/2` step: `{key, step, role, start, input_bindings}` or a sub-workflow
  `{key, workflow, role}`. `exports: {name: {from_step, part}}`. A binding's `part` is any
  part name (a tool output name, or a sub-workflow's export). Flattened keys are
  `<outer>.<inner>`.
- Selectors rendering values for tool inputs: `subject_text@1` → `text_units` (one unit per
  document or segment, `unit` = its reference); `label_list@1` → `item`; `item@1`
  (`{kind: "item", version: 1, item: ItemSelector}`) → `item`, text form of a Markdown
  artifact is its Markdown; `ontology_terms@2` → `term_cards`, with
  `annotation_properties: [IRI]` (default `[]`).
- `ItemValue` is `{ref, kind, content}`; `ref` is `null` (or absent) for an item a tool made
  and a step proposes as new.
- Built-in `builtin:run_checks@1`: input `change_set` (accepts `change_set`), output
  `report` (`check_report`).

## Thread entries of tool turns (for WP7b; in `openapi.json` and `thread-live/`)

- `tool_turn_requested`: `{turn_id, step_key, step, based_on_entry, route: {kind:
  "tool_runtime", runtime} | {kind: "built_in"}, permission_profile, run: {tool,
  tool_name, model_use, model: {location, id, revision, dimension} | null, parameters,
  inputs: {name: {kind, value, digest}}, outputs: {name: kind}, limits, run_digest},
  versions_used, proposes, requested_by}`. `model` is an embedding tool's model; it is
  part of `run_digest`.
- `step_output` per output: `part` = the output's name, `output: {output_kind: "value",
  value_kind, value, digest}`; a proposal adds `part: "result"` with `{output_kind:
  "change_set", change_set_id, head}` (link it to Reviews).
- `tool_turn_finished`: `{turn_id, request_entry, outcome, output_entries, runtime:
  {runtime: "node" | "python" | "built_in", version, sdk_version, environment_digest,
  model} | null, memoized, usage,
  provider_contact, problem, connector_id, started_at, finished_at, reported_by}`.
- A refused unreviewed tool is a `problem` entry with code `tool_not_reviewed` and
  `concerns.step_key`; nothing is requested.
- `turn_requested` (agent) gains `skills: [{skill, name, description, use}]`.

## For the Workflow view (WP7a), confirmed against the server models

- `dmw-workflow/2` step: `{key, step: VersionRef, role: "main"|"input", start,
  input_bindings}` or a sub-workflow `{key, workflow: VersionRef, role}` (no `start`, no
  `input_bindings`: its inner steps have their own). Top-level `exports: {name:
  {from_step, part}}`. Flattened keys are `<outer>.<inner>`; an inner step's role is
  `input` when any sub-workflow around it is.
- `dmw-step/2` tool step: `tool` (VersionRef or `builtin:<name>@<n>`), `inputs` (map of
  `PlaceholderSource`: `{source: "selector", selector}` or `{source: "input", input}`),
  `input_slots`, `parameters`, `propose` (`{output, as: {kind, item, name}, title}`),
  `requirements`, `limits`. Value selectors carry an `ItemSelector`: `label_list.label_list`,
  `item.item`, `ontology_terms.modules[]`; `{item: <id>}` floats, `{version: <ref>}` pins.
- `GET /api/content/items/{ref}` for an `artifact` adds `made_by: {change_set_id, thread,
  workflow, origin_entries} | null`: the merged change set that brought the version and
  the Workflow version its origin Thread follows. Other kinds: `made_by` is `null`.
- `GET /api/projects/{p}/content/items/by-id/{item_id}?version=<commit>` resolves a
  floating `ItemSelector` to an `ItemVersionBody` at that model version (latest without
  `version`).
