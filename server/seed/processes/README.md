# The working example: the v1 workflow as DMW processes

This folder is the example project that shows "processes as data". It rebuilds the core of
the v1 development workflow (annotation guideline, NER annotation, OPA modelling, SHACL and
consistency checks, competency questions) as DMW items: Workflows, steps, prompts, tools,
skills and artifacts. A team can run them, talk with the agent about them, and change them
through review like the ontology.

**Everything here is invented.** The register, its people, places, abbreviations and
ontology do not exist. Real RG data comes with a separate import for the local demo (Q-80
l); the seed stays fictional so the tests stay fictional.

## The example in one paragraph

An invented register of petitions to the made-up curia of Valdoria. Each entry has a head
(the petitioner) and numbered petitions, written in abbreviated Latin like the RG:
"Ortwin Fabelmann cler. Nirg. dioc. 1. prov. de par. eccl. s. Petri in Sonstwo …". A small
ontology describes petitions, people, benefices, grants, vacancies, values and register
entries. A label list of 14 labels says what annotators mark. Shapes say what a modelled
petition must state. Four competency questions say what the model must answer. Two
few-shot examples show how an entry is modelled.

## The Workflows

| Workflow | What it does, in plain words | v1 steps it mirrors |
|---|---|---|
| **Build the annotation guideline** | A tool writes the annotation guideline from the label list and the ontology, with no AI and no prompt, and proposes it for review. Run it again whenever the labels or the ontology change; the guideline records exactly which versions it was made from. | `generate_annotation_guidelines.py` (B4) |
| **Prepare the entry** (runs inside the two modes) | A tool writes out the abbreviations of the entry ("cler." becomes "clericus") with a map back to the original text. The entry itself never changes. | `resolve_abbreviations.py` (A3) |
| **Modelling mode: annotate and model** | For developing the data model. The agent marks what the entry is about; a person checks the marks; the agent models the entry with the ontology, adds what the ontology cannot yet say, and proposes everything as one change set: the entry's model as a new few-shot example, new terms, new questions. DMW then runs the checks (shapes, questions, consistency). Curators review the change set. | NER (C1 to C7), OPA and the refactor's TBox, ABox and shape steps (D3 to D12, D14) |
| **Extraction mode: extract knowledge** | For applying a released model. The agent states every fact of the entry the released model can express as instance data (individuals and statements, with the model's terms only), each with the exact passage that says it; a person reviews the statements; a curator accepts them into the knowledge data in the last step. The model itself is not changed: a term outside it is refused. | the refactor's extraction and mapping (E2), now as its own mode |
| **Improve this process** | A person says what should change in the process ("the annotate step should also mark offices"). The assistant reads the Workflow, steps and prompts involved, checks its edits, and proposes them as one change set. After a curator merges it, a new or forked Thread runs the new version. | new: the acceptance criterion (E5) |
| **Draft competency questions** | A person says what the model should be able to answer; the agent drafts competency questions with their queries; the person decides; DMW runs the checks on them. | the refactor's CQ and decide steps (D5, D6) |

Both modes end with an optional **assistant** step: you can ask it about anything the team
works with (Workflows, steps, prompts, artifacts such as the guideline, earlier Threads,
the ontology) and it can propose changes to the process. It replaces v1's "AI review" (Q-80
k).

### What the two modes share and where they differ

They share the preparation step and the guideline; extraction records the exact modelling
Workflow version it was derived from (`derived_from`, workflows.md W-13). They differ in
purpose and output: modelling annotates what an entry is about so the model can grow;
extraction writes instance data with the released model's terms only
(`submit_instance_data`), every fact with its passage, so researchers can query it. It
cannot propose a change to the model. v1's STRICT and SUGGEST prompt modes were a quick
answer to this difference; the two Workflows replace them (Q-80 h).

## What was condensed or dropped

| v1 | Here |
|---|---|
| Ten-plus OPA and refactor stages (plan, TBox, ABox, shapes, model, regenerate) | one proposing step that writes one change set, reviewed together |
| Validate-then-retry loop | the annotation and change-set tools check while the agent works, so it corrects in the same turn |
| INCEpTION round trip | dropped: DMW's own review of annotations (Q-80 g) |
| WebProtégé export and IRI rewriting | dropped (Q-80 b) |
| haiu and LightRAG ontology retrieval | the **ontology-lookup** skill: the agent asks the ontology for what it needs, step by step, with a budget and clear stopping rules |
| Full ontology pasted into the prompt | the same skill, plus the guideline as an artifact |
| Batch runner, GitHub publishing | after the MVP |

## Coming next (in `upcoming/`, not loaded with the slice)

- **Few-shot selection by similarity**, keeping v1's embedding flow (sentence-transformers
  `all-mpnet-base-v2`, FAISS, abbreviations expanded first) so existing vectors carry over
  (Q-80 a, f): tools `embed_units` and `vector_query` and the sub-workflow "Select few-shot
  examples". They need the Python tool runtime, a separate work package. Until then the
  modelling step finds examples through the ontology-lookup skill.
- **Trigger coverage check** (Q-80 d): the tool `check_trigger_coverage` is in the slice and
  tested; its Workflow searches the whole corpus, which needs the corpus-scope selector of
  wave 2. v1's version: `check_rg_local.py`.
- **Label list contract** (Q-80 c): label lists generated from the ontology by rules kept as
  data, plus reviewed adjustments. Today the label list is a hand-made fictional item.
- **The ABox view** follows Daniel's issue (HisQu/datamodel-workflow#115): results shown as a
  graph you can pull at, not as Turtle. The prompts therefore ask the agent to answer in
  plain words; the review page shows the graph.

## The demo's built-in surprise

Entry V12/0003 asks for a chapel's benefice without naming its diocese. A faithful model
leaves the diocese out, so the check step reports one shape violation ("a benefice belongs
to exactly one diocese"). That is on purpose: the curator sees an honest gap and decides.
The same entry names offices ("can.", "not. publ."), which the label list does not cover
yet, so "the annotate step should also mark offices" is a real change to try.

## Folder layout

```
items/                 the minimal acceptance slice, one folder per item kind,
                       each file in DMW's stored format (header with format and item ID)
  ontology-modules/    shapes/  competency-questions/  few-shot-examples/  label-lists/
  prompts/  steps/  workflows/  tools/  skills/  artifacts/
upcoming/              wave 2 items (Python tools, corpus-wide steps), same layout
corpus/                documents.jsonl (corpus import records), segmentation.json
```

Steps and Workflows name exact versions of what they use (`<item id>@<version>`, the Git
blob ID of the file). After editing any definition, run
`just seed-repin processes` (dmw/seeding/seed_repin.py): it keeps the definitions canonical
and their pins current. Definitions in `upcoming/` the server cannot parse yet keep their bytes.

The tests in `server/tests/seed/` check that every item parses, that the pins are current,
that the definitions pass DMW's checks, that the fictional model passes its own checks,
and that the tools run on the seed data.

## Loading it (WP8b)

With the server running, from `server/`:

```
uv run dmw-seed-processes --project demo --email <a user> --server http://127.0.0.1:5173
```

It asks for the password (or reads it from standard input with `--password-stdin`), signs
in, and works through the API like the web app, so every permission, check and review
rule applies. In the project named by `--project` (created if the user sees none by that
name) it makes the user curator of the item kinds the seed has, imports `corpus/` with its
segmentation as the corpus "Fictional register of Valdoria", and proposes and merges
`items/` as one change set, keeping every item ID. Definitions are stored byte for byte, so
the versions they pin resolve; ontology modules, shapes and few-shot examples are stored
in canonical form (nothing pins them). A failing check stops it before the merge and
leaves the change set open in Reviews. Running it again adds only what is missing and
leaves existing items as they are.

Then run the acceptance script in `docs/components/processes-build-plan.md`, starting
with "Build the annotation guideline" (the seeded guideline is a placeholder until then).
