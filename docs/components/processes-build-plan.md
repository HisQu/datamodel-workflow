# Build plan: processes as data, in one day

Status: proposed, 2026-10-20 · For [processes.md](processes.md),
[vector-search.md](vector-search.md), [capabilities.md](capabilities.md) and
[v1-workflow-as-processes.md](v1-workflow-as-processes.md)

Johannes believes the MVP can work end to end today, so he can iterate before showing
Patrick. The plan therefore builds a **minimal acceptance slice** first, in small work
packages that run in parallel, and only then a second wave. Every handoff to an
implementing agent includes the rules of `v2/AGENTS.md` (privacy, fictional data only,
`legacy/` read-only, one checkout, no worktrees, small commits, no AI attribution).

## The minimal acceptance slice

It proves the criterion end to end with the least new machinery:

| In the slice | Deferred to wave 2 |
|---|---|
| Item kinds `tool`, `skill`, `artifact`; `dmw-step/2` (tool kind, skills); `dmw-workflow/2` (role, sub-workflows, exports) | `capability_overrides`; Python runtime |
| Tool turns on the connector, Node runtime, **inline inputs** (one document, a label list and term cards fit in 256 KiB) | lazy blob fetch, the PC cache, the run memo |
| Built-in `run_checks@1` as a tool step | |
| Skills through DMW's MCP (`list_skills`, `read_skill`) | the synced skill folder |
| MCP: term cards, term usage, process item reads, `validate_definition` | the local MCP facade and agent `run_tool` |
| Seed: `render_annotation_guideline`, `expand_abbreviations`, skills `ontology-lookup` and `dmw-authoring`, Workflows `build_annotation_guideline`, `annotate_and_model` (few-shot examples by tags; the input sub-workflow is `prepare_subject` = expand abbreviations), `improve_this_process` | embedding, `select_few_shot_examples`, `match_equivalent_terms`, `check_trigger_coverage` |
| Workflow view: main pipeline, expandable sub-workflows and artifact sources, live progress | editing in the graph |
| Capabilities: today's matching unchanged | discovered facts, adapters, overrides item |
| Sessions: today's `continue`/`fresh` | `session/load` resume, delta input, stable-prefix warning |

## Work packages

```mermaid
flowchart LR
  WP0[WP0 Contract<br/>45 min] --> WP1 & WP5 & WP6a & WP7a & WP8a
  subgraph Server
    WP1[WP1 Item kinds<br/>tool, skill, artifact] --> WP2[WP2 step/2, workflow/2,<br/>flatten, value selectors]
    WP2 --> WP3[WP3 Tool turns<br/>in the runner]
    WP3 --> WP4[WP4 Built-in run_checks]
    WP1 --> WP6b[WP6b MCP: skills,<br/>process items, validate]
  end
  WP6a[WP6a MCP: term cards,<br/>term usage]
  subgraph Connector
    WP5[WP5 Node tool runtime<br/>and tool turn route]
  end
  subgraph Web
    WP7a[WP7a Workflow graph model<br/>and React Flow view] --> WP7b[WP7b Thread: tool turns,<br/>live overlay]
  end
  subgraph Seed
    WP8a[WP8a Seed files:<br/>tools, skills, prompts, steps] --> WP8b[WP8b Load and run<br/>the acceptance script]
  end
  WP3 & WP4 & WP5 & WP6b & WP7b & WP8a --> WP8b
```

| WP | Scope (boundary) | Touches | Needs | Done when |
|---|---|---|---|---|
| **WP0** Contract | Pydantic models for value kinds, the tool header, the skill header, `dmw-step/2` and `dmw-workflow/2` (models only); protocol additions behind feature `tool_runs/1` (`turn.start` tool variant, `turn.finished` tool outputs); example messages; `dmw-export-schemas`; connector `npm run protocol:generate` | `server/src/dmw/content/process/` (models), `server/src/dmw/threads/connector_hub/` (messages), `schema/` | — | schemas exported, examples validate on both sides, CI schema check green |
| **WP1** Item kinds | `tool` (TOML header in comments, `tomllib`), `skill` (header lines, file lines), `artifact` (`.md` and `.json`); parse, canonical checks, cross-item checks (bundled tool pinned and reviewed, artifact selector resolves); `open_*`; `render_skill` (pure); `is_reviewed(ref)` | `dmw.content.process` (new files `tools.py`, `skills.py`, `artifacts.py`, `skill_rendering.py`), item kind registry, change-set edits | WP0 | every rule has a passing and a failing test; rendered skill passes the Agent Skills validator rules |
| **WP2** Steps and Workflows v2 | `dmw-step/2` with `kind: tool`, `skills`, `tools.item_tools`, `requirements` (mapped from `/1`); `dmw-workflow/2` with `role`, sub-workflow steps, `exports`; `flatten_workflow`; selector value renderings (`subject_text`, `label_list`, `ontology_terms@2`, `item@1`); step catalogue lists built-ins and value kinds; `validate_definition` service | `dmw.content.process` (`steps.py`, `workflows.py`, `selectors.py`, `catalogue.py`, `definition_checks.py`) | WP1 | `/1` items still load; flattening tests; the seed definitions validate |
| **WP3** Tool turns | preparation of tool steps (value inputs, digests, versions used); route `{tool_runtime}` and `{server: built_in}`; `turn_requested`/`turn_finished` for tools; `step_output` per output; `propose` opens a change set with origin; reviewed-only rule (`tool_not_reviewed`); runner flattens sub-workflows at start | `dmw.threads.preparation`, `dmw.threads.services`, `dmw.threads.domain` (fold), `connector_hub` dispatch | WP2 | a fake connector completes a tool turn; a proposal appears in reviews; an unmerged tool is refused with a `problem` entry |
| **WP4** Built-in checks step | `builtin:run_checks@1` executor in module C calling B's change-set checks or a content-version check run; `check_report` output | `dmw.threads` (built-in executor), `dmw.content` (check run for a content version, if missing) | WP3 | a Workflow's `check` step shows SHACL, CQ, consistency results in the Thread |
| **WP5** Node tool runtime | connector: `turns/` tool variant; `tools/` runtime (run folder, `request.json`, permission flags, heap, timeout with process-tree kill, output cap, empty env); `dmw-tool-sdk.mjs`; profile setting `item_tools`; result mapping; journal as for agent turns | `connector/src/turns/`, new `connector/src/tools/`, `connector/src/config/` | WP0 | a fake tool: success, timeout, heap, denied read, too large output, non-zero exit; journal resume after a kill |
| **WP6a** Ontology reads for the skill | MCP `read_term_cards`, `find_term_usage` (reusing `dmw.content.conflicts` item usage); recording rules | `server/src/dmw/api/mcp/tools/`, `dmw.content.ontology` | WP0 | schema tests; recorded `references_read` |
| **WP6b** Skills and process items over MCP | `list_skills`, `read_skill`, `read_skill_file`, `list_process_items`, `read_process_item`, `validate_definition`; per-turn allowance; `propose_change_set` accepts the new kinds | `server/src/dmw/api/mcp/tools/`, `dmw.threads.services.mcp_calls.mcp_tool_calls` | WP1 (WP2 for validate) | an agent session lists and reads the step's skills; a disallowed skill is `tool_not_allowed` |
| **WP7a** Workflow view | `workflowGraph()` pure graph model with tests; React Flow (`@xyflow/react`) and `@dagrejs/dagre`; main row, collapsed inputs, expand in place, artifact source node opening the producing Workflow; route `/workflows/<ref>` | `frontend/src/features/workflows/` (new), `frontend/package.json` | WP0 (fixtures), WP2 (API) | the seed Workflow renders, collapses and expands; keyboard and screen-reader labels per the UX review |
| **WP7b** Thread additions | tool turn entries (tool, runtime, outputs, memo, duration), proposals linked to reviews, live progress overlay on the graph | `frontend/src/features/threads/` | WP3 API, WP7a | a tool step shows in the Thread and on the graph |
| **WP8a** Seed files | tools `render_annotation_guideline.mjs`, `expand_abbreviations.mjs` (written new from v1 evidence); skills `ontology-lookup`, `dmw-authoring`; prompts and steps; Workflows; fictional ontology, label list, shapes, questions, examples, documents and abbreviation table | new `server/seed/processes/` | WP0 formats | files validate offline with WP1/WP2's parsers |
| **WP8b** Load and accept | a seed command `dmw-seed-processes` (new `[project.scripts]` entry) that proposes and merges the seed as one change set in a disposable project; the acceptance script below, run by hand with a real agent and once with the fake connector in CI | `server/src/dmw/seeding/` (new), `server/pyproject.toml`, `server/tests/e2e/` | all above | the script passes |

**Parallel lanes after WP0:** server content (WP1 → WP2 → WP3 → WP4), connector (WP5),
MCP (WP6a now, WP6b after WP1), web (WP7a, then WP7b), seed (WP8a). Five implementers can
work at once; the critical path is WP0 → WP1 → WP2 → WP3 → WP8b.

## Wave 2 (in this order, each independent once the slice runs)

| WP | Scope | Depends on |
|---|---|---|
| W2-1 Embedding and few-shot selection | *revised 2026-10-20, awaiting Johannes:* Python seed tools over the pinned `embedding` package, no loopback endpoint or SDK `embed`/`topK` ([vector-search.md V-2 to V-5](vector-search.md#v-2--the-search-code-is-item-tools)); was: connector loopback embedding endpoint on the API-key route; SDK `embed`, `writeVectorSet`, `topK`; seed tools `embed_units`, `vector_query`; selector `source_scope@1`, `few_shot_examples@1`; sub-workflow `select_few_shot_examples` replacing tags in `annotate_and_model` | slice; Q-80 (f) |
| W2-2 PC cache, lazy fetch, memo | `POST /connector/blobs`, connection read token in the hello; content-addressed cache with LRU bound; run digest memo; derived data store | slice |
| W2-3 Capability facts | capability report v2; discovery adapters (`/models`, OpenRouter-style, Ollama-style, Gemini-style, Anthropic-style) with fixtures; `capability_overrides` item; resolution with sources; route picker shows sources; remove `model-capabilities.toml` | slice |
| W2-4 Session efficiency | journal native session IDs; ACP `session/load` before `fresh`; `seen_through_entry` and delta input; stable-prefix warning; warm adapter pool for isolated steps; MCP auth memo | slice |
| W2-5 Skill folder sync | `skills_directory` per agent; render to the session folder before `session/new`; record delivery mode | slice |
| W2-6 Local MCP facade and `run_tool` | the connector serves the agent's `dmw` MCP; cached reads; `run_tool` for item tools; locally answered calls in the turn result | W2-2 |
| W2-7 Remaining seed processes | `match_equivalent_terms`, `check_trigger_coverage`, `draft_competency_questions`, `guideline-lookup` skill | W2-1 |
| W2-8 Reuse the Ontology-Development tools and MongoDBAPI (NFR-17, draft) | after the MVP 1 sign-off: replace `render_annotation_guideline.mjs` and `check_trigger_coverage.mjs` with Python tools that import `rg_ontology_processor` (`HisQu/Ontology-Development`, pinned), improving the package by pull request where DMW needs more ([carry-over CO-4](../carry-over/carry-over-matrix.md)); check whether MongoDBAPI should load the local RG store instead of `tools/rg`'s own loader, and put the trade-off to Johannes (CO-5) | MVP 1 sign-off; the Python tool runtime |

## Acceptance script

Fictional data, a disposable project, one connector with Claude Code (and once with an API
key).

1. `dmw-seed-processes --project demo` proposes and merges the seed. The Workflow library
   lists the seven Workflows (four in the slice).
2. Open `annotate_and_model` in the Workflow view: five main steps in a row; the input
   `prepare_subject` and the guideline source are collapsed; expanding shows the
   `expand_abbreviations` step and the `build_annotation_guideline` graph.
3. Start a Thread from `build_annotation_guideline`. The tool step runs on the connector
   with no prompt; a change set with the guideline artifact appears in Reviews; a curator
   merges it.
4. Start a Thread from `annotate_and_model` on one fictional document. The connector runs
   `expand_abbreviations` (tool turn, inline input, output in the log); the agent
   annotates with the guideline and tagged examples; a participant confirms the
   annotations; the agent proposes a data model change, calling `read_term_cards`,
   `find_term_usage` and `search_ontology_terms` as the `ontology-lookup` skill says; the
   `check` step shows SHACL and consistency results, including one shape violation the
   fictional proposal triggers on purpose.
5. In the same Thread: "@agent the annotate step should also mark offices; change the
   process." The agent reads the Workflow, step and prompt, validates, and proposes one
   change set with the prompt, step and Workflow edits. A curator merges it.
6. Fork the Thread at the review entry onto the new Workflow version and rerun `annotate`.
   The new turn names the new prompt version; the old Thread is unchanged.
7. Try to run a step whose tool is only in an open change set: a `tool_not_reviewed`
   problem entry, nothing runs.

## Risks for today

| Risk | Fallback |
|---|---|
| WP3 takes longer than planned | Ship the slice with the tool step run only from a Workflow (no ad-hoc tool runs) |
| The Node permission flags behave differently on Windows | Run without them for the demo, with reviewed seed tools only, and note it in the Thread; fix after |
| React Flow layout effort | Fixed left-to-right positions from the flattened order; dagre after |
| The agent does not follow the skill | `requested` use plus the turn note; the skill body is short and imperative |
