# MVP 2 · The demo Workflows for annual reports

Status: proposed, 2026-10-20 · Part of [MVP 2](scope.md) · Seed plan in the form of
MVP 1's [seed](../../server/seed/processes/README.md) and
[v1-workflow-as-processes.md](../components/v1-workflow-as-processes.md)

The point of these Workflows: the machinery of MVP 1 runs a new domain with no code
change. Only data is new: a corpus, a model, a label list, artifacts, one tool, two skills,
prompts, steps and Workflows. Every name below is an item in the demo project.

## Overview

```mermaid
flowchart LR
  subgraph IN[input processes, own Threads]
    GL[Build the annotation guideline<br/>MVP 1, reused] --> G[(guideline)]
    CL[Draft the disclosure checklist] --> C[(checklist)]
    H[glossary, made by hand] --> GY[(glossary)]
  end
  subgraph REP[per report]
    IR[Ingest a report<br/>subject: outline document]
  end
  subgraph CH[per chapter]
    AC[Analyse a chapter] -->|contains| FD[Find disclosures<br/>modelling mode]
    AC -->|annotations export| LK[link steps]
    EX[Extract disclosures<br/>extraction mode]
  end
  SC[Select candidate passages<br/>sub-workflow] --> FD & EX
  GY -.-> SC
  G -.-> FD & EX
  C -.->|skill disclosure-checklist| FD & EX
  IR -->|reading plan| CH
```

## DW-1 · The Workflows

| Workflow | Role | Subject | Steps (key: kind) | What it shows |
|---|---|---|---|---|
| **Ingest a report** `ingest_report` | main, once per report | the report's outline document | `confirm_import`: human, choice (accept, reconvert); `map_report`: agent, screening annotations on outline entries; `review_map`: human, review output | Setting up a new source: who imported which converted report, and a reviewed reading plan of where intangibles are discussed |
| **Select candidate passages** `select_candidate_passages` | sub-workflow, exports `candidates` | a chapter | `find`: tool `find_candidate_passages` | A tool step with no model and no cost that cuts a 40-page chapter to the passages worth reading |
| **Find intangible disclosures** `find_disclosures` | main (modelling mode), exports `annotations`, `change_set` | a chapter | input `candidates` (sub-workflow); `annotate`: agent; `review_annotations`: human; `propose`: agent with skills `ontology-lookup` and `disclosure-checklist`; `check`: built-in `run_checks`; `assistant`: agent, on request | MVP 1's modelling mode on a new domain |
| **Link disclosures across parts and years** `link_disclosures` | main | a chapter | `gather`: agent with skill `report-navigation`; `decide`: human, text; `propose_links`: agent; `check`: built-in | Information linked across report parts and years, as model statements with evidence |
| **Analyse a chapter** `analyse_chapter` | main, composed | a chapter | `find`: sub-workflow `find_disclosures` (role main); then the steps of `link_disclosures` with `gather` bound to `find.annotations` | Connecting Workflows: a sub-workflow's export feeds the next steps |
| **Draft the disclosure checklist** `draft_disclosure_checklist` | input process, own Thread | none | `draft`: agent, proposes the checklist artifact; curators review | A versioned artifact made by a process, linked back to it |
| **Extract disclosures** `extract_disclosures` | main (extraction mode) | a chapter, bound to a released content version | input `candidates`; `extract`: agent, instance data with evidence; `review_extraction`: human; `accept`: a curator; `assistant`: on request | Filling a released model; provenance down to the page |
| **Build the annotation guideline** | input process | none | MVP 1's tool step, with the label list and `trigger_property = ia:triggerPhrase` of this project | Reuse: same tool version, new data |
| **Draft competency questions**, **Improve this process** | main | none | MVP 1, unchanged | Reuse |

`analyse_chapter` needs no format change: `dmw-workflow/2` already lets a parent bind a
sub-workflow's exported part to its own later steps (processes.md P-13). The same step
items (`gather`, `decide`, `propose_links`, `check`) are pinned by both `link_disclosures`
and `analyse_chapter`, which is the reuse to point at in the demo.

## DW-2 · Steps in detail

### Ingest a report

| Step | Definition |
|---|---|
| `confirm_import` | human, `choice`: instructions say what to check in the converter's manifest (pages, chapters, tables, findings with severity `error`) and that the corpus version is bound to this Thread; options `accept`, `reconvert`. The Thread records who accepted which corpus version and converter version (metadata `converter`). |
| `map_report` | agent, isolated, `start: automatic`. Placeholders: `outline` (`subject_text`, `numbered_segments`), `labels` (label list, `include_examples: none`). Output `annotations`, destination `content_change_set`. DMW tools `read_source_text`, `submit_annotations`. The prompt: mark each outline entry that probably holds disclosures about intangibles with its category label; do not read the chapters. Cheap: a few hundred lines. |
| `review_map` | human, `review_output` of `annotations`, comment optional. The accepted set is proposed as an annotation-set artifact (as MVP 1's content annotations) and is the team's reading plan. |

### Select candidate passages

| Step | Definition |
|---|---|
| `find` | tool step, tool `find_candidate_passages` (pinned). Inputs: `paragraphs` ← `subject_text` scope `{segment_type: "paragraph"}`; `rows` ← `subject_text` scope `{segment_type: "row"}`; `glossary` ← `item` selector, floating, the glossary artifact. Parameters `minimum_hits: 1`, `maximum_units: 80`. Exports `candidates`. On the fallback segmentation the scopes are `block` and `row` (one step version per segmentation). |

### Find intangible disclosures

| Step | Definition |
|---|---|
| `annotate` | agent, isolated. Placeholders: `candidates` (input, `text_units`, each with its segment path), `labels` (`matching_subject` examples, guidelines on), `guideline` (item). DMW tools `read_source_text` (to read around a candidate), `search_ontology_terms`, `submit_annotations`. Skill `disclosure-checklist`, offered. Output `annotations`, destination `content_change_set`. Requirements: text, tools, context ≥ 32k. Screening: mark what the chapter says about intangibles, one span per statement or figure row. |
| `review_annotations` | human, `review_output`. |
| `propose` | agent, thread session. Skills `ontology-lookup` (requested), `disclosure-checklist` (offered). Output `change_set` with `ontology_module`, `shapes`, `competency_question`, `few_shot_example`, `label_list`. Writes new terms, shapes and questions where the annotations show gaps, and the chapter's disclosures as an ABox example whose input text quotes its passages (datamodel DM-4, DM-7). Uses `validate_definition` and `run_checks` before proposing. |
| `check` | built-in `run_checks@1` on `propose.result`. |
| `assistant` | MVP 1's assistant step, on request. |

### Link disclosures across parts and years

| Step | Definition |
|---|---|
| `gather` | agent, thread session. Input slot `annotations` (accepts `annotations`, not required; bound in `analyse_chapter`). Placeholders: `chapter` (`subject_text`, `numbered_segments`, compaction `fit_to_budget`), `annotations` (input). Skill `report-navigation`, requested. DMW tools `read_source_text`, `search_corpus`. Answers a table: disclosure → related passage (`SegmentRef`), relation (`same figure`, `explains`, `continues from`), one-line reason. Budget: `maximum_tool_rounds` 24. |
| `decide` | human, `text`: which links to keep, with corrections. |
| `propose_links` | agent, thread session, skill `ontology-lookup`. Output `change_set` with `few_shot_example`, `competency_question`, `shapes`. Writes the kept links as `ia:sameFigureAs`, `ia:explains`, `ia:continuesFrom` between disclosure nodes, each node with its evidence. |
| `check` | built-in `run_checks@1`; the shapes check that links stay within one company and that `continuesFrom` runs one year back (DM-4). |

### Draft the disclosure checklist

| Step | Definition |
|---|---|
| `draft` | agent, isolated. Placeholders: `excerpts` (item: the standards excerpts artifact), `labels` (label list), `terms` (`ontology_terms`, term cards with `ia:standardReference`). Output `change_set` allowing `artifact`. Writes `dmw-disclosure-checklist/1` (DW-4), checks it with `validate_definition`, proposes it as a new version of the checklist artifact. The change set's origin entry links the artifact version to this Workflow version (P-13). |

### Extract disclosures

| Step | Definition |
|---|---|
| `extract` | agent, isolated, as MVP 1's extraction step (E2, Johannes's D27 of 26 Oct: "Extract knowledge also doesnt make sense to be annotation"). Output `instance_data` through `submit_instance_data` alone: individuals and statements with the released data model's terms (term cards of its classes, properties and named individuals), each statement with the exact passages that say it (K-9). A figure is an `ia:QuantitativeDisclosure` with measure, amount, unit, scale and date or year (DM-3). Skill `disclosure-checklist`, offered. |
| `review_extraction` | human, `review_output` on the instance data. |
| `accept` | human, `decide_results`: a curator of the knowledge data accepts the reviewed statements into module D, with provenance down to the segment and, through `pages`, the PDF page; the Run's outcome. |

The Workflow records `derived_from` the version of "Find intangible disclosures" whose candidates sub-Workflow it runs (W-13, P-16).

## DW-3 · Tool and skills

**Tool `find_candidate_passages`** (`tools/<shard>/<id>.mjs`, Node built-ins only, as
processes.md P-2):

```js
// /// dmw-tool
// format = "dmw-tool/1"
// item_id = "<new UUIDv7>"
// name = "find_candidate_passages"
// description = "Keep the passages of a chapter that mention glossary terms, in reading order."
// runtime = "node"
// model_use = "none"
//
// [inputs.paragraphs]
// accepts = ["text_units"]
// required = true
//
// [inputs.rows]
// accepts = ["text_units"]
// required = false
//
// [inputs.glossary]
// accepts = ["item"]
// required = true
//
// [parameters.minimum_hits]
// type = "integer"
// minimum = 1
// maximum = 10
// default = 1
//
// [parameters.maximum_units]
// type = "integer"
// minimum = 1
// maximum = 500
// default = 80
//
// [outputs.candidates]
// kind = "text_units"
//
// [limits]
// timeout_seconds = 60
// memory_megabytes = 256
// output_megabytes = 16
// ///
```

Behaviour: reads every term and synonym of the glossary (`dmw-term-glossary/1`, both
languages); counts, per unit, the distinct terms it contains (case-insensitive substring,
so German compounds match); keeps units with at least `minimum_hits`; if more than
`maximum_units`, keeps the highest counts (ties by position); returns them in reading
order with their unit references unchanged. Pure and deterministic; tested on fictional
units. It is the MVP 2 counterpart of MVP 1's `expand_abbreviations`: a small, reviewed,
replaceable piece of process.

**Skill `disclosure-checklist`** (`dmw-skill/1`): description "Check which disclosure
requirements a passage meets and which label fits it, using the team's checklist." File
line: `references/checklist.json = artifact <checklist item>` (floating, resolved against
the Thread's bindings). Body: look up items by the chapter's `part_type` and the candidate
label; cite the checklist item ID in the annotation note; never invent requirements.

**Skill `report-navigation`** (`dmw-skill/1`): description "Find where else in the same
report, and in the previous year's report, an intangible is discussed." File line:
`references/glossary.json = artifact <glossary item>`. Body: the report ID is the key prefix
of the subject (`bayer-2025-de/…`); read `<report id>/outline` first; pick chapters by
`part_type` and title; use `search_corpus` with glossary terms and keep hits whose key has
the same report prefix, or the previous year's prefix for "continues from"; read only the
passages needed; stop after 24 tool rounds or when every disclosure has a link or a stated
"none found"; answer with `SegmentRef`s, never with page numbers alone.

Reused from MVP 1 (copied into the project): tool `render_annotation_guideline`, skills
`ontology-lookup` and `dmw-authoring`, the assistant step and prompt.

## DW-4 · Artifacts

| Artifact | Media type, schema | Made by | Read by |
|---|---|---|---|
| **Intangibles glossary** | `application/json`, `dmw-term-glossary/1` | by hand, in the demo (artifact form) | `find_candidate_passages`, `report-navigation` |
| **Disclosure checklist** | `application/json`, `dmw-disclosure-checklist/1` | Workflow `draft_disclosure_checklist` | `disclosure-checklist` skill |
| **Standards excerpts** | `text/markdown`, `markdown` | by hand: short quotations from the EU-endorsed IAS 38, IAS 36, IFRS 3 and ESRS S1 on EUR-Lex, with citations (datamodel DM-2) | `draft_disclosure_checklist` |
| **Annotation guideline** | `text/markdown`, `markdown` | MVP 1's Workflow "Build the annotation guideline" | `annotate`, `extract` |
| Reading plan per report | annotation set | Workflow `ingest_report` | people choosing chapters |

Artifact schemas are names, not server code (processes.md P-7; the server checks only the
pattern), so the two new schemas need no server change. Their content is checked by the
tools and skills that read them and, in the UI, by the artifact form (authoring-ui AU-5).

```json
{"terms": [
  {"key": "goodwill", "label": "goodwill",
   "de": ["Geschäfts- oder Firmenwert", "Firmenwert"], "en": ["goodwill"],
   "note": "IFRS 3.32"}
]}
```

```json
{"items": [
  {"id": "IAS38-118c", "requirement": "Gross carrying amount and accumulated amortisation at the beginning and end of the period, per class of intangible assets.",
   "reference": "IAS 38.118(c)", "part_type": "notes", "labels": ["figure"],
   "xbrl_concept": "ifrs-full:IntangibleAssetsOtherThanGoodwill"}
]}
```

(Requirements in the checklist are paraphrased; quotations go into the standards
excerpts with their citation.)

## DW-5 · Seed layout

`server/seed/annual-reports/`, same layout and loader as MVP 1's seed
(`items/<kind>/…`, `repin.py`), loaded by the existing seed command with a seed-directory
option (build plan M2-B4):

| Folder | Content | Loaded |
|---|---|---|
| `items/` | the **starter** project: reused MVP 1 items (guideline tool and Workflow, assistant, improve, draft questions, `ontology-lookup`, `dmw-authoring`), the new tool and skills, the standards excerpts, `ingest_report`, `draft_disclosure_checklist` | at setup |
| `prepared/` | everything the demo creates live: seed module, shapes, questions, label list, glossary, the steps and Workflows `select_candidate_passages`, `find_disclosures`, `link_disclosures`, `analyse_chapter`, `extract_disclosures`, the fictional ABox example | only as the fallback, if a live step fails |
| `fixtures/` | fictional "Fabelwerk AG" chapters for tests (no real report text) | tests only |

Tests as in `server/tests/seed/`: every item parses and validates, pins are current, the
fictional example passes its shapes and questions, and `find_candidate_passages` runs on
the fixtures.

## DW-6 · Moments to expect in the demo

- **Cross-part link:** Bayer 2025's management report section "Immaterielle Ressourcen"
  and its note 14 on goodwill and other intangible assets discuss the same assets; the
  link step should find one from the other through the outline.
- **Rounded versus exact:** a management report states figures in billions, the notes
  in millions. CQ-5 shows both; a person judges whether they agree.
- **Gaps the labels do not cover:** emission rights, product approvals or data assets may
  appear in notes tables. The agent proposes terms for them; the curator decides.
- **Shapes at work:** a figure without its date, or a link to another company's report,
  fails a shape before review. What happens with real reports is reported honestly, as
  MVP 1's built-in surprise; the fictional fixtures guarantee one violation in the tests.
