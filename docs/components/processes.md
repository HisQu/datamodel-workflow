# C-B4 · Processes as data: tool steps, tools, skills and artifacts

Status: proposed, 2026-10-20 · Owners: module B (item kinds, validation), module C (runs),
the connector (tool runtime, skill delivery), the MCP endpoint (agent access) ·
Revises [workflows.md](workflows.md) and [ADR-0008](../adr/0008-steps-and-workflows-as-pinned-definitions.md)

Johannes made this the MVP acceptance criterion: the whole v1 development workflow
modelled as processes, plus the SHACL and consistency layers, and being able to talk
with the agent about it and change it as data
([2026-10-20](../sources/johannes-intent-2026-10-20.md#verbatim)). This document fixes
the process data model. Related documents:
[vector-search.md](vector-search.md) (scopes, embedding, few-shot selection),
[capabilities.md](capabilities.md) (discovered LLM capabilities),
[v1-workflow-as-processes.md](v1-workflow-as-processes.md) (the v1 workflow as seed data,
the acceptance target) and [processes-build-plan.md](processes-build-plan.md) (the day
plan).

Why a new document: workflows.md specifies the four M3 kinds and is near 500 lines. This
adds three item kinds, a third step kind, a runtime on the connector and a view.
workflows.md stays valid; where this document changes it, it says so.

## Responsibility

Let a team describe every part of its development process as versioned items (agent,
human and tool steps, the tools and skills they use, the artifacts they produce), run
those items exactly as recorded, and change them through the same review as the ontology.

## Satisfies

FR-WF-1 to 6, FR-THREAD-9, FR-MODEL-7, FR-CONN-3, FR-CONN-5, FR-CONN-6, FR-VERSION-1, 3, 4;
NFR-2 to 4, NFR-10, NFR-12, NFR-13, NFR-16. Johannes's answers of 2026-10-20 on ADR-0008,
Q-44 (skills), Q-45 (no hardcoded capabilities), Q-43 (artifacts bound to the ontology
version), local-first and efficiency (ADR-0007 and ADR-0010 answers), and the haiu
replacement.

## Concepts

| Term | Meaning |
|---|---|
| **Process** | A Workflow and everything it pins. "Process" is the umbrella word; the item kind stays `workflow`. |
| **Agent step** | An LLM turn on the host's connector (W-3). Unchanged, plus skills (P-9). |
| **Human step** | A participant's answer (W-11). Unchanged. |
| **Tool step** | Runs one tool version on frozen inputs, with no agent and no prompt (P-1). |
| **Tool** | A versioned script with a declared interface: inputs, parameters, outputs, runtime, limits, embedding model use (P-2). An **item tool** lives in project content; a **built-in tool** ships with DMW (P-3). |
| **Skill** | A versioned instruction file in the Agent Skills format, with a one-sentence description, bundling tools and artifacts (P-8). |
| **Artifact** | A curated, versioned file that is not ontology, prompt or step: an annotation guideline, an abbreviation table (P-7). Reviewed like any item. |
| **Derived data** | Machine-made, rebuildable data such as an embedding index or an expanded text view. Content-addressed, kept on the PC, never reviewed (P-7, ADR-0018). |
| **Sub-workflow** | A Workflow used as one step of another Workflow (P-13). |
| **Derived Workflow** | A separate Workflow version made from another exact Workflow version; it shares pinned definitions and records ancestry through `derived_from` (P-16). |
| **Input process** | A sub-workflow, or the Workflow that produced an artifact, that prepares an input of the main pipeline (P-13, P-14). |
| **Tool run** | One execution of a tool step: a turn whose route is a tool runtime instead of an agent (P-6). |

```mermaid
flowchart LR
  subgraph B[Project content, Git, reviewed]
    WF[workflow] -->|pins| ST[step: agent · human · tool]
    WF -->|pins| SW[sub-workflow]
    ST -->|pins| PR[prompt]
    ST -->|pins| TL[tool]
    ST -->|pins| SK[skill]
    SK -->|pins| TL
    SK -.->|selector| AR[artifact]
    ST -.->|selector| DATA[ontology, label list, examples, artifacts]
  end
  subgraph PC[Host's PC]
    CON[connector] --> RT[tool runtime]
    CON --> AG[agent with synced skills]
    RT --> CACHE[(content-addressed cache,<br/>derived data)]
  end
  subgraph S[DMW server]
    RUN[runner, log] --> BI[built-in tools: checks]
  end
  RUN -->|turn.start| CON
```

## Decisions

<a id="p-1--three-step-kinds-one-runner"></a>

### P-1 · Four step kinds, one runner

A step definition's `kind` is one of four. The process ontology defines each as a class and
names it (`dmw-process.ttl`, PG-1); this table says how each runs and where it is placed. W-3
and W-11 link here.

| `kind` | Class (label) | How it runs | Where it is placed |
|---|---|---|---|
| `agent` | `dmwp:AgentStepDefinition` ("agent step") | A turn on the Thread's host, in an agent session or on an API-key route (threads T-4; W-3) | A Workflow's step, `automatic` or `on_request` (W-7) |
| `human` | `dmwp:HumanStepDefinition` ("person step") | A request to the Thread's participants, settled by an answer of its response kind (W-11). Some answers act on the server through the module that owns the effect: a merge, an accepted result, a release part, a memory (ADR-0026 D2) | A Workflow's step; `automatic` makes it due at once |
| `tool` | `dmwp:ToolStepDefinition` ("tool step") | A turn with a tool route: an item tool on the host's connector, a built-in in the module that owns its data (P-3, P-6) | A Workflow's step, `automatic` or `on_request` |
| `talk` | `dmwp:TalkStepDefinition` ("talk step") | A run of the reviewed agent step, in that step's own session: the agent answers the person's changes and request with a new output for the reviewed item (F105; [workflows.md, As built: talk with the agent](workflows.md#as-built-talk-with-the-agent-f105-2026-10-28)) | Never in a Workflow: any review response offers it (the common review part, `ReviewResponse`; workflows.md W-11) (`talk`; `dmwp:offersTalk`), and the person starts it while the review waits (`workflow_rules.py` refuses it as a step) |

- `dmw-step/2` adds `kind: "tool"` next to `agent` and `human`. `dmw-step/1` files stay
  readable; they are read as `/2` with no skills and their capability object mapped to
  requirements (P-9, [capabilities.md](capabilities.md#cap-5--what-a-step-requires)).
- A tool step's run is a **turn** (threads T-4): it has a `turn_requested` entry with a
  frozen input, goes through the same turn state machine, the same at-most-once journal on
  the connector (CN-12) and the same `turn_finished`. Only its route differs:
  `{tool_runtime: "<runtime>"}` for an item tool, `{server: "built_in"}` for a built-in.
  One runner, one log, one way to rerun, fork and record (V1-K1, V1-K2).
- `automatic` and `on_request` mean what they mean for agent steps (W-7). A tool step that
  calls no LLM costs nothing but time, yet the author still chooses, because a tool may
  run for minutes.

A tool step (`dmw-step/2`):

| Field | Meaning |
|---|---|
| `kind` | `"tool"` |
| `tool` | `VersionRef` of a `tool` item, or `"builtin:<name>@<version>"` (P-3). Pinned. |
| `inputs` | map tool input name → `PlaceholderSource` (W-4): a selector rendered as a value (P-6), or an input slot wired by the Workflow. Exactly the tool's inputs, no more, no fewer. |
| `input_slots` | map slot name → `InputSlot` (as W-4), for inputs wired from earlier steps |
| `parameters` | values for the tool's declared parameters; omitted ones take the tool's declared default, which is part of the pinned tool version |
| `propose` | optional: `{output, as: {kind, item: ItemSelector or "new", name}, title}`. The server proposes that output as a change set when the run completes (P-7). |
| `requirements` | capability requirements, used when the tool calls an LLM ([capabilities.md](capabilities.md)) |
| `limits` | optional overrides below the tool's own limits |

### P-2 · Tools are versioned items: one script with a declared interface

A tool is **one file**: a script whose first comment block holds its interface in TOML.
One file keeps code and interface in one version, one review card and one blob, so the
content store needs no multi-file items (content D-3) and no prompt-like cascade.

```
tools/<shard>/<item id>.mjs     JavaScript module, runtime "node"
tools/<shard>/<item id>.py      Python script, runtime "python" (second wave)
```

```js
// /// dmw-tool
// format = "dmw-tool/1"
// item_id = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a"
// name = "expand_abbreviations"
// description = "Expand known abbreviations in text units and keep a map to the original offsets."
// runtime = "node"
// model_use = "none"
//
// [inputs.units]
// accepts = ["text_units"]
// required = true
//
// [inputs.table]
// accepts = ["item"]
// required = true
//
// [parameters.case_sensitive]
// type = "boolean"
// default = false
//
// [outputs.expanded]
// kind = "text_units"
//
// [limits]
// timeout_seconds = 120
// memory_megabytes = 256
// output_megabytes = 64
// ///
import { readRequest, writeResult } from "./dmw-tool-sdk.mjs";
```

- **Header:** comment lines between `/// dmw-tool` and `///`, with the language's line
  comment prefix (`// ` or `# `), holding TOML. The server parses it with `tomllib`
  (standard library) and validates it with a Pydantic model; it never runs the body.
  Python tools also carry a PEP 723 `# /// script` block for their pinned dependencies.
- **Fields:** `name` (`[a-z][a-z0-9_]{0,62}`, unique among the project's tools at a
  version), `description` (one sentence), `runtime` (must match the file suffix),
  `model_use` (`none` or `embedding`; `completion` is reserved: a tool that writes text with
  an LLM is an agent step), `model` (required for `embedding`, absent for `none`: a table
  with `location` (`local`, or `api`, which is refused until GTA builds it), `id`, `revision`
  (the checkpoint's full commit) and `dimension`; see [As built: local embedding
  tools](#as-built-local-embedding-tools-2026-10-20)), `inputs` (each `accepts` value kinds, `required`),
  `parameters` (`boolean`, `integer` with `minimum`/`maximum`, `number`, `string` with
  `pattern`, `enum` with `values`; each with an optional `default`), `outputs` (each one
  value kind), `limits`, optional `tests` (fixtures, run in review later: Q-82).
- **Value kinds** are one closed set, shared by step parts (W-6), tool inputs and outputs:

| Kind | Value | New |
|---|---|---|
| `text`, `choice`, `annotations`, `change_set` | as W-6 | no |
| `text_units` | ordered list of `{unit, text, text_sha256, source_map}`; `unit` is a `SegmentRef`, a `VersionRef` or an IRI; `source_map` maps spans back to the original text after a transformation | yes |
| `item` | one item version: `{ref, kind, content}` | yes |
| `item_refs` | ranked list of `{ref, score}`; `ref` is a `VersionRef` or an IRI | yes |
| `term_cards` | ontology term cards (content D-15) with requested annotation properties | yes |
| `check_report` | the check contract's report (checks.md) | yes |
| `derived` | `{kind, digest, manifest}` of derived data (P-7) | yes |

- Code body: free, stored byte for byte like a prompt body (W-2). Node tools may import
  only Node's built-in modules and the run's `dmw-tool-sdk.mjs` (P-6), so they need no
  install and fetch nothing.

**As built ([ADR-0032](../adr/0032-typed-inputs-and-outputs.md) D1, D2;
2026-10-27, revised the same day, accepted that evening).** The parameter types (`string`,
`integer`, `number`, `boolean`, `enum`) mean the base data types `Text`, `Integer`,
`Number` and `Boolean`; an `enum` is text its values constrain. A tool step's declarations
derive each parameter of its pinned tool as an input of that type, kept apart from its
slots.
Its default is the step's value, else the tool's; it is required only with neither. A tool
step's run takes no input values yet; the header format is unchanged.

### P-3 · Built-in tools and item tools

| | Built-in tool | Item tool |
|---|---|---|
| Code | DMW release code, vetted with the server | a project item, reviewed by its curators |
| Name | `builtin:<name>@<version>`; the step catalogue (W-12) lists them | `VersionRef` |
| Runs | on the server, inside the module that owns the data | on the host's connector (P-4) |
| MVP set | `run_checks@1` (SHACL, competency questions, consistency, unsatisfiable classes over a change-set head or content version, through D's check contract) | the seed tools of [v1-workflow-as-processes.md](v1-workflow-as-processes.md) |

Checks stay built-in on purpose: they decide what may be merged (Q-40: inconsistency
and new shapes violations block), they need the server's repositories and engine, and their result must not depend
on whose PC ran them.

### P-4 · Where tools run

Johannes delegated this call. Constraints: LLM calls leave from users' PCs (C-3); the
server has no GPU and little memory (C-1, C-2); LLM-written code never runs unreviewed;
runs are reproducible and FAIR; "anything we can do local is better to do local".

| Option | For | Against |
|---|---|---|
| **1 Host's connector, restricted subprocess** | Embedding calls (embeddings) leave from the PC with the PC's keys (C-3). No server CPU or memory (C-1, C-2). Local-first; caches stay where the work is. Same host, journal and resume rules as agent turns. | Only while the host is online. A plain subprocess is not an OS sandbox, so review is the real boundary. Derived data is on one PC. |
| 2 Bounded server worker for pure data tools (Q-39 style) | Runs without a host; shared results. | Server memory; user-written code next to every project's data; a second execution path; embedding still needs a PC. |
| 3 WASM sandbox (WASI; Pyodide or QuickJS) | Strong isolation anywhere; would allow trial runs of unreviewed tools and a server worker. | Heavier, fewer libraries, more work than one day allows. |
| 4 The agent's own shell (native skill scripts) | Zero work. | Not recorded, no limits, bypasses review and the PC owner's tool setting. |
| 5 Server, in process | Simplest call. | Unbounded user code in the server process. Ruled out. |

**Decision (ADR-0015):** option 1 for item tools, built-ins on the server (P-3). Later
path: option 3 as a third runtime kind (`runtime = "wasm"`, same header), which then
makes option 2 safe as a bounded worker for host-less batch work (FR-DATA-2) and allows
trial runs of unreviewed tools. Option 4 stays possible only when the PC owner's profile
allows `execute`; such calls are the agent's local tool calls (CN-5), not DMW tool runs.

### P-5 · Only reviewed tool versions run

- The runner prepares a tool step only if its tool version is reachable from the project
  content's `main`. Otherwise no turn is requested and a `problem` entry says
  `tool_not_reviewed` (422). The same holds for tools bundled in skills and for agent
  calls of `run_tool`.
- A tool-building Thread (P-12) can therefore propose a tool but not run it until a
  curator merges it. Trial runs before merge come with the WASM runtime (Q-82).
- The PC owner decides whether reviewed tools run at all: permission profile setting
  `item_tools = "allow" | "deny"` per runtime (CN-8, FR-CONN-5). The shipped default is
  Q-81.
- **And whether this tool version runs on their PC** (security review H-1, Q-81 c): before
  a version runs on a PC for the first time, its owner sees the tool's name, version,
  author, reviewers, runtime and dependencies and answers once per version
  ([connector.md, consent](connector.md#as-built-consent-to-each-tool-version)). Review on
  the server and the PC owner's consent together are the boundary; the Python launcher's
  guard and Node's permission model are defence in depth.

### P-6 · The tool run

Preparation (module C, pure, as T-4) resolves every input:

1. Selectors resolve against the Thread's bindings to exact versions, as for agent steps,
   but render **values** instead of text: a selector version declares a `value` rendering
   besides its text rendering (`subject_text` → `text_units`, `label_list` → `item`,
   `ontology_terms@2` → `term_cards`, `source_scope@1` → `text_units` or `item_refs`,
   `item@1` → `item`). New selector versions, old ones unchanged (W-4).
2. Input slots bind to earlier steps' output parts (W-7).
3. The frozen input is **references plus small values**: blob IDs and digests for large
   values, inline values under `[threads.tools] maximum_inline_input_bytes`. Its digest
   and every version used go into `turn_requested`, as for agent turns.

On the connector:

```mermaid
sequenceDiagram
  participant S as Server (runner)
  participant C as Connector
  participant K as PC cache
  participant T as Tool process
  S->>C: turn.start {tool ref, runtime, input refs, parameters, limits, model identity}
  C->>C: profile allows item tools? runtime ready? journal: accepted
  C->>K: memo hit for the run digest?
  alt memo hit
    K-->>C: recorded outputs
  else miss
    C->>K: which blobs are missing?
    C->>S: fetch missing blobs (one batch, connection read token)
    C->>T: start in an empty run folder: request.json, inputs/, sdk, tool file
    T->>T: embedding tools: load the named model from model_folder(), no network
    T-->>C: out/result.json, out/files, exit 0
    C->>K: store outputs, derived data, memo
  end
  C-->>S: turn.finished {outputs or derived manifests, runtime identity, usage, memo}
```

- **Run folder:** a new empty folder under the connector's data folder holding the
  connector's launcher, the server's tool SDK, the tool file, the server's `request.json`
  (`dmw-tool-request/2`: tool, parameters, each input's value or a mark that it is a staged
  file set or workspace file, the model), the connector's `run.json` (`dmw-run/1`),
  `inputs/<input>/`, `listings/<input>.jsonl`, `out/` and `tmp/` (as built on 3 Nov,
  `tool_runs/2`, below). The tool writes `out/result.json` (`dmw-tool-io/1`) and files under
  `out/`. Deleted after the outputs are stored.
- **Node runtime:** the connector's own Node with the permission model on
  (`--permission`, read access to the run folder, write access to `out/` only; no child
  processes, workers or native add-ons) and `--max-old-space-size` from the limits. As of
  Node 24 the permission model does not govern sockets; network use is not granted by any
  declaration, and review is the boundary (verify when building; P-4's honest limit).
- **Environment:** empty except `DMW_RUN_FOLDER` and, for `model_use = "embedding"`,
  `DMW_MODEL_ENDPOINT` and a per-run token. Keys never enter the tool process: the
  loopback endpoint forwards to the step's LLM route (CN-6) and counts usage.
- **Limits:** wall time (process tree killed: `tool_timed_out`), heap, output size
  (`tool_output_too_large`), stderr capped and kept in the local log only. The one
  exception is a tool's refusal in its own words, where its runtime's launcher marks one: a
  Python tool's `SystemExit(message)` becomes one stderr line starting `DMW_TOOL_REFUSAL: `,
  and `tool_failed` carries that line alone, at most 400 characters with control characters
  made inert (E13). Node tools refuse by throwing, as a bug does, and hand on nothing yet.
- **Result:** `turn_finished` holds per output either the inline value (small) or a
  `derived` manifest and digest (P-7); the runtime identity (runtime kind and version, SDK
  version); usage of inference calls; `memoized: true|false`; `provider_contact` as for agent
  turns (`none` for `model_use = "none"`).
- **Memo:** the run digest is SHA-256 over the canonical JSON of tool `VersionRef`,
  runtime identity, parameters, input digests and, for embedding tools, the embedding model
  identity. A memo hit returns the recorded outputs without running. Built-in tools are
  memoised on the server by the same digest.

### P-7 · What a tool step produces: values, proposals and derived data

| Output | Where it lives | Reviewed | Example |
|---|---|---|---|
| Small values | the Thread log, `step_output` with part `result` per output | no; a later human step can review it | few-shot selection (`item_refs`), a check report |
| Proposed items | a change set in project content, then Git on merge | yes, by curators | the annotation guideline, an abbreviation table |
| Derived data | the host's PC cache, by digest; manifest in the log | no; rebuildable | an embedding index, an expanded text view |

- **Artifact item kind** (`dmw-artifact/1`, ADR-0018): `artifacts/<shard>/<item id>.md` for
  text (W-2-style header: format, item ID, name, `media_type`, `schema`, then the body) or
  `.json` for structured content (canonical JSON: `format`, `item_id`, `name`,
  `media_type`, `schema`, `derived_from`, `content`). `schema` names a known content
  format such as `dmw-abbreviation-table/1` or `markdown`. `derived_from` lists the exact
  versions it was made from (the guideline's content version and label list version), so
  "bound to the ontology version" (Q-43) is part of the item version, and the conflict
  check sees the IRIs it uses.
- **Proposing:** a step's `propose` names an `item` output. When the run completes, the
  server opens a change set (author: the host; origin: the `turn_finished` entry, as R-8)
  with a create or replace edit; the step's `result` is that change set at its head. A
  rerun with the same output proposes nothing new (equal blob).
- **Derived data** (ADR-0018): stored on the host's PC as
  `<data folder>/derived/<digest>/` with `manifest.json`. The manifest names the tool
  version, runtime identity, input digests and embedding model identity. Its digest is the identity.
  The bytes are a cache: a PC that lacks them rebuilds them from the manifest's inputs.
  Uploading derived data to a shared server store is later (Q-83).

### P-8 · Skills are versioned items in the Agent Skills format

Johannes (Q-44): "A skill is a small markdown file to give instructions witha short one
sentence max long description just like in the MCP", plus scripts and tools the skill
calls.

```
skills/<shard>/<item id>.md      dmw-skill/1
```

```markdown
<!-- dmw-skill/1 -->
<!-- item_id: 0192f0e1-7b1e-7c4d-9b1a-3f5e6d7c8b9a -->
<!-- name: ontology-lookup -->
<!-- description: Find the ontology classes and properties a text needs by looking them up step by step. -->
<!-- file: references/conventions.md = artifact 0192f0e2-… -->

# Ontology lookup
...
```

- **Header lines:** format, item ID, `name` (Agent Skills rules: 1 to 64 characters,
  lowercase letters, digits and single hyphens, no hyphen at either end), `description`
  (one sentence, at most `maximum_skill_description_characters`, below the spec's 1024),
  then zero or more `file:` lines. A file line maps a relative path under `scripts/`,
  `references/` or `assets/` to `tool <VersionRef>` (pinned: tools are definitions, W-5)
  or `artifact <ItemSelector>` (floating or pinned: artifacts are data, resolved against
  the Thread's bindings and recorded). Then one empty line and the body, stored byte for
  byte.
- **Rendering** (`skill_rendering@1`, pure): the folder `<name>/` with `SKILL.md`
  (frontmatter `name`, `description`, `metadata: {dmw-skill: "<id>@<blob>"}`, then the
  body), the bundled files, and for each bundled tool a generated section "Tools" saying
  to call it through DMW's `run_tool` (P-10). The rendered folder's digest is recorded in
  the turn. It passes the Agent Skills reference validator.
- **Why this shape:** line-based like prompts, so diffs read well in DMW and on a Git
  mirror; one file per item, so the store is unchanged; compatible with Claude Code,
  Codex and other harnesses after rendering.

### P-9 · How a step offers skills, and how much freedom the agent gets

An agent step (`dmw-step/2`) gains:

| Field | Meaning |
|---|---|
| `skills` | list of `{skill: VersionRef, use: "offered" or "requested"}`. `offered`: the agent sees the description and decides. `requested`: the turn note asks the agent to use it; whether it read the skill is recorded. |
| `tools.dmw` | server MCP tools, as W-3 |
| `tools.item_tools` | tool `VersionRef`s the agent may run itself through `run_tool` |
| `tools.skill_servers` | as W-3 (MCP servers configured on the connector) |
| `limits.maximum_tool_rounds`, `limits.maximum_tool_runs` | how much the agent may do in one turn |

`tools.agent_skills` (local skill names, Q-44 option (a)) is dropped: a step depends only
on versioned items. Freedom has four dials, all in the step version: which skills and
tools are visible, `offered` versus `requested`, the call budgets, and whether the output
contract lets the agent propose tools or skills at all (P-12).

In free conversation the Thread's settings name `reply_skills`, and a message may mention
a skill as `/<name>` to request it for the next reply turn, if it is in that list.

### P-10 · How skills reach the agent: a synced folder, and DMW's MCP

Both, chosen per route from discovered facts ([capabilities.md](capabilities.md)):

1. **Synced folder (native skills):** built 1 Dec as the Run's box's skill folder
   ([threads.md T-3c](threads.md#t-3c--a-runs-box-on-its-host)): the connector fetches the
   turn's skills with the session's MCP token and writes them where the harness loads
   them; on such a host the MCP reads below are not offered. As first specced: for a new
   session the connector renders the
   session's skills into the agent's skill folder before `session/new`. The folder is
   configuration per agent in `connector.toml` (`skills_directory`, relative to the
   session's working folder or the dedicated profile), never a path in code, because
   harnesses move it (Claude Code `.claude/skills/`, Codex `.agents/skills/` or
   `$CODEX_HOME/skills/` depending on version). The agent's own progressive disclosure
   applies. The set is the union of the Thread's step skills and `reply_skills`, fixed
   for the session so `continue` stays possible (P-15); isolated sessions get exactly
   their step's skills.
2. **DMW's MCP (every route, always on):** `list_skills` (names and descriptions allowed
   in this turn), `read_skill` (the rendered `SKILL.md`), `read_skill_file`. This works
   for the API-key route and for any agent that does not load skill folders. Per-turn
   allowance is checked on each call. MCP prompts and resources as further views of the
   same skills come later; they add no state.

Bundled tools run only through `run_tool`, never through the agent's shell, so every run
is reviewed code with limits and is recorded (P-4 option 4). `run_tool` is served by the
connector's local MCP facade (P-15, second wave); until then a skill bundles only server
reads and artifacts, which is all the MVP skill needs (P-11).

### P-11 · The ontology lookup skill replaces haiu in the MVP

**Superseded in part, 27 Oct.** "Too big for now" was a stopgap of 20 Oct ("for now replace
that with a skill"). On 27 Oct he asked for haiu's compaction as a DMW tool: "We need it to
be at least sophisticated we canÄT got for a simple word search" and "In the DMW with
attribution to haiu and Martin"
([verbatim](../sources/johannes-intent-2026-10-26.md), 27 Oct). That is the
ontology slice ([content D-19](content.md#d-19--the-ontology-slice-for-an-entry-ontology-slice-package-2026-10-27),
carry-over row CO-13). The lookup skill below stays as the agent's step-by-step reads.

Johannes ([2026-10-20](../sources/johannes-intent-2026-10-20.md#on-replacing-haiu-with-an-ontology-lookup-skill-same-morning-verbatim)):
haiu (LightRAG retrieval, about 53k lines) is too big for now. The agent asks the ontology
for what it needs, step by step, until it has enough context. Kept simple
and replaceable: it is a skill item, so a better retrieval later is a new skill version or
another skill pinned by the step.

- **Tools (server MCP reads, all on the Thread's bound content version):**
  `search_ontology_terms` (exists), `read_term_cards` (new: cards for up to 50 IRIs, with
  the annotation properties the project configures), `read_ontology_slice` (exists:
  depth 0 to 2, Turtle or cards), `find_term_usage` (new: which properties use a term as
  domain or range, its subclasses, shapes targeting it, competency questions, examples and
  label lists naming it; reuses the conflict check's item usage scan).
- **Instructions (body, outline):** read the text; list the things to model; for each,
  search terms by its words and synonyms; read cards of the best hits; widen with a slice
  of depth 1 for parents and the properties around them; check usage before reusing a
  property; stop when every thing has a term or is a stated gap, or after the round
  budget; answer with IRIs and the content version, never invent IRIs; propose new terms
  only through the step's output contract.
- **Budget:** the step's `maximum_tool_rounds`, `maximum_tool_result_characters` and slice
  limits bound the context. Every call is a `tool_call` entry, so what the agent looked at
  is provenance.
- **Memo:** reads are pure functions of the bound version, so the server memoises them
  (P-15) and the local facade can answer repeats from the PC cache.

### P-12 · The tool-building step and self-reference

Tool building is an ordinary agent step whose output contract is a change set allowing
`tool`, `skill`, `prompt`, `step`, `workflow`, `artifact` or `label_list`. Nothing about
it is special code: the system describes itself in the same items it runs.

- **Read:** new MCP tools `list_process_items` and `read_process_item` give the agent any
  step, prompt, Workflow, tool, skill, artifact or label list by reference, so a Thread can
  talk about the process it is running. A skill `dmw-authoring` (seed item) carries the
  formats of this document as references.
- **Check before proposing:** `validate_definition {kind, content}` runs W-12's checks and
  P-2's header checks without committing, so the agent fixes problems in the same turn.
- **Propose:** `propose_change_set` (exists) with the new kinds. A prompt change and the
  step and Workflow versions that pin it go into one change set (W-5).
- **Review, then run:** curators review the change set like any other (reviews R-1 to
  R-5); the conflict check lists Workflows pinning a changed step. After merge, a fork can
  continue the Thread on the new Workflow version (T-10). An unmerged tool never runs
  (P-5).

```mermaid
sequenceDiagram
  actor U as Domain expert
  participant A as Agent in the Thread
  participant M as MCP
  participant R as Review
  U->>A: "the annotate step should also mark offices; change it"
  A->>M: read_process_item (Workflow, step, prompt)
  A->>M: validate_definition (new prompt, step, Workflow)
  A->>M: propose_change_set (three edits)
  M-->>U: change set with diff and checks
  U->>R: curator merges
  U->>A: fork on the new Workflow version, run again
```

### P-13 · Sub-workflows and input processes

- `dmw-workflow/2`: a `WorkflowStep` names either a `step` or a `workflow` (a sub-workflow,
  pinned). It also has `role`: `main` or `input` (required, no default: NFR-13), which the
  view uses (P-14) and the runner ignores.
- A Workflow declares `exports`: `{name: {from_step, part}}`. A parent binds an exported
  name like a part: `{"from_step": "select_examples", "part": "examples"}`.
- **Running:** at Thread start the runner flattens the pinned tree into one sequence;
  inner keys become `<outer key>.<inner key>`. The flattened plan is a pure function of
  the frozen Workflow version, so nothing new is stored and T-7's decision function is
  unchanged. Depth is limited by `maximum_workflow_depth`.
- **Input processes outside the Thread:** some inputs are made once per version, not per
  document: the guideline, the abbreviation table. They are their own Workflows, run in
  their own Threads, and produce reviewed artifacts. The main pipeline reads them through
  selectors. The link back is recorded: the artifact version's change set has an origin
  entry (R-8), which names the Workflow version that made it. An item's "made by" names that
  version as the Run followed it at that entry, only to a person who may read the project that
  holds the item and the Run (threads.md T-13), and only where it is certain: the change set's
  one origin entry is of the very turn that made it, a tool step's proposed output or an agent's
  proposal of an artifact without a retry key; that turn ran the step version the Workflow has
  under its key; and the change set's first commit, by whoever opened it, wrote the version.
  Everything else names no Workflow, only the Run its origin cites, if any: so an annotation
  set, a reply, a step version the Workflow does not have under that key, what a tool or an
  import read, the entries picked for a saved Workflow, and a version edited or put back in the
  change set.
- **Kept up to date** (ADR-0044, 3 Nov; Johannes: "The update all the parts that depend on
  ontology together would make most sense"). Where a project's bindings declare a role
  `maintained` by a tool step whose output is a function of project content alone, that item is
  rebuilt in the change set that moves what the step reads, and the merge waits for it
  ([reviews.md, As built](reviews.md#as-built-a-merge-waits-for-the-items-it-keeps-up-to-date-adr-0044-2026-11-03)).
  The item records its `built` digest; module B decides freshness from what the step reads now
  (`content/services/process/maintained_items.py`). Module C's runner rebuilds it by itself
  ([threads.md, As built](threads.md#as-built-maintained-items-rebuild-by-themselves-adr-0044-2026-11-03)).
  A version a step pins orders no rebuild, so a step may read an earlier version of its own
  item.

**As built: abstract steps ([ADR-0043](../adr/0043-abstract-steps-bound-by-the-nesting-workflow.md)
E1; accepted by Johannes, 3 Nov 2026).** A `WorkflowStep` is one of three placements, told
apart by `step`, `workflow` or `accepts`:

- **A step use** and **a sub-workflow use**, as above.
- **An abstract step:** a place with no definition of its own, typed by the classes of
  definition that may fill it (`accepts`, each reaching `dmwp:StepDefinition` or
  `dmwp:Workflow`). It has its key, `required`, `role`, `start`, its own wires, a label and a
  description. A Workflow with a required abstract step is abstract: it never starts a Run
  (`abstract_workflow`), no entry point offers it, and the library lists it under the
  Workflows that use it.

A sub-workflow use fills what the nested version leaves open:

- `definitions` binds each of its abstract steps to an exact step or Workflow version. The
  version must be of an accepted class, no talk step and no abstract Workflow. Every required
  abstract step is bound, and only abstract steps the nested version places.
- `input_bindings` wires the nested version's stored declared inputs from the use's own
  earlier steps; a binding's own `input_bindings` wires the bound definition's open inputs.
- A parent fills only what its parts leave open. A destination wired twice, one the part
  wires itself, a wire nothing takes, and a wire to anything but a slot are refused. A
  nested input a parent wires is not exposed again, so a Run asks for it once.

Flattening resolves it all into ordinary flat steps, still a pure function of the pinned
versions; the runner is unchanged:

- A bound step is one flat step at the abstract step's key. A bound Workflow is a nested
  group there and counts one level of `maximum_workflow_depth`.
- Every wire is resolved in the Workflow whose file holds it, never in a child's.
- An unbound optional abstract step is absent: no flat step, no card, no skip. A wire from
  it is dropped where its input is optional and refused where it is required, and an
  absent export is left out of the Workflow's exports.
- An outcome condition may name a sub-workflow use and one of its exports; flattening
  resolves it to the flat step and part module C reads.

Bindings live only in a Workflow version: no run value, start value or agent answer binds
an abstract step ([ADR-0032](../adr/0032-typed-inputs-and-outputs.md) D11 unchanged).
Changing one is a new version. A new skeleton version repins nothing.

### P-14 · The Workflow view

Johannes: the user stays in control, sees the main pipeline by default, and can expand
input steps to their actual complexity. Library: React Flow (`@xyflow/react`, MIT), with
`@dagrejs/dagre` (MIT) for a left-to-right layered layout.

```mermaid
flowchart LR
  subgraph IN[inputs, collapsed by default]
    G[Guideline<br/>artifact v3 · made by 'Build guideline']:::input
    X[Select few-shot examples<br/>sub-workflow, 3 steps]:::input
  end
  A[Annotate<br/>agent] --> R[Review annotations<br/>human] --> P[Propose model change<br/>agent] --> C[Run checks<br/>built-in tool] --> H[Curator review<br/>change set]
  G -.-> A
  X -.-> A
  classDef input stroke-dasharray: 4 3
```

- **Default:** `main` steps in one row; `input` steps and artifact sources as collapsed
  nodes above, with dashed data edges to the steps they feed (from `input_bindings` and
  selectors).
- **Expand:** a sub-workflow node opens in place as a group node (React Flow `parentId`)
  with its own steps, recursively; an artifact source opens the producing Workflow's
  graph, read-only, with a link to its Thread.
- **Thread overlay:** in a Thread, each node shows its step progress (T-7 states) live;
  clicking opens the entry.
- **Pure graph model:** `workflowGraph(workflow, resolved sub-workflows, expanded keys) →
  {nodes, edges}` is plain TypeScript with tests; React Flow only renders. Editing in the
  graph comes later; the MVP edits through items and the agent (P-12).

**As built: abstract steps ([ADR-0043](../adr/0043-abstract-steps-bound-by-the-nesting-workflow.md);
accepted by Johannes, 3 Nov 2026).** An abstract step is drawn as a placement with its label
and no definition. Inside a use, what the use binds opens in the abstract steps' places as a
sub-workflow's steps do, and an unbound optional one is left out. A binding's wires are drawn
where they are written: from the use's level into the use. The editor does not edit a use's
bindings yet: it keeps them as stored, except that removing a step drops the wires that read
it. It does not refuse a wire from a binding use's export on
kinds: what that export gives depends on the bindings, which module B checks on save.

### P-15 · Local-first, lazy and memoised

Johannes ([2026-10-20](../sources/johannes-intent-2026-10-20.md#on-adr-0007-adr-0009-and-adr-0010-later-the-same-morning-verbatim)):
as cheap and efficient as possible, look at T3 Code; do locally what can be done locally; read lazily and memoise to reduce load on the connector and on authentication.
ADR-0007 is accepted; these refine T-5 and CN-5 without changing stored formats.

| # | Rule | Source |
|---|---|---|
| E-1 | Keep the agent session: `continue` while route, profile, skill set and bindings stay the same. The skill set is fixed per session (P-10), so per-step skills do not force new sessions. | T-5; T3: resume the provider's previous thread by default |
| E-2 | Resume natively before rebuilding: the connector journals each session key's native session ID; after a restart it calls ACP `session/load` when the agent advertises `loadSession`, and only if that fails does the server request `fresh`. | T3 `provider-switching-and-context.md`: full summary into a new thread is the fallback |
| E-3 | Send the delta, not the history: each agent session record keeps `seen_through_entry`; a continued or resumed turn carries only the entries after it, rendered deterministically (no LLM-written summary, so provenance stays factual). | T3: "delta first" |
| E-4 | Stable prefix first: input blocks run from stable to changing (instructions, skill list, label list and guideline, then the subject), so provider prompt caching applies across documents. A prompt whose subject placeholder comes before a long stable one gets a validation warning. | provider prompt caching |
| E-5 | Isolated steps reuse warm adapter processes from a small pool, never sessions. | CN-5 |
| E-6 | Health checks never open sessions; probes run only on explicit request. | T3 `providers.md` |
| E-7 | Content-addressed caches on the PC: blobs by Git blob ID, rendered skills by digest, derived data by manifest digest, tool memos by run digest. They never go stale, so there is no invalidation, only an LRU size bound. | ADR-0010 answer |
| E-8 | References, not bodies: the server sends refs and digests; the connector fetches what it lacks in one batch per run, with one read token per connection (issued in the hello, revoked on disconnect), not one per request. | ADR-0010 answer |
| E-9 | Server-side memo: MCP token checks are cached for `auth_cache_seconds` and dropped on revocation events; selector renders and ontology reads are cached by version digest (D-15 already keeps parsed versions). | ADR-0010 answer |
| E-10 | Local MCP facade (second wave): the agent's `dmw` MCP server is the connector; it answers immutable reads from the cache, runs `run_tool` locally, forwards the rest with the session token, and reports locally answered calls in the turn result so the log stays complete. | local-first |

### P-16 · Derived Workflows share definitions and expose ancestry

**Corrected 2026-10-21; proposed representation.** Johannes asked for linked, efficiently
stored derived Workflows, not STRICT/SUGGEST prompt variants
([verbatim](../sources/johannes-intent-2026-10-21.md#verbatim); workflows W-13).

- Extend the Workflow format in a new version: `derived_from` is a list of exact
  Workflow `VersionRef`s and/or `ThreadEntryRef`s. Read `/1` and `/2`'s scalar Thread
  entry as a one-element list, and `null` as empty; preserve the original files and refs.
  Saving a vetted extraction path can retain both its source Workflow and its Thread
  entry. Reject duplicate, self, unresolved and non-Workflow item references.
- Each derived Workflow stores its own complete sequence and wiring, reusing existing
  pinned steps and input sub-Workflows. There is no copy of shared scripts or prompts,
  no patch overlay resolved at runtime, and no automatic parent update. A changed shared
  step makes a new version and explicit repins in one reviewed change set (W-5).
- A Workflow source is **`prov:wasDerivedFrom`**, Workflow version → Workflow version,
  cardinality 0..n, as for every derivation (PG-1). The process ontology has no
  subproperty of its own for it (`dmw-process` 1.0.0, VR-5): the subject and object are
  both `dmwp:Workflow` versions, which the graph already says. Project extensions use their
  own namespaces. Thread-entry provenance is `prov:wasDerivedFrom` too. Use exact version
  IRIs, with `dmwp:versionOf` linking them to the stable item. Derivation does not replace
  `dmwp:usesDefinition` or make ancestry an execution pin.
- The library and item view show **Derived from** and reverse **Derived Workflows**
  links, the source version and shared steps. A process-graph query by
  `?child a dmwp:Workflow; prov:wasDerivedFrom <source-version>` finds extraction. An
  all-versions search follows `dmwp:versionOf`; traversal can show later derivations.
- This format, process-graph export, reference validation and reverse lookup are engine
  follow-ups, not currently implemented by changing library items. No seed or code is
  changed by this correction. Preserve historical Workflow versions and saved runs.
- *As built (spec sweep, 29 Oct).* The format, its reference validation and the graph's
  `prov:wasDerivedFrom` are built with P-18 (`content/process/workflows.py`,
  `content/process/graph/item_triples.py`). Not built: **Derived from** and **Derived
  Workflows** in the library and item view (the listing's `part_of` means sub-Workflows,
  not derivation), and the reverse lookup behind them (FR-WF-7).

### P-17 · Selected entries and ABox batch items

**As built (2026-10-21).** The library-independent server tools
`builtin:plan_batches@1` and `builtin:assemble_vita_abox@1` produce validated
`dmw-batch-plan/1` and `dmw-abox-batch/1` artifacts as `item` values. Plans retain
exact document/segment references, context heads, scope digest, parameters, versions
and digest. Assembly manifests retain final checked Thread output references and
statement membership; incomplete vitae stay partial. Neither tool calls an LLM.
See W-14's instance-data extraction notes for defaults and adapter limits. The unit executor
and dependency-aware resume are built ([workflows.md W-15](workflows.md#w-15--selected-entries-and-the-plan-executor-lane-x-design-2026-10-21),
As built: E-1 to E-6); a dedicated plan review and freezing step remains engine work.

**Corrected 2026-10-21; proposed representation.** W-13/W-14 define the behaviour.
Extend the step format for batch-capable agent steps with `parameters.batch_size`
(integer ≥ 1, default 1, a maximum count of distinct vitae per execution unit).
Selected entries enter through `source_scope@1` on a shared
tool/input step, exported as frozen `text_units` to later steps. Extend their typed
input/output contracts to retain each entry's reference and annotation/evidence anchors.
The single Thread subject remains a navigation reference, not the membership of the set.

**Corrected 2026-10-21, batching follow-up; schema proposal.** The tool step **Plan
the batches** emits an `item` with artifact schema **`dmw-batch-plan/1`**. Its content
records exact source/data model/Workflow refs, scope digest, planner/estimator versions and
parameters; ordered units with stable local IDs, vita membership, original segment ranges,
head refs and source-map recipe; size/complexity estimates, budgets and reasons; and
predecessor-unit/output slots with the renderer and reserved context budget. A unit is
a whole vita, several small vitae, or one part of a vita. For each vita it declares all
required unit/part IDs, final checked output slots and assembly order. Selected body
segments occur exactly once; repeated heads are explicitly marked as context.
Dependencies must be acyclic.

A human `review_output` step confirms or edits that typed plan; revalidation precedes
freezing its bytes/digest and recording the reviewer/output entry. A published plan uses
the existing artifact change-set path. Runtime identity is plan digest plus unit/step/
attempt (W-14). Pending predecessor slots are fixed in the plan; exact result refs and
their rendered context digest are frozen when each dependent unit is prepared. This is
an explicit dependency contract, not a floating read of the latest output. The unit
executor and dependency-aware resume are built (W-15, E-1 to E-6); a dedicated plan review
and freezing step is a follow-up, which P-13's static sub-Workflow flattening alone does not
provide.

Reuse the `artifact` item kind with schema **`dmw-abox-batch/1`**, provisionally: a
manifest of run/plan/unit identity, exact source refs, data model/Workflow versions and M3-4
`instance_data` output refs (including producing step/turn and graph digest). Its
`derived_from` names source and data model versions. The authoritative ABox/evidence remains
the immutable M3-4 output; the manifest neither copies that graph nor stores it as TBox.
The runner proposes one manifest per unit, idempotently by run/plan/unit origin, for its
own review; the extraction agent submits only `instance_data`. The ABox view resolves
the manifest's exact outputs. **Assemble the vita** produces another manifest of the
same schema: vita identity, required final part/unit output refs, completeness, assertion
membership, explicit IRI mappings, assembly-tool version and projected graph digest. The vita's graph
is the deterministic union/projection of those part outputs, with evidence preserved
and blank nodes scoped by result; this adds no entity matching (Q-118) or paid LLM call.
The assembly manifest is separately reviewable and stays partial while a part is missing.
Keep original source anchors and head source maps through both manifests (W-14).
Review accepts or returns that unit or vita; corrections make new versions and flag
dependent assemblies/units for explicit revision, retaining old outputs. Accepted complete
material can be promoted separately into
`few_shot_example` items with exact source/result links and the explanation/evidence
contract of [abox-view.md AB-8](abox-view.md#ab-8--how-the-abox-becomes-a-few-shot-example-in-a-change-set).
This schema and acceptance linkage need implementation alongside M3-4; they are not an
existing generic artifact renderer or automatic promotion of every extraction result.

### P-18 · Workflows and steps typed with project terms; Workflow ancestry

Johannes approved the field on 2026-10-21
([verbatim](../sources/johannes-intent-2026-10-21.md#skills-missing-tools-and-the-process-assistant-same-morning-verbatim)):
derived Workflows are found "linked with the internal vocabulary" (core-skills.md CSK-3,
CSK-4). The item formats change in place, with optional fields: a file without them keeps
its bytes, its version and its content digest. This refines P-16, which proposed a new
format version; `dmw-workflow/2` and `dmw-step/2` stay the formats.

| Field | On | Value | Rule |
|---|---|---|---|
| `types` | a Workflow; a step's `definition` | 1 to 20 distinct IRIs, or left out | each is a class of the project's data model at the commit, outside DMW's namespace, whose `rdfs:subClassOf` chain in that data model reaches `dmwp:Workflow` (a Workflow) or `dmwp:StepDefinition` or the step's own kind class (`dmwp:AgentStepDefinition` …), and no other step kind |
| `derived_from` | a Workflow | a `ThreadEntryRef` (as before), `null`, or a list of 1 to 20 distinct exact refs, each a Workflow `VersionRef` or a `ThreadEntryRef` | a `VersionRef` names a Workflow version in the repository, not one of this item; a single Thread entry stays a string, so saved Workflows keep their bytes |

- **Process graph:** each type is one more `rdf:type` of the item version. A Workflow
  source is `prov:wasDerivedFrom` (Workflow version → Workflow version, 0..n), with
  `dmwp:versionOf` to its item; a Thread entry is `prov:wasDerivedFrom` too. `?w a
  ex:ExtractionWorkflow ; prov:wasDerivedFrom ?source . ?source a dmwp:Workflow` then
  finds an extraction Workflow and the build-out it varies.
- **Not yet:** the process graph does not read the project's ontology modules, so a
  process check cannot follow a project class to its `dmwp:` parent; the type rule above
  is checked when the item is saved and by `validate_definition`.

### P-19 · An item is a more specific kind of another

Johannes, 28 Oct, evening ([verbatim](../sources/johannes-intent-2026-10-26.md)): "not only
for workflows but for any type of item … like a more specific kind of like a subclass …
if subclass of is enough here then its fine". Recorded in
[ADR-0038](../adr/0038-items-are-kinds-of-items.md); built provisionally, awaiting acceptance.

| Field | On | Value | Rule |
|---|---|---|---|
| `kind_of` | every process item: a Workflow, a step's `definition`, a prompt, tool, skill, artifact or label list (a header line in Markdown items and tools) | the exact version (`<item>@<blob>`) of the more general item, or left out | the general item is another item of the same kind (a step of the same step kind), in the project or a library it pins, and not the item itself |

- **Process graph:** each item is also the class of its versions (OWL 2 punning): every
  version is `rdf:type` its item, and the item is `owl:Class`. `kind_of` makes the item
  `rdfs:subClassOf` the general item. On the OWL 2 RL closure, `?v a <G>` finds the
  versions of G and of every kind of it, directly or through others. That is the query
  form DMW's classes and P-18's `types` already use.
- **Level:** the item. Each version's file carries `kind_of`, as it carries `lifecycle`,
  and a content version holds one version per item, so the graph states it once. A new
  version may change it, through review.
- **Contract:** a kind keeps the general item's required inputs and its outputs, by key
  (PS-14), so it can stand where the general item is asked for. An input may become
  optional. No two items are kinds of each other (PS-14 too: the hierarchy is the graph's,
  of the items' current versions). A later version of the general item that breaks a kind
  is a finding on the change set that touches it. An item a kind specialises is in use
  (PS-6).
- **Libraries:** a project may make a library item more specific; the pin resolves through
  its pinned libraries (PG-5).
- **Not derivation, not composition:** `derived_from` (P-16) says what a version was copied
  from (`prov:wasDerivedFrom`, version to version). `kind_of` says what an item is a kind
  of (`rdfs:subClassOf`, item to item). One item may carry both. A workflow step's
  `usesDefinition` places a definition in a Workflow; `kind_of` places and runs nothing.
- **Workflow purposes:** each `purpose` (ADR-0031 D3) is a class under `dmwp:Workflow`
  (`dmwp:EditItemWorkflow` …), and a Workflow of one is typed with it.
- **Queries:** PCQ-10 lists every item with the items it is a kind of.
- **Not yet:** the fit rule (ADR-0032 D7) reads a version's kind class and P-18 `types`, not
  its item's general items; an input typed by an item is not offered.

### P-20 · What a Workflow is for: its work area

Johannes, 29 Oct ([F123](../decisions-frontend.md#f123--the-arbeit-starten-chooser-decided-on-27-and-28-oct-still-not-met-29-oct)):
"still no proper grouping and organization for workflows"; earlier "some better industry
standard way for ordering and organizing" (F97, F111). Designed by the orchestrator's coder
from established practice (DCAT themes on catalogue entries; GitHub's starter-workflow
categories). The five work areas (Korpus, Ontologie, Wissensdaten, Erinnerungen, Prozess) were
accepted by Johannes on 29 Oct, about 13:00 ("accept all the recommendations yes"), as the
orchestrator passed it on.

| Field | On | Value | Rule |
|---|---|---|---|
| `theme` | a Workflow | `corpus`, `ontology`, `knowledge_data`, `memories` or `process`, or left out | the work area the Workflow serves; one per Workflow |

- **Process graph:** each value is a `dmwp:WorkArea` (`dmwp:CorpusWork` …), a `skos:Concept`
  with labels in English and German; a Workflow version states it as `dcat:theme`
  (`item_classes.WORK_AREAS`, the one mapping).
- **Lists:** every Workflow list (the Thread view's chooser and the Workflows sidebar) splits
  the project's Workflows and the DMW basis by work area, titled with the area's label in the
  person's language, alphabetically; Workflows without one keep the P-19 kind groups. Search,
  favourites and the recently used come first (F123).
- **Not a kind:** a kind (P-19) keeps its general item's contract; a theme only groups.
- **Format:** an optional field, left out when unset, so older files keep their bytes. The
  DMW library's Workflows each name one; a project gets them with the DMW library update it
  is offered (ADR-0037 D3).
- **Not yet:** a project's own work areas.

### P-21 · A Workflow's or step's name and description in more languages

Decided by the orchestrator on 29 Oct ([F123](../decisions-frontend.md#f123--the-arbeit-starten-chooser-decided-on-27-and-28-oct-still-not-met-29-oct):
the Workflow names and descriptions were English on the German page): language-tagged names
and descriptions, established practice (`rdfs:label`/`schema:name` with a language tag); built
provisionally, awaiting acceptance.

| Field | On | Value | Rule |
|---|---|---|---|
| `translations` | a Workflow or any step kind | a map from a language (BCP 47, such as `de`) to `{name, description}`, at most 20, or left out | each gives both, under the same rules as the item's own |

A label list has the same `translations`, which may also give `label_names`,
`label_descriptions` and `label_guidelines` keyed by label key; a key the list lacks is refused.
The item read gives each label's texts in the person's language (`label_texts`), field by field
falling back to the source text, and the listing names the list by its translated name. A
label's key, examples and ontology terms have no language; a worked case for readers belongs in
its guidelines (the orchestrator, 15 Dec, on the owner's "I18n all stuff you add to ui anyways").
An agent's prompt keeps the source text.

A tool item uses the same translations in its TOML header (`[translations."de"]`); an item
read and the item listing both name a tool by its translated name (`display_name`). A skill
has no translations, and its `name` is the key an agent calls it by, so both name it by its
instructions' first `# ` heading, else by its `name` (P-F, the orchestrator, 28 Nov).
A translation may also give `instructions` and `choice_labels` for a person step, and
`input_labels` keyed by stable input name. A translation's input label shows in its language
for every input, derived or authored; the authored label stays the source text, as for `name`
and `description` (the product lead, 31 Oct, replacing "authored input labels win": the app is
bilingual). One resolver gives an input's label for a language (`translated_label`); the
listing bodies and the plan bodies (a start's form, its step plans, a Thread's step plans, a
Workflow switch) all ask it, and a planned input carries its step's translations for it. The
existing search text includes every translated input label. Choice keys, frozen requests and authored definitions keep their
source values. Item reads show instructions and choice labels with
the same language fallback; absent instructions use the source. The Thread reads the exact
step version's display instructions; the frozen request and editor retain the source text.

- **Source text:** `name` and `description` stay the item's own words; a translation adds one
  language and never replaces them.
- **Process graph:** a translation is a `schema:name` and a `schema:description` with its
  language tag (`"Textdokumente einlesen"@de`); the item's own stay untagged. PS-1 and PS-5
  check them as they check the item's own.
- **One name everywhere (P-E):** the web app sends the person's language with every request
  (`Accept-Language`) and reads a pane again when it changes. The Workflow listing gives each
  Workflow's name and description in it where the Workflow has them (else in its primary
  language, else its own), and so the names of the Workflows it is part of and of its more
  general Workflow; an item read gives a Workflow's `name` and `description` the same way,
  beside its `definition`, which keeps its own words, and the project's item listing names
  it so. One rule picks (`process/translations.py`), and language tags compare without
  regard to case. What a Workflow is found by is module B's (`search_texts`: its name and
  description in every language it has, and its inputs' labels); the listing sends it as
  `search_text`, and every list's search and the listing's own `query` find a Workflow when
  every word is in it. The editor keeps translations as they are.
- **Format:** an optional field, left out when unset, so older files keep their bytes. The
  DMW library's Workflows each carry German; a project gets them with the DMW library update
  it is offered (ADR-0037 D3).
- **Steps (RL-2, 29 Oct):** the same translation field applies to every step kind. Item
  reads, item listings and step listings pick the requested language; step search includes
  every translation. The Thread uses the item's display name while the editor keeps the
  source definition. Every library step carries German; `just seed-repin library` updates its
  dependent pins, and `--check` checks them.
- **Not yet:** translations on prompts and other items, and editing them in the app.

## Provided interface

**Module B** (`dmw.content.process`): item kinds `tool`, `skill`, `artifact` and
`capability_overrides` ([capabilities.md](capabilities.md#cap-4--overrides-are-data)) with
formats, parsing and validation; `dmw-step/2` and `dmw-workflow/2`; new selector versions
with value rendering; `process_items.open_tool`, `open_skill`, `open_artifact`,
`render_skill(ref, bindings)`, `flatten_workflow(ref)`, `validate_definition(kind,
content)`; `process_items.is_reviewed(ref)` (reachable from `main`); the step catalogue
lists built-in tools, value kinds and runtimes.

**Module C** (`dmw.threads`): tool turns (preparation, route, memo for built-ins, result
recording and proposals); built-in tool execution; sub-workflow flattening; session
`seen_through_entry`; capability resolution from facts.

**Connector protocol** (behind the feature `tool_runs/2` since 3 Nov, which retired
`tool_runs/1`; ADR-0011): `turn.start` with a `run` variant, the run as files; `turn.finished`
with a `run_report` of output values without kinds; file set reads (`GET …/files/{input}`,
`POST …/files/{input}/contents`); the hello
acknowledgement carries a connection read token (`dmwr_`, module A, ADR-0009's scoped
token pattern); `skills` in `turn.start` as rendered digests and refs; capability report
v2 with facts. HTTP: `POST /connector/blobs` (batch fetch by blob IDs, streamed,
immutable).

**MCP endpoint** (new tools): `read_term_cards`, `find_term_usage`, `list_skills`,
`read_skill`, `read_skill_file`, `list_process_items`, `find_process_items`, `item_usages`,
`read_process_item`,
`validate_definition`. `propose_change_set` accepts the new item kinds within the step's
`allowed_item_kinds`.

New error codes: `tool_not_reviewed` (422), `tool_runtime_unavailable` (422),
`tool_timed_out`, `tool_failed`, `tool_output_too_large` (turn problems),
`item_tools_denied` (turn rejection by the PC owner's profile).

## Invariants

1. Every item tool that runs is reachable from its project's `main` at the time it runs.
2. A tool run's turn names the tool version, runtime identity, parameters, input digests
   and, if it uses an embedding model, the embedding model identity (and usage, once API LLMs exist).
3. A tool process never sees an API key, a DMW token other than its per-run loopback
   token, or files outside its run folder by declaration.
4. Equal run digests give equal recorded outputs (memo); derived data is identified by its
   manifest digest only.
5. A step depends only on versioned items: no skill or tool is referenced by a local name.
6. Flattening a Workflow version always gives the same sequence.

## As built: frozen source scopes and bounded PC input cache (2026-10-20)

On the wire superseded on 3 Nov by tool runs as files (below): the descriptor and its digests
stay, and a scope reaches the connector as a file set. Kept as the record of the slice.

Tool inputs may use `source_scope@1` (vector-search V-1). Preparation records a small
`dmw-source-scope/1` descriptor with the original scope, exact content/corpus bindings,
rendering version, complete unit count and frozen manifest digest. Bodies stay outside
the Thread and connector frames. Inline tool values continue through the existing path.
An input is frozen by its recorded selector kind and the Run's bindings, never by how its
value looks (`frozen_input`).

The additional negotiated feature is `source_inputs/1`; an older connector is refused
clearly for scoped runs. `turn.start.source_read` carries a turn-scoped read URL and
credential outside the frozen input digest. `GET <url>/<input>?offset=…&limit=…` returns
up to 128 frozen references. `POST <url>/<input>` with `{"units":[reference,…]}` fetches
only cache misses, at most 128 requested units and 4 MiB of text per response. A unit is
at most 1 MiB. Every requested reference must belong to that input's immutable manifest,
including references beyond the current response's byte budget. The service checks the
assigned connector, dispatched/running turn, input selector provenance and bindings, and
asks module A whether the turn's host may still read the project; once not, the read is
refused and the turn ends (threads.md T-11).

Local departure from E-8: this slice reuses the existing turn-scoped upload grant for
the read URL. It expires and is revoked by the existing turn lifecycle; a new dispatch
attempt revokes its predecessor. It is not the planned connection-wide hello token.
Tokens stay in the connector's HTTP reader and never enter `request.json` or a tool.
Redirects and URLs outside the paired server origin are refused.

The connector verifies reference order, complete count, manifest digest, body sizes and
text hashes before launching a tool. It copies files into the run folder, independent of
cache eviction. The shared source-input cache is content-addressed and bounded by
`[cache] maximum_megabytes` (512 by default; zero disables retention), with disk LRU and
an explicitly bounded 200000-entry in-memory index. Manifest cache hits avoid reference
fetches too; unchanged text hashes are reused across corpus versions. Run folders are
removed by the existing cleanup. Staging and execution share the tool's timeout.

The Node SDK's `iterTextUnits(name)` and `scopeDigest(name)`, and Python's
`iter_text_units(name)` and `scope_digest(name)`, read locally without network. Scoped
inputs from `readRequest`/`read_request` are repeatable iterables with a complete
`length`/`len`; inline lists retain their original shape. Tools must iterate rather than
materialize a corpus with spread/list conversion. The seeded trigger-coverage tool
currently spreads its inputs into an array: its next reviewed version should scan units
incrementally. This lane does not change seed code.

This is the source-input slice of W2-2. It does not claim a run-output memo, an LRU bound
for existing mutable derived data, or a server manifest-retention policy. Historical
manifests are retained for reproducible reads; failed builds remove their partial files.

## Configuration

`[content]`: `maximum_skill_description_characters` (200), `maximum_tool_file_bytes`
(262144), `maximum_workflow_depth` (3). `[threads.tools]`:
`maximum_inline_input_bytes` (262144), `maximum_inline_output_bytes` (262144),
`default_tool_timeout_seconds` (300), `builtin_lease_seconds` (30; a built-in turn's
claim, [threads.md T-11](threads.md#t-11--resume-never-repeats-paid-calls-fr-wf-6)).
`[threads.mcp_endpoint]`: `auth_cache_seconds` (30).
Connector: `[limits] maximum_concurrent_tool_runs` (2), `[cache] maximum_megabytes`
(2048), `[agents.<name>] skills_directory`, `[permission_profiles.<name>] item_tools`.

## Testing

Offline: tool header parsing and every validation rule (pass and fail); `dmw-step/1` read as
`/2`; skill rendering against the Agent Skills reference validator; Workflow flattening
and export binding; the reviewed-only rule; the run digest and memo; the Node runtime
with a fake tool (timeout, heap, output limit, denied file read, exit codes); the loopback
embedding endpoint against a fake OpenAI-compatible server; `workflowGraph` collapse and
expand. End to end: the minimal acceptance slice of
[processes-build-plan.md](processes-build-plan.md#acceptance-script).

## Open points

Q-80 to Q-84 in [open-questions.md](../open-questions.md). Q-69 gets its answer through
[vector-search.md](vector-search.md#v-7--few-shot-example-selection-q-69). Q-46's decided
default is kept for agents; item tools have their own profile setting (Q-81).

## Carry-over

None in this document. Seed tools are written new from v1 evidence; v1 data used as seed
artifacts needs carry-over rows (Q-80,
[v1-workflow-as-processes.md](v1-workflow-as-processes.md#questions-for-johannes)).

## As built (server, 2026-10-20: WP0 to WP4, WP6a, WP6b)

Code: `server/src/dmw/content/process/` (formats, checks, flattening, skill rendering),
`server/src/dmw/threads/` (tool turns, built-in tools, proposals), the MCP tools in
`server/src/dmw/api/mcp/tools/term_reads.py` and `process_items.py`. Contract summary for
the other lanes: [schema/README-tool-runs.md](../../schema/README-tool-runs.md).

- **Wire (WP0):** feature `tool_runs/1` (feature names may now carry `/<n>`). `turn.start`
  and `turn.finished` payloads are a `oneOf` of the agent payload and `ToolTurnStart` /
  `ToolTurnFinished`, told apart by their required `tool` / `tool_run` field. The tool
  file travels inline with its Git blob ID (blob fetch is W2-2). Digests are RFC 8785 with
  ECMAScript number formatting, written `sha256-jcs:` (content D-4). `run_digest` is the server's part of the memo key
  (`{tool, runtime, parameters, inputs}`); the connector adds its runtime identity.
- **Entries:** a tool turn uses the same turn record and state machine as an agent turn,
  but its own entries, `tool_turn_requested` and `tool_turn_finished`, because it has no
  prompt, agent, session or DMW tools (deviation from P-1's wording "a `turn_requested`
  entry"). Each output is a `step_output` with the output's name as part and a `value`
  output; a proposal adds part `result` (the change set). Step keys may be flattened
  (`outer.inner`) in entries, settings and on the wire.
- **Built-in tools:** queued like any turn, never sent to a connector; the runner runs a
  queued built-in after each round. `builtin:run_checks@1`: input `change_set`, output
  `report` (`check_report`). `builtin:select_ontology_slice@1` (content D-19): inputs `text`
  and `expanded` (`text_units`), `annotations`, `examples` (`item_refs`), output `slice`
  (`text`). `builtin:check_annotations@1` (Annotation mode step 3,
  [workflow-design-proposal.md](../workflow-design-proposal.md) 0.4): input `annotations`,
  output `report` (`check_report`, one result `annotations`); it runs the validator every
  submission and a person's edit pass, so a quote off its offsets, a label outside the
  label list and the same span with the same label twice fail, and overlapping spans pass
  (0.8 O2, built provisionally, awaiting acceptance). `builtin:save_annotations@1` (G2,
  Annotation mode step 5 and Modelling mode's save): inputs `annotations` and an optional
  `change_set`, output `change_set`; it stages the set's artifact (`annotation_set_edit`) on
  the change set given, else on the one this step opened in this Run, else as a new one, and
  a rerun replaces the set of the same documents or stages nothing (3 Nov). Not memoised yet.
- **Reviewed-only (P-5):** "reachable from `main`" is checked as "in `main`'s tree at its
  head or at a commit of its first-parent history". A definition check does not require
  bundled or pinned tools to be reviewed (a change set may propose a tool and its step
  together); the runner refuses an unreviewed tool with `tool_not_reviewed`.
- **Proposals (P-7, Q-43):** a proposed artifact's `derived_from` is set by the server to
  the content version and the item versions the run read; a rerun whose item equals
  `main`'s proposes nothing. Destinations by kind are explicit (`OUTPUT_DESTINATIONS`).
  Agent annotation steps now declare `destination` (`content_change_set`,
  `knowledge_data` or `thread_log`, required; `/1` reads as `knowledge_data`). `thread_log`
  annotations stay in the Thread for a later step of the Run, such as a review and
  `builtin:save_annotations@1`: they are neither proposed in the background nor handed to
  module D, nor is a review of them; the graph says such a step proposes `dmwp:Annotation`
  (G2, 3 Nov; built provisionally, awaiting acceptance). Content annotations are
  proposed as an artifact (`dmw-annotation-set/1`) when the turn completes, origin the
  `step_output`; the K-1 handoff to module D skips them and their human review. Where a
  `review_output` step reviews them, the reviewed result is proposed at its answer
  instead (2026-10-26, provisional: [threads.md, As built: content annotations after
  review](threads.md#as-built-content-annotations-after-review-2026-10-26)).
- **A tool revises the change set it is given (2 Nov, G-C1;
  [workflow-design-proposal.md](../workflow-design-proposal.md) 0.4, Draft the questions):**
  an item tool's `change_set` input from project content carries `items`, what the change
  set changes at the recorded head (`item_id`, `kind`, `change`, and unless removed `ref`
  and `content`); a moved head is refused. A tool may declare a `change_set` output: a
  staged revision `{change_set_id, head, edits}`, the edits in the item edit bodies HTTP and
  `propose_change_set` take (module B, `edit_bodies.py`). It is never proposed and needs a
  `change_set` input. When the run completes, the server commits the edits on that change
  set, only if the run was given it from the Thread's log at that head, or opened it under
  this step's own key in this Run, as the host, by `commit_item_edits` (checks run again),
  keyed by turn and output; the output part is the change set at its new head. A staged
  revision naming no change set but a `title` opens one, as the host, under the key
  `tool-step:<thread>:<step>:<output>` (one per Run, step and output), origin the entries the
  run read; it is refused when the run was given a change set, or that key's change set was
  merged or scrapped (3 Nov, G2). No merge. `competency_questions@1` renders `text_units`
  for tools, one unit per question.
- **Skills (P-8, P-10):** `render_skill` does not write bundled tool code into the folder;
  the generated Tools section says to call `run_tool` (W2-6). The turn records its
  skills (`skills` on `turn_requested`); the turn note names them and asks for requested
  ones. `read_term_cards` takes the annotation properties as an argument (no project
  setting yet).
- **Requirements (CAP-5):** keys are checked against today's matching keys (`text`,
  `reasoning`, `tools`, `skills`, `image_input`, `context_tokens`) until the vocabulary is
  configuration (W2-3). Tools with `model_use = "embedding"` run with a local embedding model since
  2026-10-20 ([As built: local embedding tools](#as-built-local-embedding-tools-2026-10-20));
  over an API they are still refused with `tool_runtime_unavailable`.
- **Q-40:** a failing consistency check blocks a merge (`merge_blocked_by_inconsistency`),
  and since 29 Oct a shapes violation the change brings (`merge_blocked_by_shape_violations`);
  other open findings still need the acknowledgement.

### As built: local embedding tools (2026-10-20)

Johannes (2026-10-20): a tool with `model_use = "embedding"` that runs the local embedding model from
`model_folder()` needs no route, no key and no payment, so it may run
([vector-search.md V-4](vector-search.md#as-built-local-embedding-tools-and-few_shot_examples1-2026-10-20)).
Built provisionally, awaiting acceptance of V-4.

- **Header:** an embedding tool names its embedding model in a `[model]` table: `location = "local"`,
  `id`, `revision` (40 hex digits) and `dimension`. The embedding model is part of the reviewed tool
  version, so the PC owner's consent and the four-eyes review cover it. Changing the embedding model
  is a new tool version.
- **Server:** turn preparation copies the embedding model into the run (`tool_turn_requested.run.model`)
  and into the run digest, so runs with different checkpoints never share a memo entry.
  `location = "api"` is refused with `tool_runtime_unavailable` until API embeddings go
  through GTA (ADR-0020).
- **Connector:** admission accepts `none` without an embedding model and `embedding` with a local
  one whose exact checkpoint is in the embedding model folder (`models--<owner>--<name>/snapshots/
  <revision>`); anything else is refused (`protocol_message_invalid`, or `tool_runtime_unavailable`
  for `api`). `request.json` gains `model`; the SDKs read it with `model()` (Python and
  Node). The tool loads exactly that checkpoint from `model_folder()` and has no network.
  The report's runtime identity carries the embedding model, and `provider_contact` stays `none`.
  The server fails a run reported with another embedding model (`tool_failed`, `model_mismatch`) and
  records the embedding model in `tool_turn_finished.runtime.model`.
- **Not built:** no loopback endpoint, no usage records for embeddings, no API embeddings.

### Bindings (2026-10-20)

Johannes: processes are data. Generic items hold no corpus-specific values, and projects
differ only in the reviewed data items their steps read. A step reads data only through
selectors (W-4, P-6). A floating `{"item": "<id>"}` resolves at the Thread's bound content
version, and the turn records the exact version (`references_read`; a proposed artifact's
`derived_from`). To change a value, change the data item through review. The step and
Workflow versions stay the same.

| What | How a step takes it |
|---|---|
| The document and its segment paths | `subject_text@1` with `numbered_segments` → `{document}`. Each line starts with its real path, so a prompt needs no example path. |
| Labels and the classes they stand for | `label_list@1` → `{labels}`, or an `item` tool input. |
| A corpus description, the guideline, conventions, an abbreviation table: any artifact | `item@1` → a placeholder such as `{corpus}` (a Markdown artifact renders as its text), or an `item` tool input. |
| Annotation properties on term cards (trigger, example, note) | `ontology_terms@3` with `annotation_properties_from: ItemSelector`. It reads a `dmw-term-properties/1` artifact. |
| Ontology, shapes, competency questions | `ontology_terms`, `competency_questions` and the checks, at the bound content version. |
| Tool settings that differ between projects | The tool declares an `item` input, and the step feeds it with `item@1`. A step's `parameters` are fixed per step version, so they hold only values that are the same for every project. |

- **`dmw-term-properties/1`** (`application/json` artifact):
  `{"roles": {"<key>": [IRI, …]}}`, with 1 to 20 roles and at most 50 distinct IRIs. It
  is validated when committed. DMW checks only the shape. The role names belong to the
  tool that reads the artifact (for example `trigger`, `example` and `note` for the
  guideline renderer). `ontology_terms@3` adds every role's IRIs, once each, after its own
  `annotation_properties`, and records the artifact version it read. Version 3 renders the
  same text as version 2. `annotation_properties_from` is left out of the stored file
  when it is unset, so older steps keep their bytes and pins. Its later home is the label
  rule set (`dmw-label-rules/1`, [label-lists.md L-2](label-lists.md#l-2--the-rule-set-is-an-artifact-with-schema-dmw-label-rules1)),
  which is not built yet.
- **What a project must bind:** every data item that the steps it runs name by floating
  ID must exist in its content. Otherwise preparation fails with `resource_not_found`. It
  may bind anything else the table lists.
- **By role (2026-10-20, [process-governance.md PG-5](process-governance.md#pg-5--modules-a-library-of-generic-items-projects-that-bind-them-by-role)):**
  any `ItemSelector` may be `{"role": "<name>"}` instead of an item ID: a step's selector,
  a skill's bundled artifact (`= artifact role:<name>` in the header), or a tool step's
  `propose.as.item`. It resolves through the project's bindings artifact
  (`dmw-bindings/1`) at the Thread's bound content version, like a floating ID; an
  unbound role is `resource_not_found` with `resource_kind: role`.
- **Another project:** it pins the library that holds the generic items, in its bindings,
  and binds each role to its own data item. Nothing is copied
  ([process-governance.md, As built lane B](process-governance.md#as-built-lane-b-2026-10-20));
  the RG seed's ID-remapped copies (`seed/rg/derivation.toml`) are gone. A copy with
  `derived_from` stays the way to fork an item.

## As built: Python tools, workspace files and corpus imports (MVP 2, 2026-10-19)

Johannes asked for ingestion to be a DMW process
([2026-10-20](../sources/johannes-intent-2026-10-20.md#on-the-mvp-2-sources-and-ingestion-as-a-process-same-day-verbatim)).
Three generic parts make that possible; the annual-reports seed uses them
([seed README](../../server/seed/annual-reports/README.md)).

- **Python tools (P-2, P-6).** `runtime = "python"`, file `tools/<shard>/<id>.py`, header
  lines with `# `. After the header the code starts with its PEP 723 `# /// script` block:
  `requires-python`, every dependency pinned as `name==version`, and `[tool.uv]
  exclude-newer`, so the same block resolves to the same packages on every PC. The server
  refuses a Python tool without such a block (`tool_environments.py`). The connector
  installs the block with uv into a cached environment, locked with hashes; the lock's
  digest is `environment_digest` in the runtime identity of every run
  ([connector.md, As built](connector.md#as-built-the-python-tool-runtime-workspace-files-and-uploads)).
  The SDK is `dmw_tool_sdk` (`read_request`, `write_result`, `input_folder`, `input_file`,
  `output_folder`, `file_reference`), the names the library's Python tools use, and
  `report_progress(done, total)` for the step's progress bar (F67; lossy, never fails the tool).
  **The launcher's guard is defence in depth, not the boundary.** Its audit hook refuses
  what the run was not granted (connector.md, Honest limits), but native code and crafted
  bytecode can go around it. What protects the PC is review of the exact tool version and
  the PC owner's consent to it (P-5).
- **Workspace files (P-6, Q-81).** Value kind `workspace_file`, `{path}` relative to the
  host's workspace. A human step asks for one with the response `{kind: "workspace_file",
  suffixes}`; its part `result` binds to a tool input that accepts the kind. The file never
  leaves the PC: the connector copies it into the run folder, hashes it, and reports
  `input_files` (path, SHA-256, size) in `turn.finished`; the server records them in
  `tool_turn_finished`. A profile without `item_tools_workspace` refuses the turn
  (`workspace_access_denied`); a missing file fails it (`tool_input_unavailable`).
- **File metadata (9 Dec 2026, built provisionally, awaiting acceptance).** A
  `workspace_file` value may carry `metadata`, string keys to string values, bounded as a
  corpus document's: what a start's `input_values` or a person's answer
  (`workspace_file_metadata`) give with the file, or what a tool step read out of it. A step
  output with the path of one of the step's own `workspace_file` inputs describes that input
  (`described_file`). Module D writes each key as a Web Annotation of the file with a
  `schema:PropertyValue` body, generated by the step run that stated it
  (`data/knowledge/graphs/file_metadata.py`); the run's provenance writer calls it.
- **Corpus imports (P-7, Q-30).** Value kind `corpus_import`: `{documents: {sha256,
  size_bytes}, document_count, segmentation}`. It must be proposed, into the Thread's
  bound corpus: `propose.as = {kind: "corpus", corpus: "bound", mode}`. Its documents are
  too large for a frame, so the output declares an `upload`: the tool writes a JSON Lines
  file and names it as `{"file": …}`, the connector PUTs it with the turn's upload token,
  and the value names it by digest. When the turn is recorded, the server opens a change
  set **of the corpus** ([content.md, As built](content.md#as-built-corpus-change-sets-q-30))
  and records where the documents came from. A Thread bound to no corpus gets a `problem`
  instead of a turn.

Not built: the connector's memo (P-6) for Python tools; trial runs of unreviewed tools;
choosing the workspace file from a list (the participant types its path).

## As built: reuse first (2026-10-20)

### Reuse first

Johannes's implementation brief of 2026-10-20: processes built inside DMW build on
existing steps, sub-Workflows, tools, skills and artifacts. Search before creating an
item, read promising matches, and reuse or extend them. Inspect usages before changing
an item so its consumers and their pinned versions are visible.

- MCP `find_process_items({query, kinds?, limit?})` searches the Thread's bound content
  version. `limit` defaults to 10 (1–100, also bounded by `maximum_listed_items`). It
  returns ranked items with kind, name, description, blob version, exact reference and
  structured interfaces: step inputs, slots, outputs, proposal targets, tools and skills;
  Workflow steps and exports; tool runtime and declared inputs/outputs. Tools retain
  their header description. `read_process_item` opens a selected exact reference.
- MCP `item_usages({ref})` returns direct consumers at that same content version,
  including the consumer's exact version, target version and field path. A bare item ID
  matches every pin; `item@blob` matches one version. Floating item selectors resolve
  against the queried content version. Prose and code mentions are not bindings.
- Existing steps that offer `list_process_items` also offer these two read-only tools.
  Registry descriptions guide the agent toward discovery before a proposal.
- `GET /projects/{project_id}/content/process-items/search` accepts `query`, repeated
  optional `kinds` and `limit`, requires project read permission, and searches merged
  main. New step, artifact, skill and label-list forms show **Similar existing items**
  while the author types. Each match opens its exact version. Steps and Workflows can
  be carried into the chosen Workflow editor through **Use in a Workflow**.

Ranking is one pure lexical function. Unicode-normalised, case-folded tokens score
query coverage with weights 4 for name, 2 for description and 1 for structured fields;
an exact normalised name adds 4. Zero-overlap items are omitted. Ties sort by name and
exact reference. Tool-step outputs reuse the existing step catalogue's built-in tool
interfaces or the pinned item tool's declared interface. Search and usages share a
reverse-reference content projection built once per immutable collection version,
retaining at most 16 versions per content module. It is rebuilt after cache eviction or
server restart, without adding a database migration.

The ordinary conflict check includes `possible_duplicate` findings for newly added
items of the same kind, including pairs added together. Identity is excluded from
SHA-256 content digests. Identical content is `check`, with “identical to &lt;item&gt;”.
Identical tool code (excluding its header) or Unicode/case/whitespace-normalised prompt
text is also `check`. Otherwise a token-Dice similarity of name **or** description at
least `content.possible_duplicate_similarity` (default **0.85**, range 0–1) is `info`:
“similar to &lt;item&gt;, consider reusing or extending it”. Empty fields never match.
Edits and unrelated items produce no duplicate finding. Each finding links the new
item and the matching existing version in the review page. These findings use the
existing severity counts, persistence, result limit and review rules.

## As built: `source_version` inputs (M3-1, 2026-10-21)

On the wire superseded on 3 Nov by tool runs as files (below): the frozen descriptor stays, and
its selected files reach the connector as a file set by Git blob ID.

Built for [ADR-0022](../adr/0022-hosted-workspaces-and-a-source-control-port.md): a tool can
read one exact commit of a hosted source without a checkout of the source on the PC.

- **Value kind** `source_version` (destination: the Thread log) and **selector**
  `source_version@1` with `paths` (plain relative paths; empty: the whole commit). The selector
  renders the Thread's binding `source_version` (`<source id>@<commit>`, a new optional
  binding beside `corpus_version`, checked at the start to be a hosted source of the project).
  The tool turn's `versions_used.source_version` records it.
- **Frozen input** `dmw-source-version/1`: the commit, its root tree, the commit object's body
  (base64), the selection, the number of tree entries, the selected files and bytes, and the
  digest of the listing (one RFC 8785 line `{path, mode, blob, size}` per entry). Freezing
  refuses an unknown commit, a selection that names nothing or covers a link or submodule,
  and more than `[content.hosting] maximum_source_version_bytes` (2 GiB).
- **Delivery** reuses the turn's `source_read` access (feature `source_versions/1`):
  `GET …/inputs/{name}/tree` pages every entry of the commit's tree (2,000 per page, all modes,
  dotfiles included) and `GET …/inputs/{name}/blobs/{blob}` serves the bytes of a **selected**
  file only. The connector rebuilds the root tree from the listing, hashes the commit object
  to the commit ID, checks every fetched blob's ID, writes the selected files to
  `inputs/<name>/files/<path>`, and gives the tool
  `{"format": "dmw-local-source-version/1", "directory", "source", "commit", "paths", "file_count"}`.
  Blobs are cached by ID, so an update fetches only changed files.
- **Departure from the plan row**: the files come through the turn-scoped source-input path
  (the one the ADR names), not a Git clone on the PC; no Git is needed for tool runs.

## As built: `run_tool` and a participant's run of a tool (W2-6, 2026-10-28)

Built provisionally, awaiting acceptance; the detail is in
[mcp-endpoint.md, As built: `run_tool`](mcp-endpoint.md#as-built-run_tool-w2-6-2026-10-28).

- P-10's "`run_tool` is served by the connector's local MCP facade" is superseded for now:
  the server's MCP endpoint serves it, and the run goes to the Thread's connector as a tool
  turn (P-6). E-10's facade stays later work. Skills may now bundle item tools that the
  agent runs (P-11's limit to server reads no longer holds).
- P-5 holds for both routes: only a version merged into `main` runs (`tool_not_reviewed`),
  and the PC owner's profile and consent decide on the PC, with the existing approval.
- A tool run without a step: `tool_turn_requested` with `step_key` and `step` `null`. The
  agent's has `called_in` (its agent turn), opens no turn and moves no step; a
  participant's (`POST /threads/{id}/turns` with `tool`, `parameters`, `input_values`) is
  the Thread's open turn. Neither proposes anything. Inputs are given as values, so no
  selector or slot fills them; the tool's own limits apply. An `item` input given as a
  reference is not read as the item, as `fitted_values` does for steps (later).

## As built: tool runs as files (`tool_runs/2`, 3 Nov 2026)

Johannes, 3 Nov 09:02, on the connector: it "needs to be agnostic for any tooling while mainly
providing the llm support" ([source](../sources/johannes-intent-2026-11-03-connector.md)).
So the server, which owns tools, their SDK and their inputs, sends a run as files, and the
connector only stages and checks them (connector.md, "As built: the tool-agnostic connector").

- **The tool SDK is the server's** (`threads/tool_runs/sdk/`: `dmw_tool_sdk.py`,
  `dmw-tool-sdk.mjs`), versioned with the server. `tool-sdk.lock.toml` records each version's
  file digests; `just check-tool-sdk` fails when a file changes without a new version, or a
  version origin/v2 recorded changes. The SDK's tool API is unchanged; it reads the run from
  `request.json` and `run.json`.
- **`request.json`** (`dmw-tool-request/2`, `tool_runs/request_document.py`) is written by the
  server: the tool, its parameters, the model, and each input as `{value}`, `{value, files:
  true}` (a staged file set) or `{value, workspace_file: true}`.
- **Frozen inputs as file sets** (`frozen_scopes/file_sets.py`): a scope's units become
  `units/<8-digit index>`, labelled `{unit, kind}`, by SHA-256; a source version's selected
  files become `files/<path>`, by Git blob ID. Their descriptors, digests and the thread
  records holding them are unchanged.
- **Results:** the connector reports output values without kinds; the server applies the
  kinds the run declared and checks them as before (P-7), and fails a completed run whose
  `sdk_digest` is not the SDK it sent. A recorded runtime keeps that `sdk_digest`.
- **Retired:** `tool_runs/1`'s start and result, the per-kind features, and the `…/inputs/…`
  read routes. A connector without `tool_runs/2` gets `tool_runtime_unavailable` with reason
  `connector_outdated` for tool turns (decision O-1).
