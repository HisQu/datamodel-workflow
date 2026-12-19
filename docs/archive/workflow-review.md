# The modelling Workflow as built, reviewed against Johannes's intent

**What this is.** A review of the library's knowledge-work Workflows as they stand at `v2` HEAD on 2 Nov 2026 (the
nested "Annotation mode", `f7e31030f`, included), checked against [workflow-intent.md](workflow-intent.md) (WI-…).
It names what matches, what deviates and what is missing. It proposes no design: the design proposal is made from
this review, the intent spec and the v1 map. By DMW Grilling, 2 Nov 2026.

**Read from.** `server/seed/library/items/workflows/*.json` and the step definitions they pin, in
`server/seed/library/items/steps/`.

## 1 · The Workflows as built

| Workflow | Steps, in order (kind) |
|---|---|
| **Modelling mode: annotate and model** | `annotation` (sub-Workflow: Annotation mode) → `find_term_candidates` (tool) → input sub-Workflows `equivalent_terms` and `similar_examples` → `slice` (tool) → `plan` (agent, on request) → `propose` (agent) → `assistant` (agent, on request) → `check` (tool) → `assess` (agent, on request) → `review` (person) → `merge` (tool) |
| **Annotation mode: annotate the entry** | input sub-Workflow `prepare_subject` (expand abbreviations) → `annotate` (agent) → `review_annotations` (person) |
| **Extraction: extract instance data** | input sub-Workflow `prepare_subject` → `extract` (agent) → `review_extraction` (person) → `accept` (person) |
| **Draft competency questions** | `describe` (person) → `draft` (agent) → `check` → `review` → `merge` |
| **Build the annotation guideline** | `render` (tool) → `check` → `review` → `merge` |
| **Select similar examples** (sub-Workflow) | `embed` (tool, expands abbreviations inside) → `dense` (tool, top 3, examples tagged `modelling`) |
| **Prepare the entry** (sub-Workflow) | `expand` (tool `expand_abbreviations`, RG abbreviations artifact) |

## 2 · What matches the intent

- **Merge is the last step of the modelling Workflow, after a person's review** (WI-10.1, WI-10.2).
- **The annotation-only Workflow exists and is nested in the modelling Workflow** (WI-3.3). This was committed today and is not deployed yet.
- **The guideline is its own Workflow, rendered by a tool from the label list and the terms, then checked, reviewed and merged** (WI-3.6).
- **Checks run before review.** Consistency, unsatisfiable classes, shapes and questions run in that order on the review page (WI-8.2, WI-8.3).
- **The modelling proposal can include competency questions and a few-shot example** (`propose` may write the kinds `competency_question`, `few_shot_example` and `ontology_module`) (WI-7.2, WI-8.1 in part).
- **Few-shot examples for modelling are dense top 3 from expanded text** (WI-5.1), inside "Select similar examples".
- **The ontology slice is a tool step** (WI-7.4 in part). Whether it matches Haiu's recall has not been measured.

## 3 · Deviations and gaps

Each item is ranked by how far it moves the Workflow from the intent: **A** breaks the structure he asked for, **B** loses a v1 capability, **C** is a smaller fit.

### A · Structure

1. **No shared skeleton.** v1's annotation and modelling "worked fundamentally the same" (WI-3.1, WI-2.5). Here they are unrelated chains:
   - annotation is prepare → agent → review;
   - modelling is a long tool and agent chain;
   - extraction is prepare → agent → review → accept.

   Retrieving examples, the agent's proposal, the checks, the review and the loop back to the agent are built once for modelling and not reused.
2. **Extraction is not "the same kind of workflow"** (WI-3.2, FR-WF-7):
   - it shares only "Prepare the entry" with the build-out;
   - it has no example retrieval and no checks;
   - it has no batch planning step (FR-DATA-8 "Plan the batches", WI-9.3).

   *Corrected 2 Nov:* it does record its ancestry. `derived_from` names an exact build-out version (`extraction-extract-instance-data.json:2`). The gap is the missing reuse, not the missing link.
3. **Extraction accepts data with no check step** (WI-8.3: "we can't just omit SHACL for abox acceptance"). `review_extraction` → `accept` has nothing between agent and person that runs reasoning and SHACL.
4. **"Talk to the same agent" after a review exists only for annotations and instance data** (WI-10.4, WI-6.6).
   - *Corrected 2 Nov:* "Review the annotations" and "Review the instance data" already offer **Talk with the agent** (`response.talk` in both step definitions).
   - The change-set review that ends modelling, the competency questions and the guideline has no such path.
   - The `assistant` step in the modelling Workflow is the *process* assistant: it takes a free request and proposes process changes. That is a different job, and it sits in the middle of the modelling chain.

### B · v1 capabilities lost

5. **The annotating agent and the extracting agent read the expanded text** (WI-4.2). Both `annotate` and `extract` take `expanded` from "Prepare the entry", and so does `slice`. v1 kept agents on raw text (`legacy/deps/Embedding/src/embedding/text_selection.py:10-11`).
6. **No few-shot retrieval for annotation** (WI-5.2, WI-3.1). `annotate` only gets the label list's examples whose words appear in the entry (`include_examples: matching_subject`). "Select similar examples" feeds only `slice` and `propose`, and only examples tagged `modelling`.
7. **Two abbreviation tables.** "Prepare the entry" uses the RG abbreviations artifact; the example search uses the Embedding package's own table. That is one fact kept twice (WI-3.4).
8. **Competency questions from intent** (WI-8.1). The propose step's output may hold questions, yet its prompt forbids new ones: "No shapes and no new competency questions in this change set: "Draft competency questions" writes those" (`propose-the-model-change.md:71`). Nothing in the modelling Workflow:
   - asks the expert for their intent;
   - checks which open questions the proposal answers;
   - consolidates the unanswered ones into the project's set.

   "Draft competency questions" is a separate Workflow that starts from a person's description.

### C · Smaller fits

9. **Optional agent steps in the main line.** `plan`, `assistant` and `assess` are "on request" steps in the main chain. Each needs a decision from the person even when it isn't wanted, which adds steps without adding value (WI-1.9).
10. **Prompts and filled inputs.**
    - The four parts the annotate step fills itself (corpus description, guideline, label list, entries) are not inputs, so they don't appear as input cards. The filled prompt can't be seen or changed before the step runs (WI-11.2).
    - The run graph's button is a small "Graph" beside the Workflow's name (WI-12.6).
11. **Extraction's two person steps.** `review_extraction` and `accept` are two person steps in a row. It isn't recorded why acceptance can't be the review's own outcome (WI-10.3).
12. **The seed.** It still holds six recorded example runs and four annotation sets from 20 Oct (WI-6.8, open).

## 4 · Not checked here

- **v1's actual stages** are traced in [carry-over/v1-workflow-traced.md](carry-over/v1-workflow-traced.md) (a Sol helper, 2 Nov, 251 citations; spot-checked by the companion). It confirms:
  - v1 annotation read raw text only: "Do not normalize abbreviations" (`legacy/pipelines/NER/src/ner/scripts/prompt_creation.py:163`).
  - Annotation and modelling each retrieved their own similar examples: NER five by default, OPA three.
  - v1's later refactor ran both on one recipe schema and runner.
  - `v1-workflow-as-processes.md` has five factual errors about v1 (M1 to M5).
- **Inside each tool.** Whether `run-the-checks` runs reasoning before SHACL on the configured profile was read from the review page's order, not from the tool.
- **Live Runs.** This review read the definitions, not live Runs.
