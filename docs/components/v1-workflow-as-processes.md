# The v1 development workflow as DMW processes

Status: proposed, 2026-10-20; corrected 2026-10-21 · Acceptance and library correction target

Johannes ([2026-10-20](../sources/johannes-intent-2026-10-20.md#verbatim)): modelling the
whole v1 development workflow plus the SHACL and consistency layers is the minimum
acceptance criterion; talking with the agent about it and changing it as data is the
acceptance criterion. The v1 workflow ships as the working example, condensed "to the core
of whats useful, throwing out old weight where we can omit it"
([verbatim](../sources/johannes-intent-2026-10-20.md#on-the-v1-workflow-as-the-shipped-example-same-morning-verbatim)).

This document lists every v1 step with a verdict, maps the kept ones to DMW process
definitions ([processes.md](processes.md)), names the seeded Workflows, and asks Johannes
the calls that are his (Q-80).

**Corrected 2026-10-21.** Q-80 (a), (f) and (h) were already decided on
2026-10-20. Johannes [restated the decisions](../sources/johannes-intent-2026-10-21.md#verbatim):
reuse v1's dense embedding flow, and build two Workflows. The hybrid few-shot selection
and STRICT/SUGGEST prompt switch were agents' choices, now being reverted through DMW
change sets. The dated build record below remains evidence, not the target spec.

**Corrected 2026-11-02.** Five descriptions of v1 were wrong; they are fixed in place, marked
M1 to M5, with the evidence in [the v1 trace](../carry-over/v1-workflow-traced.md#4-corrections-to-the-two-maps).
The target Workflows are now section 0 of the
[workflow design proposal](../workflow-design-proposal.md#0--as-agreed-with-every-ambiguity-resolved-dmw-grilling-2-nov-1934),
agreed by Johannes on 2 Nov; where this map's seeded processes differ, that section wins.

## Legend

- **Verdict:** **keep** (same purpose, DMW form), **condense** (merged into another step
  or into something DMW already has), **drop** (not in the MVP example; reason given).
- **Kind:** `agent`, `human`, `tool` (item tool on the host's connector), `built-in`
  (server tool), or `—` (not a step).
- **Item kinds:** existing ones as they are; **bold** = new in processes.md;
  *italic* = being built by the module D work (annotation sets, Q-43).

## Inventory

### A · Source preparation

| # | v1 step (evidence) | Verdict | Why (one line) | DMW kind | In → out | Tools, skills | Item kinds |
|---|---|---|---|---|---|---|---|
| A1 | Convert and parse RG volumes (`legacy/corpus/RG_data`, `legacy/corpus/RG-parser`) | condense | Parsing is corpus-specific; DMW imports pre-split JSON with a segmentation configuration (M1, Q-31). | — | files → corpus version | import | corpus |
| A2 | Build the abbreviation table (`legacy/deps/Embedding/src/embedding/resolve_abbreviations.py`, `abk_finden`) | condense | The built table is what matters; seed it from v1's `eindeutigeAbk.json`, add a builder from tabular sources later. | tool (later) | source lists → table | `build_abbreviation_table` (later) | **artifact** `dmw-abbreviation-table/1` |
| A3 | Expand abbreviations before embedding (same file, `resolve_text_with_abbreviations`) | keep | Johannes's example of a tool step; the corpus stays unchanged, the expansion is derived text with a map back. | tool | `text_units` + table → `text_units` | `expand_abbreviations` | derived data |

### B · Reference artifacts from the ontology

| # | v1 step (evidence) | Verdict | Why | DMW kind | In → out | Tools, skills | Item kinds |
|---|---|---|---|---|---|---|---|
| B1 | WebProtégé export and IRI rewriting (`legacy/deps/Ontology-Development-guidelines/src/rg_ontology_processor/uuid_to_label.py`) | drop | DMW edits and versions modules itself; existing modules import once as Turtle. | — | | | ontology_module |
| B2 | Curate the annotation label list (`…/files/raw/annotation_label_classes.md`) | keep | The human choice of labels is the core input of annotation. | human (edit, change set) | → label list | | label_list |
| B3 | Mark label classes in an ontology copy (`mark_annotation_labels.py`) | drop | The label list item already links its ontology terms; no ontology copy. | — | | | |
| B4 | Generate the annotation guideline from TBox and label list (`generate_annotation_guidelines.py`) | keep | Johannes's "documented, redoable process, without any prompt"; the guideline stays in step with the ontology. | tool, then human | label list (`item`) + `term_cards` → guideline (`item`), proposed | `render_annotation_guideline` | **artifact** (Markdown, `derived_from` = content and label list versions) |
| B5 | Check the ontology's trigger strings against the corpus (`check_rg_local.py`, `check_rg_string.py`). *M5:* v1 read the ontology's `rg:stringInRG` statements, not the guideline or the label list; searched the raw **and** the expanded corpus fields; and wrote a rewritten ontology, turning missing triggers into comments, besides its TSV report (`legacy/deps/Ontology-Development-guidelines/src/rg_ontology_processor/check_rg_local.py:79-95`, `:125-164`, `:166-232`). | condense | A v2 redesign, not v1's operation: one report-only tool over the raw corpus, inside "Build the annotation guideline" (proposal §0.4); it changes no ontology. | tool | label list, `term_cards`, corpus `text_units` → report (`item_refs` of misses) | `check_trigger_coverage` | |
| B6 | Retrieval test pairs and embedding evaluation (`…/Kontrollen/Retrieval_TestPairs-*.xlsx`, `xlsx_to_yaml.py`, `legacy/deps/Embedding/src/embedding/embed_eval.py`) | drop | Evaluating retrieval quality belongs with Johannes's retrieval research. | — | | | |

### C · Annotation (v1 NER)

| # | v1 step (evidence) | Verdict | Why | DMW kind | In → out | Tools, skills | Item kinds |
|---|---|---|---|---|---|---|---|
| C1 | Load the regest, and examples by closest guideline version (`legacy/pipelines/NER/src/ner/scripts/data_loading.py`) | condense | Selectors read exact bound versions; semantic-version distance matching is replaced by examples bound to the ontology version (Q-43). | — (selectors) | | | |
| C2 | Dense few-shot retrieval (`legacy/pipelines/NER/src/ner/scripts/example_retrieval.py:46–86`). *M2:* NER's default count is **five**, configurable (`ner_pipeline.py:100-108`, `example_retrieval.py:21-27`); OPA asked for three (D4). *M3:* NER chose from all stored annotation IDs and versions, with no accepted-state filter (`legacy/deps/MongoDBAPI/src/MongoDBAPI/annotated.py:260-266`, `:331-355`); only the later refactor selected accepted results. | keep | Reuse v1's dense flow through the Embedding package: expanded text for the vectors only, exclude the subject, 5 for annotation as NER did; NER sub-entry means or an explicit whole-document configuration. Accepted examples only is v2's policy, taken from the refactor, not original NER's. | sub-workflow of tools | selected subjects, eligible examples → `item_refs` | package-backed `expand_abbreviations`, `embed_units`, `vector_query`; no lexical fusion | derived data |
| C3 | Trim the guideline's example lines to those matching the text (`prompt_creation.py`, `filter_and_simplify_guidelines`). *M4:* v1 kept every label heading and only tried to drop example lines whose bold text is not in the subject; it never removed an unseen label. Its filter expects `##### Standard Examples:` with a colon, which the current generator does not emit, so the trimming may not apply at all (`legacy/pipelines/NER/src/ner/scripts/prompt_creation.py:69-97`; `generate_annotation_guidelines.py:559-565`). | condense | The agent gets the full label list and guideline (proposal §0.4); trimming examples exists as the `include_examples: matching_subject` selector option; detail on demand through a skill. | — (selector), skill | | `guideline-lookup` | **skill** |
| C4 | Build the prompt and annotate (`prompt_creation.py`, `ner_pipeline.py`) | keep | The core annotation step (W-8). | agent | subject, label list, guideline, examples → annotations | `submit_annotations`, `guideline-lookup` | prompt, step |
| C5 | Validate, then retry with corrections (`llm_and_validation.py`) | condense | `submit_annotations` validates during the turn, so the agent corrects in the same paid turn; no retry loop. | — | | | |
| C6 | INCEpTION round trip (`json_to_inception.py`, `unpack_curated.py`, `inception_to_json.py`) | drop | DMW's annotation span editor is the review step; XMI can return as an export format (FR-MODEL-7). | — | | | |
| C7 | Store annotations with their version; curated ones were meant to become examples (`write_to_mongodb`, readme "Update examples"). *M3:* in v1, stored and eligible were the same pool, with no enforced accepted state; the INCEpTION converter writes JSON, not an automatic accepted promotion (`legacy/pipelines/NER/src/ner/scripts/inception_to_json.py:81-116`). | keep | In v2, reviewed, versioned annotation sets are both the result and the eligible example pool (Q-43): a v2 rule, as the refactor had it. | human (`review_output`), then accept | annotations → accepted set | | *annotation set* |

### D · Modelling (v1 OPA and the refactor's recipes)

| # | v1 step (evidence) | Verdict | Why | DMW kind | In → out | Tools, skills | Item kinds |
|---|---|---|---|---|---|---|---|
| D1 | Ontology context through haiu and LightRAG (`legacy/pipelines/OPA/src/opa/rag/`, `legacy/pipelines/haiu`) | condense (revised 27 Oct) | Johannes, 20 Oct: too big for now, so the iterative ontology-lookup skill replaced it. Revisited 27 Oct at his request: haiu's compaction method, with attribution, is the ontology slice ([content D-19](content.md#d-19--the-ontology-slice-for-an-entry-ontology-slice-package-2026-10-27), CO-13); no haiu code or LightRAG. | — | | `ontology-lookup` replaces it | **skill** |
| D2 | Full ontology in context with a token budget (`create_prompt.py`, `_fit_context_to_budget`) | condense | Exists as the `ontology_terms` selector with `fit_to_budget@1` (W-9), for small ontologies. | — (selector) | | | |
| D3 | Historian directives, regest data and annotations as context (`create_prompt.py` sections) | keep | The expert's message, the subject and the reviewed annotations are what modelling works from. | — (inputs) | | | |
| D4 | Modelling examples in Turtle (`legacy/pipelines/OPA/src/opa/nlp_ont_pipeline.py:489–505`; `_format_modeling_examples`). *M3:* OPA chose from all ontologized entries, with no accepted-state filter (`legacy/deps/MongoDBAPI/src/MongoDBAPI/ontologies.py:596-625`), and filtered by minimum version after the three hits, so fewer could remain. | keep | Dense top 3 through Embedding `search_lemma`, as OPA did, excluding the subjects; preserve package sub-entry selection or explicit whole-document vectors. Accepted ontology output only is v2's policy, from the refactor. Tags narrow eligibility, not ranking. | sub-workflow, then selector `few_shot_examples@1` | selected subjects, accepted examples → ranked examples | Embedding package, C2 | few_shot_example |
| D5 | Draft competency questions (refactor `steps/kinds/cq.py`, `cq_shacl_recipe.yaml`; V1-D23) | keep | Intent as questions is DMW's top-down side (FR-MODEL-3). | agent | message, ontology → change set of questions | `ontology-lookup`, `propose_change_set` | competency_question |
| D6 | Decide among questions or plans (refactor `decide.py`) | condense | A human `choice` or `review_output` step. | human | | | |
| D7 | Plan the model change (OPA stage 1 designer; refactor `plan.py`; historical STRICT/SUGGEST modes) | condense | Two Workflows: build-out has an optional SUGGEST-only plan; extraction has no plan variant and permits ABox only, with no new terms. No STRICT prompt version in the current design. | agent (`on_request`, build-out only) | selected entries, annotations, expert intent → plan (`text`) | `ontology-lookup` | prompt, step, two Workflows |
| D8 | Write TBox, ABox and shapes (OPA stage 2 coder; refactor `tbox.py`, `abox.py`, `shacl.py`, `model.py`) | condense | Build-out proposes module patches, shapes and the selected entries' ABox examples together (FR-VERSION-4); CQ drafting is the separate D5 Workflow. Extraction writes only ABox via M3-4. | agent | annotations, plan, feedback → change set (build-out) or instance data (extraction) | `ontology-lookup`, `propose_change_set` (build-out), `submit_instance_data` (extraction), `run_checks` | ontology_module, shapes, few_shot_example; ABox batch artifacts |
| D9 | Regenerate with feedback (`regenerate_ontology_pipeline`) | condense | The feedback slot (W-8) or a message in the same session; a rerun is a new turn. | — | | | |
| D10 | Candidate matching against the existing ontology (`legacy/dmw/datamodel-workflow/src/datamodel_workflow/ontology_merge_review.py`, ontology-merging package) | condense | The equivalence check runs before proposing; the add/merge/reject dialog becomes the change-set review. | sub-workflow of tools | proposed term cards, ontology terms → candidate equivalents | `vector_query`, `lexical_match`, `merge_rankings` | |
| D11 | Adapt the ABox after a merge (`transform_abox`, `docs/ontology_merging.md`) | drop | The agent writes the ABox against final terms; review sends back what does not fit. | — | | | |
| D12 | Verify ABox against TBox and shapes (refactor `verify_abox.py`) | keep | The SHACL and consistency layer; examples join the check as data (R-6). | built-in | change set head → `check_report` | `builtin:run_checks@1` | |
| D13 | AI review of a result (refactor `ai_review.py`) | condense | Optional assessing step, run on request. | agent (`on_request`) | change set → assessment (`text`) | `ontology-lookup` | |
| D14 | Human review and acceptance (refactor `review.py`, `accept.py`, `edit.py`; v1 merge review dialogs) | keep | DMW review with the conflict check; logical inconsistency blocks a merge (Q-40). | human (review page) | change set → merged version | | |
| D15 | Publish to GitHub with a version bump and tag (`github_io.py`, merge-publish) | drop | A merge is the new version; mirroring is after the MVP (FR-VERSION-8). | — | | | |

### E · Scale, LLMs and self-reference

| # | v1 step (evidence) | Verdict | Why | DMW kind | In → out | Tools, skills | Item kinds |
|---|---|---|---|---|---|---|---|
| E1 | Batch end-to-end runner (`legacy/dmw/datamodel-workflow/src/datamodel_workflow/e2e_batch_runner.py`) | condense | Corrected 2026-10-21: derived extraction batches 1–N entries per call, caches its shared prefix and resumes without replaying completed calls (W-14); orchestration follows vetting. | same runner | frozen source scope → batch outputs | shared process items | workflow |
| E2 | Mass extraction and mapping (refactor `extract.py`, `map.py`, `extraction_recipe.yaml`) | keep | Corrected 2026-10-21: extraction means ABox instance data against the completed data model (M3-4), not only annotations; modular batches have their own ABox review. | agent, checks, review | selected entries → instance data | `submit_instance_data` | ABox batch artifacts, referenceable examples |
| E3 | LLM catalogue and capabilities (GTA, `model_catalog.py`, NER `model_capabilities.py`) | condense | Discovered facts with sources, no tables in code ([capabilities.md](capabilities.md)). | — | | | **capability_overrides** |
| E4 | Prompt sets as versioned YAML (refactor `generation/prompt_sets/*.yaml`, V1-D14) | condense | Prompts, steps and Workflows are items already (W-1). | — | | | prompt, step, workflow |
| E5 | (new) Improve the process itself | keep | The acceptance criterion: talk about the process and change it as data. | agent | message, process items → change set of process items | `dmw-authoring`, `read_process_item`, `validate_definition`, `propose_change_set` | **tool**, **skill**, prompt, step, workflow |

**Count:** 36 rows: 13 keep, 16 condense, 7 drop (D1 is dropped for the MVP and revisited
later).

## The seeded processes

Historical keys are retained below; the corrected target includes derived extraction.
The library still needs the [corrective change sets](../demo/rg/v1-parity.md#corrective-library-plan-corrected-2026-10-21).
Keys follow W-7.

| Workflow | Role | Steps (key: kind) |
|---|---|---|
| `build_annotation_guideline` | input process, own Thread | `render`: tool `render_annotation_guideline` (proposes the guideline artifact); curator review on the review page |
| `prepare_subject` | sub-workflow, exports `expanded` (in the minimal slice); retired as an agent input (proposal §0.4) | `expand`: tool `expand_abbreviations` on the subject. *M1:* giving the agent the expanded reading next to the original text was a v2 deviation, not v1. v1's annotation loaded raw text for the subject and the examples, and its prompt forbade expanding abbreviations (`legacy/pipelines/NER/src/ner/scripts/data_loading.py:11-32`, `:100-129`; `prompt_creation.py:120-179`; `legacy/deps/Embedding/src/embedding/text_selection.py:10-18`). Every agent reads raw text; expansion serves the embedding only. |
| `select_few_shot_examples` | shared dense input sub-workflow, exports `examples` | package expansion of subject and accepted candidates; `embed_units` updates a persistent package index; `vector_query` applies eligibility and subject exclusions, returns the top `count`: 5 for annotation, 3 for modelling and extraction (M2) |
| `match_equivalent_terms` | sub-workflow, exports `candidates` | `embed_terms`, `embed_proposed`: tool `embed_units`; `vector`: `vector_query`; `lexical`: `lexical_match`; `merge`: `merge_rankings` |
| `annotate_and_model` | build-out, main pipeline over a selected set of 1–N entries | shared preparation and dense examples; `annotate`; `review_annotations`; SUGGEST-only `plan` (`on_request`); `propose`; consolidate suggestions in review; `check`; optional `assess`. CQs by `draft_competency_questions`. |
| `extract_instance_data` | extraction, derived from an exact build-out version (W-13, P-16) | shared preparation, annotation and context items; batch-size parameter, cached prefix, `submit_instance_data`, checks, modular ABox review; no term proposals or STRICT prompt |
| `draft_competency_questions` | main pipeline | `draft`: agent; `decide`: human; `check`: built-in `run_checks` |
| `check_trigger_coverage` | input process, own Thread | `coverage`: tool `check_trigger_coverage` |
| `improve_this_process` | main pipeline | `propose`: agent with skill `dmw-authoring`, output change set of process kinds; curator review |

```mermaid
flowchart LR
  subgraph inputs[inputs: collapsed by default, expandable]
    GL[guideline artifact<br/>from build_annotation_guideline]
    subgraph FS[select_few_shot_examples]
      X1[expand subject] --> E1[embed subject]
      X2[expand candidates] --> E2[embed candidates]
      E1 & E2 --> Q[vector_query]
    end
  end
  A[annotate · agent] --> R[review annotations · human] --> P[propose model change · agent<br/>skill: ontology-lookup] --> C[run checks · built-in<br/>SHACL, consistency, CQs] --> H[curator review]
  GL -.-> A
  Q -.->|examples| A
  PL[plan · agent, on request] -.-> P
```

### Seed items

| Kind | Items |
|---|---|
| tool | `expand_abbreviations`, `embed_units`, `vector_query`, `lexical_match`, `merge_rankings`, `render_annotation_guideline`, `check_trigger_coverage` |
| skill | `ontology-lookup` (processes.md P-11), `guideline-lookup` (reads the guideline artifact by label; bundles it as a reference), `dmw-authoring` (formats of processes.md as references) |
| artifact | the abbreviation table; the annotation guideline (made by the Workflow, not seeded) |
| prompt, step | one per agent and human step above; the tool steps |
| label list, ontology, shapes, questions, examples | the demo project's data (Q-80 (c), (l)) |
| capability_overrides | empty item, so the team sees where overrides go |

### Dense retrieval contract (C2/D4; Corrected 2026-10-21)

- Pin the Embedding 0.5.0 wheel and v1 embedding model, multilingual MPNet at revision
  `4328cf26390c98c5e3c738b4460a05b95f4911f5`. Expand queries and candidates with the
  package table (`--expand-abbreviations`); record its digest and original references.
- `--eligible` names only accepted annotations for annotation or accepted examples with
  ontology output for modelling, at the bound data model version. This is v2's policy, as
  the later refactor had it; original NER and OPA filtered no accepted state (M3). Exclude
  every selected source entry (`--exclude`), including examples whose source is that entry,
  not just equal text.
- NER's vector is the mean of the regest's expanded sub-entry vectors. OPA's
  `search_lemma` uses the package's `selection_logic` over sub-entries. Whole-document
  vectors are an explicit alternative, recorded with the aggregation in the index
  identity. None is equivalent to silently keeping only the first 128 tokens.
- Return up to `count` accepted examples: 5 for annotation (NER's default), 3 for modelling
  and extraction (OPA's) (M2). Fewer if fewer are eligible; never fill with the subject or
  unaccepted results. The refactor filtered accepted results and excluded selected
  documents (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/pipeline_examples.py:177–235`).
- Reuse the package index in the connector's persistent derived work folder, update only
  changed units where the package supports it, and publish its immutable revision in the
  run. Rebuild on a cache miss or incompatible identity, not for every query.
- `lexical_match` and `merge_rankings` belong to D10's equivalent-term matching only.
  A missing package capability is an explicit package follow-up, never a DMW replacement
  ranker. See [vector-search V-7](vector-search.md#v-7--few-shot-example-selection-q-69).

## Acceptance

The criterion is met when, in the browser, on the demo project:

1. The Workflow view of `annotate_and_model` shows the main pipeline and expands the
   few-shot inputs and the guideline's producing Workflow.
2. `build_annotation_guideline` runs with no prompt and proposes the guideline; a curator
   merges it.
3. `annotate_and_model` runs over a selected set of 1–N entries: recorded source scope,
   shared tools, dense examples, annotation review, optional SUGGEST plan, consolidated
   data model proposal and SHACL/consistency checks. A separate CQ Workflow captures intent.
4. In the same Thread, the user asks the agent to change a step of this process; the agent
   reads the items, proposes a change set, a curator merges it, and a fork runs the new
   Workflow version.
5. Extraction is findable from build-out through `derived_from`. After vetting a few
   runs, it processes the frozen scope in groups of one or several vitae, reuses the
   stable prompt prefix, resumes without replaying completed calls, and submits only
   checked ABox data. Each batch opens in the ABox view for its own review.

The step-by-step script and the minimal slice are in
[processes-build-plan.md](processes-build-plan.md#acceptance-script).

## Questions for Johannes

Q-80 in [open-questions.md](../open-questions.md#q-80--condensing-the-v1-workflow-for-the-mvp-example).
The table preserves the original questions; Q-80's status lines are authoritative.

| | Question | Row |
|---|---|---|
| a | Seed the abbreviation table from v1's built `eindeutigeAbk.json` (a carry-over row)? | A2 |
| b | Drop the WebProtégé export and IRI rewriting, and import existing modules once as Turtle? | B1 |
| c | Seed the label list from v1's `annotation_label_classes.md` (a carry-over row)? | B2 |
| d | Keep the trigger-coverage check in the MVP example? | B5 |
| e | Drop retrieval evaluation (test pairs, `embed_eval`) until your retrieval research? | B6 |
| f | Originally: local Ollama? **Decided no:** same embedding model and Embedding package as v1. | C2 |
| g | Drop the INCEpTION round trip, with DMW's span editor as the review? | C6 |
| h | Originally: STRICT/SUGGEST prompt versions? **Decided differently:** two Workflows; SUGGEST-only plan in build-out, ABox-only extraction. | D7 |
| i | Put the regest's ABox into the change set as a few-shot example (not as extracted data) for the MVP? | D8 |
| j | Run the equivalence check before proposing, in place of v1's merge-review matching? | D10 |
| k | Keep the AI review step, as optional? | D13 |
| l | Run the demo on a small sample of real RG regests (public historical data) instead of fictional ones? | seed |

For unanswered items, retain Q-80's open status. The decided items are not reopened here.

## As built (v1 parity, 2026-10-21)

**Corrected 2026-10-21:** this is the superseded build record, not Johannes's approval
of either deviation. Both are being reverted through library change sets, not by erasing
old versions. Built provisionally, awaiting acceptance, as reviewed library items
([v1-parity.md](../demo/rg/v1-parity.md) has the details and the evidence).

| Seeded process | State | Differs from the table above |
|---|---|---|
| `select_few_shot_examples` ("Select similar examples") | in the library, from the RG campaign | agent-chosen raw text, multilingual MPNet, BM25 + RRF `k = 60`, first 128 tokens and per-run index rebuild; `embed`, `dense`, `lexical`, `fuse`; revert to C2/D4 |
| `check_trigger_coverage` ("Check trigger coverage") | in the library | the corpus through `source_scope@1` `{corpus: "bound"}`, read once by the SDK iterator; misses also as `item_refs` |
| `annotate_and_model` ("Modelling mode: annotate and model") | in the library, new versions | agent-chosen `plan` prompt versions (SUGGEST current, STRICT earlier), being superseded by D7; `assess` (`on_request`) added; `assess` reads the change set only through its session (RGC-5) |
| `match_equivalent_terms` ("Match equivalent terms") | in the library | ranks the existing terms (`source_scope@1` `terms`) against the entry, not the proposed terms (a sub-Workflow takes no inputs); the propose step turns matches into candidate proposals with `propose_term_candidates` |
