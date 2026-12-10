# The DMW library: generic process items, and the rules of the process graph

A **library** is a project whose process items other projects pin and run unchanged, each
with its own data ([process-governance.md](../../../docs/components/process-governance.md)
PG-5, ADR-0021). Its items read project data only by **role**; a project's bindings
artifact (`dmw-bindings/1`) pins a library version and binds each role to one of its own
items. Nothing is copied.

| Items | What they are |
|---|---|
| `workflows/`, `steps/`, `prompts/`, `tools/`, `skills/` | The generic processes the RG campaign authored in the app ([campaign](../../../docs/demo/rg/campaign.md)): modelling mode (annotate, review, term candidates, propose, check), whose annotating and reviewing steps are "Annotation mode: annotate the entry", a Workflow of its own that Modelling mode runs as its first part `annotation` (Johannes, 2 Nov: "a 'subworkflow' that can then be reused as part of the overall workflow"; P-13, and the `workflow-authoring` skill's worked example of nesting), few-shot examples by dense similarity as in v1 ("Select similar examples": `embed_units` and `vector_query` over the accepted examples tagged `modelling`, abbreviations expanded with the Embedding package's table, top 3, a persistent index; `lexical_match` and `merge_rankings` serve equivalent-term matching only), draft competency questions, draft shapes, the annotation guideline, the corpus update from document records, improve this process (purpose `change_process`: what "Ask the agent" on an item or a form starts, as its proposal step gives the change set to review; ADR-0031 D3, built provisionally 2026-11-25); and "Import pinned ontology modules" (built provisionally 2026-10-20 for the RG ontology move, OM-P-3): another team's ontology files from a git clone in the workspace, unchanged and pinned by commit and SHA-256, for curator review, and every repin; "Extraction: extract instance data" (M3-4, built provisionally 2026-10-21: one entry against the pinned model, individuals and statements with evidence through `submit_instance_data`, a human review, `derived_from` the modelling Workflow; it cannot change the model; [workflows.md](../../../docs/components/workflows.md#as-built-instance-data-extraction-m3-4-lane-x-2026-10-21)); "Correct knowledge data" (M3-7, built provisionally 2026-10-21: one `review_output` step, the same "Review the instance data" step, bound to `@fork_point`, so a Thread forked at a published result reviews exactly that result and the corrected one keeps its individuals; [companion-proposals.md CP-2](../../../docs/components/companion-proposals.md#cp-2--choices)); "Clean up memories" ([memory.md MEM-6](../../../docs/components/memory.md#mem-6--cleanup-is-a-workflow), built provisionally 2026-10-21): the four built-in cleanup tools with MEM-9's default periods, and a human step where owners keep or retire their stale memories; and "Ingest text documents" (moved from the text-corpus seed, built provisionally 2026-10-27, F16): the reviewed tool `convert_text_documents` (pins `tools/text-corpus`) converts the files of the bound source version, staged for the run, by the rules bound to `segmentation_rules`, and proposes them as an import into the Thread's corpus; a participant checks the findings; a curator merges; and "Release the knowledge data" (ADR-0026 slice 3b, Johannes 27 Oct: "we will make release a thread step"): three person steps fill the release request part by part (`release_part`: what, metadata, where), "Review the release" confirms it, then `builtin:release_dataset@1` and `builtin:export_release@1` release it and publish it to ResearchSpace if asked, as the person who confirmed; "Edit an item", "Keep a memory" and "Review memories" with the `memories` skill ([ADR-0031](../../../docs/adr/0031-work-happens-in-threads.md) D2 and D5, built provisionally 2026-10-27): a person edits one item version (`edit`, on request, the required input `item`) and curators review and merge the change set (`review_change_set`, `builtin:merge_change_set@1`); a person keeps passages as a memory of their own (`keep_memory`, on request, inputs `passages` and `origin`), active at once; a person confirms or discards a memory their agent proposed for them (`review_memory`, on request, input `memory`). Memories are personal only (J-01 (a), 29 Oct). Each carries a `purpose` (`edit_item`, `keep_memory`, `review_memories`) the web app finds them by; and "Release an ontology module" (V14, ADR-0037 D8, built provisionally 2026-10-28; [ontology-releases.md](../../../docs/components/ontology-releases.md)): `builtin:run_checks@1` checks the bound model version, the tool `render_ontology_documentation` (pyLODE, pinned) renders the module bound to `released_module`, a person who may make releases confirms the page, and `builtin:publish_ontology_release@1` publishes ODK's artefacts to the artifact bound to `publication_target`, as a draft pull request or, in a dry run, as its output; and "Data modelling, proposed upstream" (M6, built provisionally 2026-12-03; [checks.md](../../../docs/components/checks.md)): Modelling mode as its part `model`, which exports its reviewed change set, then `builtin:propose_upstream_change@1` proposes that change to the pinned modules' upstream repository as a draft pull request, as the curator who asked to merge it, who needs `make_release`; and "Data modelling by the project's method, proposed upstream" (M6, J-XD3, built provisionally 2026-12-07): an abstract Workflow (ADR-0043) whose step `model` a project binds, in a Workflow that nests it, to its own agent step that pins its method skill (such as one adopted from an upstream skill folder by "Import pinned ontology modules" with a skill folder), then the checks, the review, the merge and the same draft pull request upstream. The bound step changes no competency question or shape: they are the task's tests |
| `seed.json` `released_modules` | The DMW process ontology as the library's core (`graph: process`), and the DMW terms (`dmwt:`) beside it: the files the server ships, loaded by name through the release record (`server/src/dmw/kernel/released-ontologies.toml`), not copies: a release, checked by its SHA-256, or between releases the development version after it (W-12). Every project that pins the library reads its core from here, and its Data model page lists both as the DMW basis (F73, D-08, H-09). They are developed in the project "DMW process ontology" (`../dmw-process-ontology`; J-15 a, built provisionally, awaiting acceptance) |
| `artifacts/process-item-formats.md`, `artifacts/process-modelling-conventions.md` | What `dmw-authoring` bundles: the formats, and the conventions for building process items |
| `artifacts/library-bindings.json` | Declares this project a library (`"module": "library"`); it binds no roles. Its `starters` name, per role, the library artifact a new project created with the library copies and binds (F16, built provisionally 2026-10-27) |
| `artifacts/segmentation-rules.json` | The starter for `segmentation_rules`: the converter's default rules (`dmw-text-segmentation/1`), written by `just seed-repin library` from `tools/text-corpus` (`repin.toml`) |
| `shapes/dmw-process-shapes.ttl` | PS-1 to PS-15: names and descriptions, what a Workflow gives, library bindings, naming, orphans, pins and the lifecycle, deprecation reasons, exact copies, dependency direction, curators, term candidates before a proposal of new terms, the contract a more specific kind keeps (P-19), a main step in every Workflow |
| `shapes/dmw-term-alignment-shapes.ttl` | AL-1 to AL-5 ([checks.md TA-4](../../../docs/components/checks.md#ta-4--alignment-shapes-on-every-change-set)), model shapes that check every pinning project: each new class or property records a mapping to the bound reference vocabularies or why none fits, original-text evidence for each trigger, and a note where its parent differs; authored test-first by the RG campaign's process engineer |
| `competency-questions/pcq-1-…` to `pcq-7-…`, `pcq-9-…`, `pcq-10-…` | Impact of a tool change, steps that change the ontology, items without a curator, pins of deprecated items, a project's unbound roles, readers of an artifact, tools that call a model, results of a withdrawn item for re-review, the kinds of each item (PCQ-8 is reserved for skills per model). PCQ-3 and PCQ-5 must give no solutions on a project's graph; PCQ-1, -2, -4, -6, -7 and -10 are asked over the process test data and must give its expected result; PCQ-9 is the re-review list, counted and never checked |
| `few-shot-examples/process-test-data.json`, `../example-items/` | The process test data the questions are asked over (checks.md X-05): what the process graph writer writes for the fictional item files in `example-items/` (not loaded by the seed). After a writer or an input changes, write it again with `python -m tests.seed.dmw_process_ontology_examples` (from `server/`); `tests/seed/test_dmw_process_ontology_examples.py` fails when it drifts |
| `history/` | The change sets that build every definition version `items/` held (`dmw-change-set-history/1`), replayed before `items/`, so saved runs that ran on earlier versions import: merged change sets an export brought (`NN-<model version>.json`), and what `dmw-seed-history` recorded of `items/` (`NN-items-<id>.json`). File-name order is replay order |
| `provenance.json` | Where each exported version came from |

**Roles a project binds** for these items: `corpus_description`, `annotation_guideline`,
`label_list`, `abbreviation_table`, `term_properties`, `reference_vocabularies`,
`ontology_conventions`, `upstream_modules` (the pins of imported modules; their terms
are left out of the alignment rules in the change set that pins them, checks.md TA-2) and
`segmentation_rules`. The RG seed's `items/artifacts/rg-bindings.json` and the text-corpus
seed's `items/artifacts/text-corpus-bindings.json` are examples; PCQ-5 lists any a project
leaves unbound.

## How the rules run

Any change set that touches a process item, a shapes item or a question gets a second
check request on the process graph of its head, if the project or a library it pins holds
process shapes or questions. A project that pins this library is checked against them
without holding a copy. Its report is the check run's process section. A violation, or a
question whose expected result does not hold, is an open finding the merging curator
acknowledges (reviews.md R-3, Q-40). Warnings never block. PS-3 and PS-9 are definition
checks in code: the runner needs them, so a commit is refused without them.

## Competency questions along the build-out, and the quality profile

- **Draft competency questions** (purpose `draft_questions`) and its part **Draft and
  consolidate the questions** ([proposal](../../../docs/workflow-design-proposal.md) 0.4,
  built provisionally): the root asks the research intent; the part drafts plain-language
  candidates with their evidence and no invented answers (they stay "not checked", H-01),
  consolidates them and runs the checks on the consolidated head. The part asks no person and
  never merges: it exports the consolidated change set open, with the consolidation's report,
  and the root's curators review and merge it, as Modelling mode merges it with the model. The part declares the draft's
  `intent` input, which the root wires from its intent step and Modelling mode from its
  `annotation` export, so the draft's prompt holds the intent whole (ADR-0043 acceptance 16,
  19 Nov; it read the intent from the Run before). A process schema that leaves the input
  unwired, as the RG demo does with its one start input for `propose`, still gets it: the
  prompt has the agent read the Run's start values, whole.
  `consolidate_competency_questions` reads the change set it is given, with its questions, and
  the data model's questions, and stages a revision there (G-C1): a candidate that repeats a
  question the data model asks is removed, so that question keeps its ID; a possible duplicate
  is flagged and never merged; the rest stay new, "not checked" (0.4, D5). It merges nothing;
  the curator decides. Modelling mode nests the part without its merge.
- **Modelling mode** works on the selected entries, one or more. Propose reads the open
  `model-gap` questions with their expected answers, gives one coverage row per question,
  and names each one whose check passes with its change, for the curators to untag: it
  changes no question (batch 73, c52b005c6; H-12, D-05).
- **Ontology quality** (`shapes/ontology-quality.ttl`, graph `model`): labels, definitions,
  languages, IRIs and deprecation hygiene of a model's own terms, after ROBOT's report
  queries, for every project that pins this library. A missing or second label in one
  language is a violation; the rest are warnings (TG #1).
  QP-13 warns of each ontology the data model imports (`owl:imports`) that no module of it
  holds, by its ontology IRI or version IRI: DMW fetches no import (content D-8), so the checks
  ran without its terms and axioms. A warning, shown on every review as brought by the change
  or already there, never blocking: holding another team's vocabulary may be another project's
  change (the orchestrator's decision, 10 Dec, built provisionally, awaiting acceptance). The
  Data model page names the same imports per module.

## Loading and changing it

The server loads it at every start into the installation's project "DMW", as the
installation, adding only what is missing; a release with a changed seed publishes a new
version, which that start pins in each project with items ([ADR-0037](../../../docs/adr/0037-the-dmw-library-is-part-of-dmw.md)
Amendment 3, F144). Seeds name it `{"project": "DMW library"}` without a folder. It holds
only what every project needs; RG's "Update the source" and "Render the regests" are the RG
project's own items (`../rg`, F63), and `seed.json`'s `retired` removes them from this
library's next version, after the history and `items/` are loaded. A Workflow the library no
longer runs leaves the same way, with the steps and prompts only it used: "Extraction mode:
extract knowledge", whose "Extraction: extract instance data" replaces it ([spec row E2](../../../docs/components/v1-workflow-as-processes.md),
2 Nov). Work already running on a retired item finishes on the versions it pinned, and the
versions the history holds stay importable. Accepted risk, provisional (DMW's orchestrator,
2 Nov): its last versions came from `items/` alone, so until a fresh install builds every
version the library shipped (the seeding package started that day), a saved run exported with
them does not import on a fresh install. To bring changes made in the app
back into the seed, export them with their
history (from `server/`), then repin:

```sh
uv run --no-sync dmw-seed-export --project "DMW library" --email <curator> \
    --items "kind:workflow,kind:step,kind:prompt,kind:tool,kind:skill,kind:artifact,kind:shapes,kind:competency_question" \
    --to seed/library --with-history
uv run --no-sync dmw-seed-repin --seed seed/library --check
```

The loader replays history files in file-name order; each new file is numbered after the
others.

The history builds every definition version `items/` holds, so no version leaves the seed
with an edit, and a saved run recorded on any release imports on a fresh install. After
editing `items/`, record the edit (from `server/`); `tests/seed/test_library_seed.py` fails
until it is recorded:

```sh
uv run --no-sync dmw-seed-history --seed seed/library
```

It writes the definition versions `items/` holds that the history doesn't build as one
change set, "Seed library: items", in the next history file. A server whose `items/` layer
already made them, as live servers did before their release was recorded, replays nothing of
it. `17-items-…` holds what `items/` held at each first-parent commit from the readable layout
on (Q-133, 25 Oct; `--from-git 4eb80e173 --along origin/v2`). The 20 and 21 Oct versions came before that
layout. Today's server can't write them back byte for byte, so no replay builds them, and no
installation from that time survives. Nor does a replay build the three versions
`16-5b5ace588859` recorded before Workflow inputs said what they accept; the test lists them
in its baseline. An item `seed.json` retires is recorded only where the history created it.
A replay doesn't bring back a retired item an installation removed, since it could come back
only as draft or active. So a fresh install builds Extraction mode's versions, and an
installation that removed the lexical-ranking steps skips theirs. "Render the regests" was
never in the history (moved to RG on 27 Oct, F63), so its three 27 Oct versions are not
recorded, and today's checks would refuse its step anyway.

**One version line per process schema (the sweep, 3 Nov 2026).** Johannes, 17:05: "we should
have derived workflows replace their earlier versions so that it can be a new revision with
version update not just another workflow". The redesigned roots of 2 Nov ([proposal
0.2](../../../docs/workflow-design-proposal.md)), first shipped beside the old ones as "(new)"
items, became the next version of the item each replaced, under its item ID. `seed.json`
retires the "(new)" items; every version of both stays in `history/`, so a Run pinned to any of
them keeps it. There are no held roots any more. The web app's stars and recent lists can map a
retired item to the one that carries it on:

| retired "(new)" item | carried on by |
|---|---|
| `01a19d9d-f145-73fd-a634-17761e41772b` Annotation mode (new) | `01a19cb5-642f-75be-9be3-20a90ebb1882` Annotation mode: annotate the entry |
| `01a19d9d-f145-73fd-a634-17772b1ec490` Modelling mode (new) | `01a15806-d722-75c5-a78e-28ba8305c95a` Modelling mode: annotate and model |
| `01a19d9d-f145-73fd-a634-177b08d00324` Competency questions (new) | `01a15806-d722-75c5-a78e-28bcd4532639` Draft competency questions |
| `01a19d9d-f145-73fd-a634-177aabb090ce` Build the annotation guideline (new) | `01a15806-d722-75c5-a78e-28bb2699dcbe` Build the annotation guideline |

The old "Extraction: extract instance data" (`01a15e6f-…a95a50`) retired with F158 (Johannes,
3 Nov: "have that repalce the current extraction workflow"); the engine tests keep starting its
last version from the history (`kept_as_fixture` in `tests/api/library_extraction.py`). The
sweep also retires "Talk to the process assistant" and its prompt (proposal 0.4: "the process
assistant, a Run action through 'Improve this process', not a step") and the old example
ranking, "Embed the candidate examples" and "Rank the examples by vector similarity".
**The extraction stays here, generic:** its mechanism is DMW's engine (`builtin:plan_batches@1`,
`run_plan_units@1`, `assemble_vita_abox@1`) on generic Document/Segment/CorpusEntry inputs, and
a project says what its documents are through `corpus_description`, which RG binds. RG's own
process schemas, "Update the source" and the demo, are in `seed/rg`.

The redesigned process schemas, marked `"proven": false` (O4: their Runs start with "Stop
before agent steps"); every agent reads the raw entries, never written-out abbreviations
(WI-4.2), and the research intent counts as instruction, not evidence (R4).
**One person stop after the intent, at the end** (D6 (b), history 26; Johannes, 4 Nov 06:51:
"It absolutely needs to land that only the very last gate for the datamodel merge waits for a
curator"; built provisionally, awaiting acceptance). The parts ask no person; each root's final
"Review the change" shows what the parts checked beside the change set (annotations, their
check, question flags), and the curator changes anything through Talk. "Review the annotations"
and "Review the questions" are retired; a team that wants another stop starts with "Stop before
agent steps", stops a Run after a step, or derives a version with a review step of its own.
- **Annotation mode: annotate the entry:** its part, **Annotate the entry** (Describe the
  research intent, Select similar examples (accepted annotation sets, 5), annotate, Check the
  annotations), then Save the annotations (`save_annotations@1`: the set as an annotation-set
  artifact in the change set this step opens), a curator's review and the merge (0.4 step 5;
  D1 corrected). The part saves nothing; the process schema that nests it does. Its annotate
  step writes to the Run log (`thread_log`), so no background proposal opens a second change
  set (G2 closed). A Talk from the review reaches annotate through save; a send-back reruns
  save on the same set (the UNREVIEWABLE exception in `tests/seed/test_library_workflows.py`).
- **Modelling mode: annotate and model:** the annotation part, Draft and consolidate the
  questions, term candidates, equivalent terms, the slice, Select similar examples (modelling,
  3), propose (into the questions' change set, with the question coverage record as a
  `dmw-question-coverage/1` artifact there, D4), Save the annotations (into that change set),
  Check the question coverage (the consolidation again, now requiring the record and staging
  the agent's suggested questions), the checks, the curator's review with Talk with the agent
  (the annotations, their check and the coverage step's flags beside the change set), merge of
  the model, the questions, the record and the annotations together. Propose reads the
  consolidated questions. Plan and assess are not placed
  until D2 brings them back on request.
- **Draft competency questions:** Describe the research intent, Draft and consolidate the
  questions, the curators' review (with the consolidation's flags), merge.
- **Extraction: extract instance data:** Describe the research intent, Plan the batches, Review
  the plan, Run the units (on request; each unit a child Run of "Extraction: extract a unit's
  instance data": context, examples (accepted examples tagged `abox`), extract, Check the
  instance data, unit review), Assemble the document, Check the instance data, Accept the
  knowledge data.
- **Build the annotation guideline:** render, Check trigger coverage (raw text), the checks,
  review, merge.

Teams extend the rules with their own `graph: process` shapes and questions. They change
these base items only through review here.
