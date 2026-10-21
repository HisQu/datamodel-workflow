# v1 parity of the RG modelling workflow (2026-10-21)

Status: built provisionally, awaiting acceptance · Johannes asked for v1 parity of the RG
modelling workflow and prioritised it. The design is
[v1-workflow-as-processes.md](../../components/v1-workflow-as-processes.md); this page
records what was built on top of MVP 1's slice, how, and what is left.

**Corrected 2026-10-21.** Two built choices contradicted Q-80 (a), (f) and (h), as
[Johannes restated](../../sources/johannes-intent-2026-10-21.md#verbatim). The hybrid
few-shot flow (`4ec3dfb6`) and STRICT/SUGGEST plan versions (`b1a900d1`) were agents'
choices, not his decisions. They are being reverted through DMW change sets. This page
preserves the build history; the corrected target and remaining engine prerequisites
are in the [plan below](#corrective-library-plan-corrected-2026-10-21).

Everything ran on a disposable stack (MongoDB `dmw-pc-mongo`, the server from a snapshot of
`HEAD`, the fictional curator `curator@example.org`, a connector paired with the shared
connector data and its dedicated agent profiles) and reached the seeds only through
`dmw-seed-export`. After each export, two small scripts keep what an export would only
churn: an RDF item isomorphic to its seed file keeps the seed's bytes (as in the ontology
move), and an item whose version is unchanged keeps its earlier `provenance.json` entry.

## 1. Few-shot examples by similarity (v1 C2, D4)

**Corrected 2026-10-21:** the following records the agent-built hybrid, now superseded.
The research report's raw-text/BM25/RRF recommendation was an agent proposal, not
Johannes's approval. Restore package abbreviation expansion, dense selection over
accepted results only, exclusion by source identity, recorded sub-entry/whole-document
vectors, top 3 and a reusable index ([C2/D4](../../components/v1-workflow-as-processes.md#dense-retrieval-contract-c2d4-corrected-2026-10-21)).
`lexical_match` and `merge_rankings` remain for D10, outside few-shot selection.

The RG campaign authored this in the app on its own stack
([campaign.md](campaign.md#few-shot-examples-by-similarity-2026-10-20-evening)); it never
reached the seed. Its items were read from the campaign's content repository (read only;
`dmw-rgcamp-mongo` was not started) and proposed in the library as one change set
(`Few-shot examples by similarity (v1 C2, D4) from the RG campaign`), merged after the
curator's audit:

- **Byte for byte from the campaign** (campaign change sets `01a159ea…`, `01a159eb…`, each
  reviewed there by the curator and Ben Reviewer): the tools `embed_units`, `vector_query`,
  `lexical_match`, `merge_rankings`; the steps "Embed the candidate examples", "Rank the
  examples by vector similarity", "Rank the examples by lexical similarity", "Fuse the
  example rankings"; the sub-Workflow "Select similar examples" (exports `examples`). The
  versions are the campaign's, so its saved runs name the same versions.
- **Merged three-way** (RGC-36's method): the library's current propose prompt, propose
  step and modelling Workflow, plus exactly what the campaign's few-shot change set added:
  the prompt's "Similar examples" section with `{examples}`; the step's optional `similar`
  input (`item_refs`) and the `examples` placeholder (`few_shot_examples@1`, ranking from
  `similar`, at most 3, with notes, reduced before `questions`); the Workflow's
  `similar_examples` input sub-Workflow bound to `propose.similar`. The term candidates,
  PS-13's required `candidates` input, the bound corpus description and the alignment rules
  stay as they were.

Checks pass; the only findings are two warnings that were there before (PS-6 on an old tool
version, PS-13 on the import Workflow). The candidates are the project's few-shot examples
tagged `modelling`, through `few_shot_examples@1` (at most 20, RGC-31).

## 2. Optional plan and assessment steps (v1 D7, D13)

**Corrected 2026-10-21:** the two prompt versions below were an agent's implementation
choice after Johannes had already rejected that distinction (Q-80 (h), 2026-10-20).
The target is two Workflows: build-out with an optional SUGGEST-only plan, and derived
extraction with enforced ABox-only/no-new-terms output. It has no STRICT plan variant.
The historical prompt-switch instruction is withdrawn; preserve the versions for old
runs while new versions remove that instruction from current steps and library guidance.

v1's OPA planned a model before writing it (the designer stage, modes STRICT and SUGGEST in
`legacy/pipelines/OPA/src/opa/create_prompt.py`, `_section_mode_rules`), and the refactor had
an AI review of the result (`ai_review.py`). Codex proposed two change sets in the library
(Threads "v1 parity 2" and "2b"), merged after the curator's audit:

- **"Plan the model change: STRICT prompt (v1 D7)":** the prompt "Plan the model change" in
  STRICT mode (existing terms only; the closest term, justified, where none fits exactly).
  It is a change set of its own because a seed keeps each change set's merged versions only,
  and both versions must survive a fresh seed.
- **"Optional plan and assessment steps in modelling mode (v1 D7, D13)":** the same prompt's
  SUGGEST version, which stays current (new terms only where no existing term fits, in two
  sections, additions this entry needs and foundational gaps, as v1); the agent step "Plan
  the model change" (annotations, the reviewer's comment and the term candidates → a plan
  as text, skill `ontology-lookup`, read tools only); the prompt and agent step "Assess the
  result" (change set, check report, annotations → an assessment as text, the read tools
  and `run_checks`); new versions of the propose prompt and step with an optional `plan`
  input; and the modelling Workflow with `plan` (`on_request`) before `propose` and `assess`
  (`on_request`) right after `check`.

The superseded build instructed a curator to pin the plan prompt's earlier STRICT version
(the step's description says so); this is not the current design. The curator removed two repeated
sentences and a "change set description" slip from the SUGGEST prompt and restored the
Workflow's description to name every stage.

**Limits.** "Assess the result" cannot read the open change set: every read tool shows the
Thread's bound content version (RGC-5, `read_change_set` on the roadmap). It runs in the
proposing step's Thread session, so it works from the proposal it made and the check report,
and its prompt tells it to say what it could not see. The plan, assess and propose prompts
each state the alignment rules; moving them into one bundled reference of `ontology-lookup`
is a follow-up, so they cannot drift apart.

## 3. Equivalent-term matching before proposing (v1 D10, V-8)

v1 matched proposed terms against the existing ontology in its merge-review dialog
(`legacy/dmw/datamodel-workflow/src/datamodel_workflow/ontology_merge_review.py`). Codex
proposed "Equivalent-term matching before proposing (v1 D10)" (Thread "v1 parity 3"),
merged after the curator's audit:

- **`embed_units` and `lexical_match`, new versions:** `checked_units` accepts any sized
  iterable, so the SDK's scoped units pass; nothing else changed.
- **Four tool steps and the sub-Workflow "Match equivalent terms"** (`embed`, `dense`,
  `lexical`, `fuse`, exporting `candidates`), shaped as "Select similar examples": the
  existing ontology terms come from `source_scope@1` `{terms: {term_kinds: [class,
  object_property, datatype_property], modules: []}}` (one unit per term, its IRI and card),
  ranked against the entry (`subject_text@1`, plain) densely and by BM25 (depth 20, exact
  matches kept) and fused by RRF (`k` 60, 20 results).
- **Propose step and prompt, new versions:** an optional `equivalents` input
  (`item_refs`) shown as "Existing terms close to this entry"; the tools
  `propose_term_candidates` and `read_thread_entries`; a last instruction: after proposing,
  file a candidate proposal for each added class or property that may duplicate an existing
  term of the same kind, with scores, evidence and a rationale, naming the ranking's Thread
  entry as `tool_run_entry` when the candidate came from it. The review page shows them
  (CU-6).
- **The modelling Workflow:** `equivalent_terms` right after `find_term_candidates`, bound
  to `propose.equivalents`.

A curator change set then repinned "Select similar examples" and its two steps onto the
new tool versions (a seed keeps every pin current; the tools still take inline lists).
`tests/seed/test_library_tools.py` runs `lexical_match` on a scoped, non-list input.

**Limits.** The sub-Workflow takes no input from the Workflow, so it matches the terms
against the entry, not against the reviewed annotations or the proposed terms; the agent
connects the ranking to the terms it adds. The dense query is the whole entry, cut at 128
tokens (as in the few-shot selection). The scope held every module, so the deprecated
old-core terms were ranked too and the prompt forbade them as targets; since phase 3 the
model holds no old-core term. Candidates come from an
agent turn that names the ranking's entry, not from the tool run itself, because a tool
step cannot call MCP tools and runs before the change set exists.

## 4. Trigger coverage over the bound corpus (v1 B5)

v1 checked the guideline's trigger phrases against the corpus (`check_rg_local.py`). The
library had the tool `check_trigger_coverage` but no Workflow, since no selector gave a tool
the whole corpus (RGC-27). Codex (`gpt-6.1-sol`, through the connector, Thread "v1 parity 4:
trigger coverage over the bound corpus") proposed change set "Trigger coverage over the
bound corpus (v1 B5)", merged after the curator's audit:

- **`check_trigger_coverage`, new version:** the same matching rules; it reads the corpus
  once, unit by unit through the SDK's scoped iterator (never spread into an array), stops
  when every trigger has its examples, names the units read and the scope digest in the
  summary, and gives a second output `misses` (`item_refs`: the term's IRI, `refers_to:
  term`, the trigger as label), ordered by term and trigger.
- **Step "Check trigger coverage":** `corpus` from `source_scope@1` `{corpus: "bound"}`;
  `terms` and `properties` with the exact selectors of "Find term candidates" (by role
  `term_properties`); `maximum_examples` 3.
- **Workflow "Check trigger coverage":** its own Thread without a subject, one step,
  exporting `report` and `misses`.

The curator shortened the Workflow's description (the first edit broke PS-1, 200
characters). The tool was run on fictional inputs with the corpus as a non-array iterable,
and `tests/seed/test_library_tools.py` now does the same for it and for `merge_rankings`.
Its first live run waits for the PC owner's consent (Morning approvals in the
[README](README.md#morning-approvals)).

## The modelling Workflow as built (superseded)

"Modelling mode: annotate and model", as the library seed holds it. Inputs are collapsed
sub-Workflows on the Workflow page; `on_request` steps wait until a participant starts or
skips them.

| Key | Kind, start | Inputs | v1 stage |
|---|---|---|---|
| `prepare_subject` | input sub-Workflow | the subject | A3 abbreviation expansion |
| `annotate` | agent, automatic | expanded reading, label list, guideline | C3, C4 |
| `review_annotations` | human | annotations | C7 (INCEpTION dropped) |
| `find_term_candidates` | tool, automatic | reviewed annotations; core and reference vocabularies by role | D10, taxonomy side |
| `equivalent_terms` | input sub-Workflow "Match equivalent terms" | the entry; the existing terms | D10, ontology side (**new**) |
| `similar_examples` | input sub-Workflow "Select similar examples" | the entry; examples tagged `modelling` | C2, D4 (**new in the seed**) |
| `plan` | agent, **on request** | reviewed annotations, reviewer's comment, term candidates | D7, agent-built SUGGEST/earlier STRICT versions; Corrected 2026-10-21: SUGGEST-only build-out plan |
| `propose` | agent, automatic | annotations, comment, candidates, `equivalents`, `similar` → `{examples}`, `plan`; files candidate proposals | D3, D4, D8, D9 |
| `check` | built-in `run_checks` | the change set | D12 |
| `assess` | agent, **on request** | change set, check report, annotations | D13 (**new**) |
| `assistant` | agent, on request | the Thread | E5 |

Curator review on the review page (D14) follows, with the candidate proposals beside each
new term. Beside it, "Build the annotation guideline" (B4) and "Check trigger coverage"
(B5, **new**) run in Threads of their own. This historical build dropped B1, B3, B6,
C6, D1, D11, D15, E1, E2. **Corrected 2026-10-21:** E1 is now condensed into the batch
runner and E2 is required instance extraction (M3-4); neither is dropped from the target.

## Corrective library plan (Corrected 2026-10-21)

Docs only in this lane. A later helper authors these changes through DMW change sets,
checks and review, then exports merged library history. No direct seed edits, history
deletion or rewriting old run pins. Reuse existing items before creating alternatives.

1. **H14-CS-1 · Dense examples.** Version `embed_units` and `vector_query` as thin
   Embedding 0.5.0 adapters: package expansion/table identity, accepted eligibility,
   source exclusions, explicit vector construction and persistent incremental index.
   Reuse the package-backed expansion tool. Version the candidate-embedding and dense
   ranking steps and "Select similar examples" to export dense top 3; remove its lexical
   and fusion uses. Retire the two example-specific lexical/fusion steps from active
   guidance; retain the tools and D10 consumers. Repin the propose step's `similar` input
   and `{examples}` rendering, annotation consumers and parent Workflows together. Prove
   self-exclusion, accepted-only selection beyond 20 candidates, expansion/aggregation
   identity, top-3 order and an unchanged second query reusing its index.
2. **H14-CS-2 · Build-out.** Version "Plan the model change" prompt/step as SUGGEST-only;
   remove STRICT-switch guidance. Version "Modelling mode: annotate and model" for the
   selected 1–N entry scope, shared preparation/annotation/context, optional plan and
   consolidated term proposals with examples. Keep CQs in their separate Workflow.
   Preserve current alignment inputs/checks and assessment limits. Review with an expert's
   selected set and one-entry case. Historical STRICT versions remain addressable.
3. **H14-CS-3 · Derived extraction.** Extend/reuse M3-4's "Extract instance data from
   the entry" Workflow as the separate extraction item; record `derived_from` to the
   vetted build-out version. Reuse shared pins; add batch-capable instance-modelling
   steps/prompts with `batch_size`, cached model/convention/example prefix and only
   `submit_instance_data`. Add per-group ABox manifest proposals and independent ABox
   review; explicit reviewed example promotion follows. Verify one/several vitae per
   call, source evidence, rejection of new terms, prefix reuse, crash/resume without
   replay, and forward/reverse derivation links in the library.
4. **Prerequisites and handoff.** W-13/W-14 and P-16/P-17 specify missing engine contracts:
   selected-set inputs/outputs, agent parameters, multi-entry M3-4 submissions, ABox batch
   schema/acceptance, Workflow ancestry parsing plus `dmwp:derivedFrom` and library lookup.
   Complete these before CS-2/3; missing accepted-annotation scopes or package aggregation
   support must also be delivered explicitly before claiming CS-1 parity. Update any
   process-shape/CQ library items that depend on the new contracts in their change sets.
   Vet a few extraction runs, then batch-run the frozen plan. Export only after review
   and fresh-load validation, keeping the existing reference Workflow versions usable.

## Finding: the library history could not replay on a fresh server

The first fresh `just seed-rg` stopped in the library's history: "No item version in this
repository has this reference" (and `tests/seeding/test_process_checks_gate.py` failed the
same way). Earlier lanes edited some library files straight in `items/` (37 versions: lane
B's role wording, the ontology move); on a server those versions are made only by the
loader's own change set "Seed library: items", which runs after the history and which
`dmw-seed-export --with-history` leaves out by its title prefix. This lane's change sets are
based on those versions, so their replay found nothing to build on.

Worked around in content: the export went to a folder not named `library`, so the history
kept that stack's "Seed library: items" (restricted to the library's items, ahead of this
lane's six change sets, in one file), and its "Seed library: module" was dropped (the loader
declares the library before any history; replaying it changes nothing and is refused). A
fresh server now builds every library item from history ("76 already there" for the items
layer), and a later export from a server that loaded this seed needs no trick. For the
seeding owner: `dmw-seed-export` should keep the loader's items change set when a later
exported change set builds on its versions, and name history files so that file-name order
is merge order (they are named by model-version hash, and the loader replays them sorted).

## Evidence

- **Gate** on a snapshot of `HEAD` with its own dependencies and test MongoDB
  (`dmw-pc-test-mongo`): `just verify` first failed only in
  `tests/seeding/test_process_checks_gate.py` (the history finding above). With the fixed
  history that test asserted one items-layer merge, which no longer happens since every
  library item comes from history; it now asserts the history replayed. Then `just verify`
  passed: server 1066 passed, 4 skipped; web 434; connector 253, 1 skipped; the tool
  packages; one live Claude Code and one live Codex turn.
- **Fresh `just seed-rg`** on an empty MongoDB (`dmw-pc-seed-mongo`) with the fixed history:
  exit 0 in 561 s; library 9 + 1 + 7 change sets from history, RG 28 + 4, the library pin,
  all eight saved runs.
- **Tool code** on fictional inputs: `tests/seed/test_library_tools.py`
  (`check_trigger_coverage`, `lexical_match` with scoped inputs, `merge_rankings`). The
  embedding tools need the pinned model and run only live.
- **Not run:** any tool step live (Morning approvals in the [README](README.md#morning-approvals)),
  and so no live modelling run of the new Workflow version.

## Left

- **Item 5, OM-CS-5 and OM-CS-6** (ontology move phase 2): not started. RG III 01482 and
  RG VI 02029 enter the seeded sample through a saved run's `corpus_keys` (the sample's only
  way in, `tools/rg/dmw_rg/sample.py`), so they come with the OM-CS-5 Thread that makes them
  reference examples. OM-CS-3 stays open for Johannes; OM-CS-7 untouched. (Replaced
  2026-10-21 by [phase 3](ontology-move-phase-3.md): the old core leaves without a bridge,
  and the build-out runs replace OM-CS-3.)
- **Known limits, unchanged:** a tool step proposes one item; bindings embed a per-server
  library pin, so saved runs that read bindings do not import elsewhere; the taxonomy is
  out of an agent's reach outside the matcher's tool step; an agent cannot read an open
  change set (RGC-5, hits "Assess the result"); `few_shot_examples@1` caps the candidates at
  20 (RGC-31; the items scope and the new `embed_units` could lift it).
- **Not saved runs:** the four authoring Threads (Codex) live only on the disposable stack;
  the library seed has no saved-runs folder. Their change sets, with the curator's merge
  reasons, are in the library history.
- **Follow-ups:** the alignment rules stated once, in a reference `ontology-lookup` bundles,
  instead of in three prompts; a first live run of each new step on RG, recorded as saved
  runs; the stack-only capability overrides (Codex reports no context size) as a library
  item, if Johannes wants library Threads to run agents without a project override.
