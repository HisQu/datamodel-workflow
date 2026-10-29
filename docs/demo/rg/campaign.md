# The RG process campaign: building the v1 workflow inside DMW

Status: brief, 2026-10-20. Run once the RG project's foundation, the binding mechanism and
the vector-search framework are in place.

**The model this campaign built on is no longer current (2026-10-21).** It used the old
core (`core@d9cb1be6`, `rg:`) and extended it with 19 classes and 2 properties. The RG
model now builds strictly on Daniel Motz's FCO 0.7.0 and RGO 0.5.0; the old core, its
shapes, examples and the campaign's classes leave `main` through DMW's own change sets
([phase 3](ontology-move-phase-3.md)), and the build-out Workflow proposes what the
campaign's entries need fresh. This file records the campaign as it ran; its saved runs
and history stay readable at the versions they name.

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

Recorded during the run of 2026-10-20 (stack on its own ports, process engineer Codex
`gpt-6.1-sol` through codex-acp 2.2.2; Claude Code's login on this PC had expired). Each
finding says what happened, its severity, and what was done: **fixed** (code and test in
this campaign), **worked around**, or **roadmap** ([roadmap-inputs.md](../../roadmap-inputs.md)).

| ID | Finding | Severity | Done |
|---|---|---|---|
| RGC-1 | **Codex is not held to the permission profile.** Under `dmw_tools_only` (read, write, execute: deny) Codex read the repository with PowerShell and ran the server's Python in its first turn: codex-acp never sends `session/request_permission` for a command its own `read-only` sandbox allows. With `profile = "user"` (the template's default) it also brought the user's ChatGPT apps (GitHub with merge rights, Sites, Canva), plugins (computer use, browser), sub-agents, image generation and the user's own MCP servers (`node_repl`, `t3-agents`) into the Thread. | high (security) | **fixed in part:** the connector now sets `CODEX_CONFIG` for every Codex session from the profile (`codexSessionConfig.ts`): apps, plugins, computer and browser use, sub-agents, goals and image generation always off; shell, unified exec and code mode off when `execute` is denied; web search off when `fetch` is denied. Verified live: the shell, apps and plugins are gone. **Still open (roadmap):** the user's own MCP servers stay, because codex-acp replaces the `mcp_servers` key with DMW's server and Codex merges it with the user's. Only `profile = "dedicated"` (its own `CODEX_HOME`, one `dmw-connector agents login codex`) removes them; the template should default to it. For the rest of the campaign every request told the agent to use DMW's tools only, and every turn's non-DMW calls were checked. |
| RGC-2 | **The formats reference lags the engine.** "Process item formats", which `dmw-authoring` bundles, does not document `ontology_terms@3`, `annotation_properties_from`, `dmw-term-properties/1`, `item@1` as a tool input, or the edit syntax of `propose_change_set` (`create` without `item_id`, `remove`, `based_on`, a second commit with `change_set_id` and `expected_head`). The agent went to the server's source code to find out. | medium | worked around: the curator gave the facts in the request; the process engineer adds them to the reference in the first task's change set. Roadmap: generate the reference from the format models, so it cannot lag. |
| RGC-3 | **`validate_definition` checks one item alone.** It cannot resolve a reference to another item proposed in the same change set, so a step pinning a new prompt fails validation until the prompt exists. | medium | roadmap: validate a list of edits together, as `propose_change_set` plans them. |
| RGC-4 | **A new item can only be named in the same commit by an ID the agent invents.** The agent made up `01a15900-7a60-7000-8000-4e7e8f10c001` to point the skill at the new artifact; the server accepted it (seeds need given IDs). | low | sent back: create first, let the server mint the ID, then reference it in a second commit. Roadmap: refuse agent-given IDs on create, or offer a local reference (`"new:conventions"`) resolved in the plan. |
| RGC-5 | **The agent cannot read an open change set.** To answer a review it needs the head's items and the curator's comments; `read_process_item` reads the Thread's bound version, and no MCP tool reads a review's decisions and comments. | medium | worked around: the curator pasted the comments into the Thread and rebound it to the change set's head (`PATCH /threads/{id}/settings`). Roadmap: an MCP `read_change_set` (items at head, decisions, comments, findings) for the Thread that opened it. |
| RGC-6 | **A reply turn in a Workflow Thread has no DMW tools.** After the Workflow ends, `@agent` replies get the Thread's `reply_tools` (empty by default), so a revision needs the step run again with the review as its input. | low | worked around: the assistant step was run again (`POST /threads/{id}/turns`, `kind: step`). |
| RGC-7 | **Process search does not list ontology modules.** `find_process_items` and `list_process_items` cover process kinds only; the agent read the module names from the seed files. | low | roadmap: list ontology modules (name, IRI, term count) in a process-side read, or name `read_ontology_slice` in the skill. |
| RGC-8 | **`validate_definition` checked against `main`, not the Thread's bound version.** Every read tool uses the bound content version, so after the curator bound the Thread to the change set's head the agent could read its new artifact but validation still said "No artifact has this item ID". | medium (bug) | **fixed:** the MCP tool validates at the Thread's bound content version (`ProcessItems.validate_definition(at_commit=…)`; the HTTP form route keeps `main`); test `test_validation_sees_the_change_set_a_thread_is_bound_to`. |
| RGC-9 | **A sent-back change set stays sent back after the agent's new commits.** Approve and merge are refused until someone calls `resubmit`, and the agent has no tool for it; the binding also has to be moved to the new head after every commit. | low | worked around: the curator resubmitted and rebound. Roadmap with RGC-5. |
| RGC-10 | **The assistant step cannot find documents.** It has `read_source_text` but no corpus listing or search, so the process engineer could not pick entries for the corpus description and asked for references. | low | worked around: the curator gave six document references. Roadmap: offer `search_corpus` to steps that author corpus-facing items. |
| RGC-11 | **Embedding tools are refused, twice, by design gates, not by consent, the launcher guard or the wheel.** The server's turn preparation refuses every tool whose header says `model_use` other than `none` (`threads/preparation/tool_turns.py`: `tool_runtime_unavailable`, "Tools that call a model run once the connector's embedding endpoint exists"), and the connector's admission refuses the same (`connector/src/turns/toolTurnAdmission.ts`: "This connector does not run tools that call a model yet"). The wheel (`embedding-0.5.0`, `just tool-wheels`) and the model (`paraphrase-multilingual-mpnet-base-v2`, 1.1 GB) are on this PC and would load from `model_folder()`. Separately, the `few_shot_examples@1` selector of V-7 is not built, so a proposing step could not render selected examples even with the `item_refs`. | medium (blocks few-shot by similarity) | **fixed (built provisionally, awaiting acceptance of V-4 and V-7):** Johannes decided (2026-10-20) that a tool running the local model from `model_folder()` needs no route, key or payment. An embedding tool now names its model in a `[model]` table (`location = "local"`, ID, revision, dimension); both gates let it run with `provider_contact: none`, and the model identity is in the run, its digest and the reported runtime. `location = "api"` stays refused until GTA builds it (ADR-0020). `few_shot_examples@1` renders examples from a ranking (`item_refs`), tags or pinned items ([vector-search.md, As built](../../components/vector-search.md#as-built-local-embedding-tools-and-few_shot_examples1-2026-10-20)). Beyond-the-bar item 1: see "Few-shot examples by similarity" below. |
| RGC-12 | **The consent prompt names the Thread's host as a tool's author.** For tools the process engineer wrote, `tools approve` shows "Author: Ada Curator"; that an agent drafted it in a Thread is not shown. Four eyes still held (the merge waited for Ben Reviewer). | low | roadmap: show "drafted by <agent> in Thread …, proposed by <host>" in the review and the consent prompt. |
| RGC-13 | **A corpus update records no source revision.** The import's provenance names the tool, runtime and import digest, but not RG_data `335bd2dc`: the path came in as text, so the run hashed no workspace file. | low | worked around: the merge reason names the source commit. Roadmap: ingestion tools take a `workspace_file` (hashed by the connector) and may report source revisions in the provenance. |
| RGC-14 | **No way for an agent or a tool to use a large reference artifact.** The historians' taxonomy is 624 KB: above the 256 KiB inline limit for tool inputs (`[threads.tools] maximum_inline_input_bytes`, tied to the connector's frame limit) and too large to read whole in a turn; no MCP tool searches inside an artifact. So the propose step could not show taxonomy near-equivalents, which the bar requires. | medium | worked around: a reviewed matching tool reads the reference file from the opted-in workspace and checks its SHA-256 against a bound settings artifact. Roadmap: blob fetch for large tool inputs (W2-2) and an artifact search tool. **Fixed 29 Oct (TR-B1b-01):** the tool gets the bound vocabularies by reference (`reference_vocabularies@1`), paged and digest-checked by the connector; the workspace copy is gone. |
| RGC-15 | **The server process was stopped from outside three times** (no error in its log) while other agents worked on the same PC. | low (environment) | worked around: the campaign server runs under a restart loop; turns in flight at a stop were re-run. |
| RGC-16 | **After a server restart the connector dispatched nothing.** Turns re-queued by the server stayed `queued` for ten minutes while the connector, online again, still held four adapter processes of the interrupted sessions (its limits are two turns and four agent processes). To reproduce: start two agent turns on one connector, stop the server process while they run, start it again; the connector reconnects and the re-queued turns wait until the connector itself is restarted. | medium | worked around: the connector was restarted (by PID); the queued turns then ran. Belongs to the audit's connector lifecycle supervisor package (AUD-18 to AUD-22), not fixed here. |
| RGC-17 | **Fuzzy matching ranks short abbreviations badly.** In the candidates table, "prov." and "disp." find the taxonomy's `Einfache_Provision`, `Pfründenvergabe` and `Dispens`, but "vac." and "ob." match archival signatures. | low | **fixed in the app:** a new version of `match_term_candidates` ranks trigger forms first (exact or at a word edge, then by prefix) and only then by WRatio, with a Reason column; on RG 7 10700441, "vac.", "resign.", "litig." and "quond." now find Vacancy, Resignation, Litigation and DeceasedStatus first. Still open: the abbreviation table's expansions as extra forms. |
| RGC-18 | **Change sets have no description.** `propose_change_set` (MCP and HTTP) takes only a title, while the conventions and the propose prompt ask for each term's evidence and near-equivalents "in the change set description". The process engineer put the evidence into each term's `skos:example` instead. | medium | not fixed: the smallest fix (an optional Markdown `description` through the MCP tool, the API and the review page) touches `change_set_bodies.py`, `project_change_sets.py`, `reviews.py`, `api/mcp/tools/outputs.py` and the OpenAPI files, all with another lane's uncommitted changes at the time. Roadmap. |
| RGC-19 | **Parallel proposals from one base duplicate terms.** Entries 1 and 2 ran their propose steps on the same content version, and both added `rg:Dispensation` and declared `rg:stringInRG`. Nothing tells the second proposal that the first was merged. | medium | worked around by serialising: entry 1 merged first, entry 2's propose step re-run on the new main. Motivates the "Update change set" (refresh before merge) Workflow Johannes decided on, built by another lane. |
| RGC-20 | **Idle Thread sessions hold agent processes, and the next Thread waits forever.** Steps with `session: thread` keep their adapter process after the turn. With five campaign Threads the connector held five adapter processes (`maximum_agent_processes` defaults to 4), and a new turn stayed `queued` for over 20 minutes with no message. To reproduce: run agent turns in more Threads than the process limit, then request one more. | medium | worked around: `[limits] maximum_agent_processes = 12` in this PC's connector configuration and a connector restart. Roadmap with RGC-16 (lifecycle supervisor, AUD-18 to AUD-22): evict the least recently used idle session, and tell the Thread why a turn waits. |
| RGC-21 | **"Revise them first" does nothing.** The "Draft competency questions" Workflow's `decide` step offers the choices keep and revise, but the Workflow is a plain sequence: after "revise" it runs `check` on the unrevised change set and ends. | low | worked around: the curator ran the `draft` step again by hand. Roadmap: a choice that routes (non-sequence Workflows, roadmap §5) or a human step that sends the change set back. |
| RGC-22 | **The propose step cannot read what it proposed.** Asked to rename a class, the process engineer found the affected few-shot example with `find_term_usage` but could not read it: `read_process_item` is not among the step's tools (and few-shot examples are no process kind). It refused to rewrite the example blind. | medium | not worked around: the rename `RenewedProvisionMatter` → `RenewedProvision` is left as an open item for review. Roadmap with RGC-5 (`read_change_set`). |
| RGC-23 | **Curator messages between step runs did not reach the agent.** Two messages with the example's file (6,500 and 15,300 characters; one 22,000-character message is refused by `maximum_message_characters`) were posted before re-running the propose step; the agent answered as if it had not seen them. The step uses `context_compaction: fit_to_budget`, which probably dropped them; the Thread shows nothing about it. | medium | roadmap: a step turn records which Thread messages it passed on and which it dropped, and the Thread shows it. |
| RGC-24 | **Saved runs replayed scrapped proposals as open ones.** The exporter records every change set a Thread proposed; the replay left a proposal a curator had scrapped open in the new project. | low | **fixed:** the recording keeps `scrapped` and the reason, the replay scraps it again (`test_saved_run_replay.py`). |
| RGC-25 | **No step could propose shapes once modelling change sets kept them out**, as the conventions now say. | low | worked around in the app: the process engineer authored a "Draft shapes" Workflow (reusing "Describe the request" and "Run the checks"). |
| RGC-26 | **A reference vocabulary keeps its trigger forms in its own namespace.** The historians' taxonomy writes `stringInRG` and `stringInRGX` under `http://hisqu.de/rg_ontology/ontology/`, so the matcher, reading triggers through the core's Term properties, never saw its 796 word forms. | low | **fixed in the app:** "Reference vocabularies" names each vocabulary's `trigger_properties`; the taxonomy's categories now rank by trigger ("vac." → `Vakanzgrund_*`, "litig." → `Gerichtsprozess`, "nova prov." → `Neue_Provision`). |
| RGC-27 | **No selector gives a tool the whole corpus.** `check_trigger_coverage` takes the corpus as `text_units`, but the selectors read only the Thread's subject (`subject_text`), so no step can run it over the bound corpus; the process engineer stopped and said so. | medium | roadmap: source scopes (vector-search V-1; another lane's work in progress). Until then the coverage check has no Workflow. |
| RGC-28 | **Python tools had no temporary folder.** A tool process starts with an empty environment and may write only under `out/`, so `tempfile` found no usable directory and the Embedding package's index update failed in `embed_units` ("No usable temporary directory found"). | high (blocked every embedding tool) | **fixed:** every run folder gets its own `tmp/`, writable and deleted with the run; the Python runtime names it in `TMP`, `TEMP` and `TMPDIR` (`runFolder.ts`, `pythonToolRuntime.ts`; test "gives the tool a temporary folder of its own"). |
| RGC-29 | **A linked model folder was refused.** This PC's campaign connector links `connector-data/models` to the folder `just embedding-model-fetch` filled; the package resolves the link, and the launcher refused the resolved path (`DMW_ACCESS_DENIED … snapshots/4328cf26…/config_sentence_transformers.json`). | medium | **fixed:** the run's grants name the derived-data and model folders both as configured and where a link points (`toolRunner.ts`; test "reads models from a model folder the PC owner linked elsewhere"). |
| RGC-30 | **The consent prompt does not name an embedding tool's model.** `tools approve` shows the tool, version, reviewers, runtime and dependencies, but not the `[model]` the version will load. | low | roadmap: show model ID and revision in the consent prompt and on the review page. |
| RGC-31 | **`maximum_examples` also caps the candidates.** When `few_shot_examples@1` feeds a tool (tags or items), the same 1 to 20 bound limits how many examples are ranked; the process engineer flagged it. Five candidates exist today. | low | roadmap: the `items` form of source scopes (V-1) for candidate sets, keeping `few_shot_examples@1` for what a prompt shows. |

## Results (2026-10-20)

Everything below was proposed by the process engineer (Codex) in the RG project and
merged after the curator's audit; tools also had Ben Reviewer's second review and the PC
owner's consent. The saved runs are in
[`server/seed/rg/rg-derived/saved-runs-after-library/`](../../../server/seed/rg/rg-derived/saved-runs-after-library/README.md).

- **Process:** reuse-first `dmw-authoring` and the Process modelling conventions (GW-0);
  binding-driven prompts, steps, guideline renderer and coverage check (Corpus
  description, Term properties); "Update the corpus from document records" (used for the
  reviewed corpus update to RG_data `335bd2dc`); "Find term candidates" (core and
  historians' taxonomy, before the proposal); "Draft shapes".
- **Ontology:** 19 classes and 2 properties extending the core's Event and State, each
  backed by two entries (listed in the starter set); one curator rename
  (`RenewedProvision`, `ProvisionSiNeutri`).
- **Shapes:** "RG core shapes", thirteen SHACL Core node shapes after the
  [shapes brief](../../research/rg-shapes-brief.md), each with a recorded failing case;
  the merged examples conform with 32 warnings.
- **Term candidates:** trigger-first ranking and the taxonomy's own trigger properties (RGC-17, RGC-26).
- **Data:** four reviewed annotation sets, the starter example set "Starter examples:
  modelling", 21 labels for the merged classes, and the guideline rebuilt with their
  trigger forms; one general competency question; one extraction run.

## Few-shot examples by similarity (2026-10-20, evening)

Beyond-the-bar item 1, after RGC-11 was fixed (commit `e16d5348`): local embedding tools run,
and `few_shot_examples@1` renders ranked examples. **Corrected 2026-10-21:** this was
an agent's choice, wrongly credited here to Johannes: multilingual MPNet
(`paraphrase-multilingual-mpnet-base-v2`, revision `4328cf26…`, 768 dimensions) on raw
text, fused with a lexical ranking by RRF `k = 60`, from an agent's
[embedding evaluation proposal](../../research/embedding-evaluation.md#phase-2).
Johannes had decided to reuse v1's dense Embedding flow, including expansion (Q-80 (a),
(f)), and [challenged this deviation](../../sources/johannes-intent-2026-10-21.md#verbatim).
It is being reverted through [DMW change sets](v1-parity.md#corrective-library-plan-corrected-2026-10-21).
The authoring, timings and ranks below are historical evidence of the hybrid build,
not a decision or retrieval-quality endorsement by Johannes.

**Authoring (process engineer Codex `gpt-6.1-sol`, Thread "Few-shot examples by similarity:
embed, rank, fuse", no non-DMW calls).** Two change sets:

- **Tools** (`01a159ea…`): `embed_units` and `vector_query` (`model_use = "embedding"`, the
  `[model]` table above; both call the pinned Embedding 0.5.0 CLI in-process),
  `lexical_match` (BM25, k1 = 1.2, b = 0.75, no dependencies) and `merge_rankings` (RRF,
  equal weights, depth 100). Sent back twice: the `derived` manifest copied the package's
  build report, with an absolute path on the PC and per-run counts (so the same index got a
  new digest each run, and a local path would reach the server's log); dead helper code;
  segment markers (`[head]`, `[subentry.1]`) counted as BM25 tokens; then a wrong key into
  the report, which nests the summary under `index` (the brief had not said so). Approved by
  the curator and by Ben Reviewer, merged, and consented to by the PC owner per version
  (four prompts).
- **Steps and Workflows** (`01a159eb…`): sub-Workflow "Select similar examples" (embed the
  `modelling`-tagged examples, rank densely and lexically against the subject, fuse, export
  `examples`), new versions of the modelling Workflow, the propose step (`{examples}`:
  `few_shot_examples@1`, ranking from input `similar`, at most 3, reduced before
  `questions`) and its prompt. Sent back once: it pinned tool versions that never reached
  `main`, and the query was rendered `plain` while the candidates carry segment markers, so
  the exact-match exclusion could not fire. Merged after the fix.

**Run** on RG 6 10605564 (Ulricus de Bickenbach: *nova provisio* of a provostship vacant by
death, acceptance, dispensations for incompatible benefices, a bull reading and an
extension), a new entry outside the starter set, CPU only (AMD Ryzen 7 7800X3D). The first
runs found RGC-28 and RGC-29, fixed on the spot:

| Step | Tool | Time | Note |
|---|---|---|---|
| Embed the candidates | `embed_units` | 14.1 s | 5 examples; Python start, torch import and model load dominate; the tool environment was installed once before (38 s) |
| Dense ranking | `vector_query` | 11.1 s | almost all model load; the search itself is milliseconds |
| Lexical ranking | `lexical_match` | 0.6 s | |
| Fusion | `merge_rankings` | 0.2 s | |

The index (FAISS Flat with vectors, mapping and manifest) is **36.7 KB** for 5 documents, in
the PC's derived data under its digest. Every run recorded `provider_contact: none` and the
model identity in the run and in the reported runtime.

| Example (all tagged `modelling`) | Dense (cosine) | BM25 | Fused (RRF) | In the prompt |
|---|---:|---:|---:|---|
| RG 7 441: litigation, **renewed provision**, vacancies | **0.737** (1) | 12.92 (2) | 0.0325 (1) | 1st |
| RG 5 240: granted **dispensations**, qualifications, benefice holdings | 0.703 (3) | **13.13** (1) | 0.0323 (2) | 2nd |
| RG 3 58: mandate to provide, retention **dispensation**, vacancy | 0.721 (2) | 11.78 (3) | 0.0320 (3) | 3rd |
| RG 9 5046: acceptance under an expectative grace, conditional provision | 0.645 (4) | 8.52 (4) | 0.0313 (4) | no |
| RG 1 377: plenary remission for a married couple (seeded, 83 characters) | 0.562 (5) | 2.45 (5) | 0.0308 (5) | no |

**Are the examples sensible?** Yes, for this entry. The three chosen are the three starter
examples that share its matters: RG 7 441 has the same *de nova prov.* … *vac. p. o.* pattern,
RG 5 240 the dispensation to hold incompatible benefices, RG 3 58 a dispensation with a
vacancy. RG 9 5046 (expectative grace) is the starter example with least in common, and the
seeded remission is last on both rankings. Dense and lexical agree on the top three and on
the order of the last two. Tagging alone would have given the proposal all five in creation
order, the seeded remission first. **Compared with the four starter examples:** the
similarity selection is three of them, minus the least related one. Limits: five candidates
show the mechanism, not retrieval quality; the dense scores of the top three lie within
0.034; texts are cut at 128 tokens (the evaluation's chunk means need a package change).

**Proposal.** The propose step (Codex) read the three examples (`references_read` names the
exact versions and the ranking's entry; the prompt was 125,000 characters, no compaction
needed) and proposed change set `01a15a07…`: `BullReading` and `GraceExtension` as
subclasses of `Event` (each backed by two entries), the entry's few-shot example and one
competency question; checks pass with 62 warnings. **Left open** for Johannes and the
historians: new ontology classes need their judgement, and this run's purpose was the
selection. A setup slip, not a finding: the Thread first ran under `dmw_tools_only`, so the
term matcher had no workspace; the earlier modelling Threads used `annual-reports`.

## Term alignment enforced by DMW (2026-10-20, evening)

Johannes, on whether `BullReading` and `GraceExtension` (`01a15a07…`) match the historians'
taxonomy: "that needs to be modelled and enforced through the DMW itself not by us here
decided but encodeable in the workflow", and on the design: "then do that and upgrade the
workflow step that way" ([verbatim](../../sources/johannes-intent-2026-10-20.md#term-alignment-enforced-by-dmw-same-day-verbatim);
design: [checks.md, TA](../../components/checks.md#term-alignment-against-reference-vocabularies-ta)).
The taxonomy has both concepts: *Gnadenerweiterung* (`exten.`, `extensio`, `amplificatio`;
parent `Nachbesserung`) and „(Korrektur-) Lesung einer Bulle" (`l. b.`; the reading of the
bull **or the payment of the seal tax**, in the tax registers). The proposal put the first
under `Event` with one trigger and defined the second so that it excludes correction.

**Engine** (commits `c18787f7`, `5d7e1b34`): model checks read the bound reference
vocabularies and the change set's new terms as two context graphs; a pinned library's model
shapes check the project; the review page shows each mapped pair's definitions side by
side; PS-13 joins the library's process shapes.

**Authoring (process engineer Codex `gpt-6.1-sol`, Thread "Term alignment with reference
vocabularies, enforced by DMW", `01a15a46…`, and a "Draft shapes" Thread, `01a15a51…`).**
The brief named the design, not the two classes. Four change sets, merged after the
curator's audit:

| Change set | What | Review |
|---|---|---|
| `01a15a48…` (A) | "RG bindings": `reference_vocabularies` → "Reference vocabularies", `term_properties` → "Term properties"; "Find term candidates" reads both by role (the same version lane B's library seed pins) | merged as `c743ac50` |
| `01a15a4c…` (C, D) | Generic alignment rules in the "Propose the model change" prompt; RG specifics (trigger IRIs on both sides, the segment reference form, the taxonomy as bound reference) in "Modelling conventions for the RG"; a new `match_term_candidates` that shows every trigger form, whole definitions and parents (it had cut the Bulle's definition at "bzw.", the half about the seal tax); the propose step and the Workflow repinned | merged as `a607668c`; the tool had Ben Reviewer's second review and the PC owner's consent |
| `01a15a50…` | "Draft shapes" may propose temporary fictional fixtures (an ontology module, a fictional reference vocabulary and its test binding) with mandatory cleanup | merged as `f68125ce`; wider than asked; stack only (RGC-32) |
| `01a15a54…` (B) | "DMW term alignment shapes", AL-1 to AL-5, test-first: the fixture commit gave exactly one finding per rule (check run `01a15a56…`), none on the conforming class; the cleanup commit removed every fixture and restored RG's bindings | sent back once: an invented item ID (RGC-34), shapes minted in DMW's `dmwt:` vocabulary, targets on every typed node; merged as `883a2cbb` |

**The checks find the gaps on their own.** The module of the original proposal `01a15a07…`,
replayed on the upgraded `main` (demonstration change set `01a15a67…`, scrapped), first as
it was:

> violation AL-3: term `rg:GraceExtension`, trigger `exten.`, matches reference concept `…/Gnadenerweiterung`, trigger `exten.`, ignoring case and whitespace, but has no mapping to it.
> violation AL-3: term `rg:BullReading`, trigger `l. b.`, matches reference concept `…/Korrektur-_Lesung_einer_Bulle`, trigger `l. b.`, ignoring case and whitespace, but has no mapping to it.

plus AL-1 (no mapping or reason) and AL-2 (no original-text evidence) for both. Then with
only the two `skos:closeMatch` mappings added:

> warning AL-4: term `rg:GraceExtension` maps to reference concept `…/Gnadenerweiterung`; named parent `rg:Event` neither equals nor maps to reference parent `…/Nachbesserung`; provide dmwt:parentDifference.
> warning AL-5: term `rg:GraceExtension` has an exact/close mapping to reference concept `…/Gnadenerweiterung` but lacks trigger forms: amplificatio, extensio.
> warning AL-4: term `rg:BullReading` maps to reference concept `…/Korrektur-_Lesung_einer_Bulle`; named parent `rg:Event` neither equals nor maps to reference parent `…/Ereignis`; provide dmwt:parentDifference.

**Re-run on RG 6 10605564** (fork `01a15a5f…` of `01a159f3…` after the curator's annotation
review, so the reviewed annotations are the same): the new candidates (84 KB; 62 KB before)
showed the whole definitions; the propose step read them and proposed `01a15a65…`. Its first
head drew the parent and trigger findings above (in the agent's account; the run itself cannot be
read back, RGC-35), and Codex answered them in the ontology:

- `BullReading` `skos:closeMatch` *(Korrektur-) Lesung einer Bulle*, definition now "an
  administrative reading or correction-reading of a bull", a `skos:scopeNote` that the
  reference also covers the seal-tax procedure and this class does not assert payment, a
  `dmwt:parentDifference` (core `Event` versus *Ereignis*), and three `dmwt:attestedIn`
  segment references for `l. b.` in 10605564 and 10605263.
- `GraceExtension` `skos:closeMatch` *Gnadenerweiterung*, a `dmwt:parentDifference` (the
  core has no general subsequent-amendment class for *Nachbesserung*), and two attested
  occurrences of `exten.` (10605564, 10505982). `extensio` and `amplificatio` are left out
  for want of an original-text occurrence; the final head keeps that one warning (AL-5).

The review page's "Reference alignment" panel shows both pairs side by side. **Left open**
for Johannes and the historians, with `01a15a07…`: whether *Lesung einer Bulle*, which
includes paying the seal tax, is a close match of a reading event, and whether
`GraceExtension` belongs under a *Nachbesserung*-like parent.

**Findings**

| ID | Finding | Severity | Done |
|---|---|---|---|
| RGC-32 | **No step could author shapes that test new terms.** The process assistant may not propose shapes or ontology modules; "Draft shapes" proposed shapes and few-shot examples, but alignment rules fire only on new ontology terms. | medium | worked around on the campaign stack: a reviewed "Draft shapes" version may propose temporary fixture modules and artifacts with mandatory cleanup. Not in the library seed: PS-13 rejects it there (a step that can change the ontology without term candidates), which is right. Roadmap: the fixture scope of audit proposal 5, so fixtures never touch the real model. |
| RGC-33 | **A review posted as a Thread message did not reach the re-run step** (RGC-23 again): the draft step answered as if the curator had not written. | medium | worked around: the review became the step's `request` input through the Workflow's own human step. |
| RGC-34 | **An agent-invented item ID was accepted again** (RGC-4): `01a15a52-a111-7000-8000-000000000001`. | low | sent back; the replacement has a DMW-minted ID. Roadmap with RGC-4. |
| RGC-35 | **An earlier head's check run cannot be read**: the API shows the latest run, so the first head's findings of `01a15a65…` survive only in the agent's account. | low | roadmap: list a change set's check runs by head. |
| RGC-36 | **The campaign stack predates the library split** (no library project, bindings or process shapes). Items whose seed version is the stack's predecessor were exported unchanged; the four that lane B had edited in the seed were merged three-way and repinned. | low | worked around; see "Seeds" below. |
| RGC-37 | **AL-4 warns about a reference concept with several parents** (found in the code review, 2026-10-20): each reference parent is compared on its own, so a term whose parent equals one of them is still warned about the others. The historians' taxonomy has five concepts with more than one parent. | low | open: through the app, as a reviewed change set to "DMW term alignment shapes", then exported to the seed. Warn only if no reference parent equals or maps to the term's parent. |
| RGC-38 | **AL-5 compares trigger forms exactly; AL-3 ignores case and spacing**: `exten.` against the reference's `Exten.` is the same form for AL-3 and missing for AL-5. | low | open: with RGC-37, AL-5 normalises forms as AL-3 does. |

**Seeds.** `dmw-seed-export` from the stack gave the alignment shapes, the matcher and
"Find term candidates" byte for byte (their seed versions were the stack's predecessors) into
`server/seed/library/`, with their provenance. The propose prompt and RG's conventions had
diverged (lane B's PS-1 descriptions and role wording): each is a three-way merge of the
stack's predecessor, its reviewed new version and the seed file, then `repin.py` repinned the
propose step and the modelling Workflow. The widened "Draft shapes" stays on the stack: with
it, seeding the library stopped at PS-13 (RGC-32). The RG bindings in `seed/rg` already bind
both roles.
