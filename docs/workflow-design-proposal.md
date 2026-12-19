# DMW v2: one skeleton for knowledge work

Design proposal, 2 November 2026. For Johannes and the DMW orchestrator. **Agreed by Johannes on 2 Nov at about
19:30**; section 0 is the version to build.

Drafted by Astra (gpt-6-astra) from [workflow-intent.md](workflow-intent.md), [workflow-review.md](archive/workflow-review.md)
and [carry-over/v1-workflow-traced.md](carry-over/v1-workflow-traced.md). Checked against the intent by DMW Grilling.

## 0 · As agreed, with every ambiguity resolved (DMW Grilling, 2 Nov, 19:34)

**Where this section and the sections after it differ, this section wins.** Resolutions marked *(provisional)* are
the companion's reading of his intent, made because he is away tonight ("it ust work without me"). He can change any of
them in the morning.

### 0.1 Who decides what tonight

- Johannes took all five decisions: 1A, 2A, 3A, 4A and 5A (see the check below).
- **E1's ADR** is written as *proposed*. E1 is built **provisionally, awaiting acceptance** (AGENTS.md, provisional-builds). He took decision 1A, but has not yet accepted the ADR text.
- **Nothing is approved or merged in his name inside the app.** Library and RG changes land the way seed and library content land today: through the repository's gate and the library-history export, each as a change set with its provenance. His first in-app reviews happen on the new Workflows themselves.
- **Terra may use the real app tonight:** he is away from the PC. The desktop rules still hold: its own virtual desktop, fictional accounts, nothing personal on screen.

### 0.2 Side by side in RG, with reuse

- **Steps, prompts and tools are revised in place:** new versions of the same item IDs. That is the reuse ledger below.
- **The five root Workflows are new items,** each with `derived_from` its current counterpart. The current roots keep pinning their old step versions and keep running unchanged. So both sets appear in RG side by side.
- **Names:** each new root carries its current name plus " (neu)" in German and " (new)" in English *(provisional)*. When he has reviewed them, the old roots retire (CS-10) and the marker goes.

### 0.3 Start modes (decision 5A)

- **Superseded on 3 Nov, 00:27, by his answer to O4 (see "His answers" under 0.8):** nothing starts by itself.
  He picks the step he wants (Run, or "Run to here"). Only its dependencies run on their own, and only those whose
  inputs are all filled; a dependency with an open input stops and asks.
- ~~Every step starts on its own once its inputs are complete. That includes agent steps.~~
- **Person steps** open and wait for a person.
- **On request only:**
  - Talk with the agent;
  - Plan the model change;
  - Assess the result;
  - starting an extraction batch (`run_units`);
  - the process assistant, a Run action through "Improve this process", not a step.

### 0.4 The five Workflows, step by step (canonical)

The input sub-Workflow **Select similar examples**, used below, has four steps:

| Step | Kind | What it does |
|---|---|---|
| `eligible` | tool | accepted results of the given pool. Drops the current entry, deprecated examples and examples from incompatible model versions |
| `expand` | tool | raw text through the one abbreviation table, giving embedding-only text |
| `index` | tool | encodes that text with the pinned HisQu/Embedding package. Header and subentries are encoded separately; unchanged vectors are reused |
| `rank` | tool | top `count` |

- **Inputs:** `pool` and `count`.
- **Output:** examples as **raw** entries with their accepted results. If the pool holds fewer, it returns fewer and says why.

**Superseded at 19:46 by Johannes's correction:** expansion and embedding are done once, in bulk, per corpus
version, never inside a Run:
> "i would have expected the expanded abbreviations and emebdding workflows to be done already and in bulk and marked as completed as that is the same as it was in v1 because only that way a vector database search can be efficient right? Or at least we wouldn't trash the cpu for every entry again and again"

This matches WI-4.3 ("we can precompute (or have precomputed) the whole vector database") and v1's S4. v1 built one
persistent FAISS index over the corpus. Retrieval only looked vectors up in it (`legacy/deps/Embedding/src/embedding/lemma_embedding.py:95-189`;
`legacy/pipelines/NER/src/ner/scripts/example_retrieval.py:39-89`). Today's `embed_units` keeps only a per-PC cache of
the example pool (`server/seed/library/items/tools/embed-units.py:181-185`). Every new host encodes again, and the
corpus itself is never embedded.

- **New corpus-level Workflow "Embed the corpus"** (tools only, no agent):
  1. `expand` (Expand abbreviations, the one table);
  2. `index` (`embed_units` over the pinned HisQu/Embedding package, encoding header and subentries separately);
  3. `publish`: the index becomes versioned derived data of that corpus version, marked complete.
  - It runs once at import and again on each corpus update, re-encoding only changed documents (FR-CORPUS-3).
  - It runs as a heavy job on the fleet or a PC, never on the server.
  - Every Run and every PC reuses the published index; none encodes it again.
- **Select similar examples, per Run,** has two steps:
  1. `eligible`;
  2. `rank`: it looks up the entry's and the candidates' vectors in the published index for the Run's pinned corpus version.
  - No expansion and no encoding happen in a Run.
  - An entry that isn't in the index yet (not expected after import) is encoded alone and reported.
- **Owner questions for the orchestrator:** where the published index is stored and how a PC receives it (download, not recompute). The embedding package owns its file format.
  - **Store format accepted (Johannes, 3 Nov, 00:51: "Yes").** The orchestrator's version: the server stores only the
    vectors, once, as generic derived data named by digest (encoder, its version, the abbreviation table's digest);
    `rank` is a tool item; each PC downloads and caches the index by digest and never recomputes it.
- **One index, two users (Johannes, 19:47):** "enhancing the inbuilt search feature with a vectorbase search too would also only work if that was its own sub workflow".
  - "Embed the corpus" is its own Workflow, and its published index is the one corpus index.
  - The Workflows' example retrieval reads it.
  - So does the documents page's search, which gains a vector ("semantic") mode beside Simeon's text search: the query is expanded and encoded once per search, then looked up in the index.
  - No search path builds its own index.
  - This answers his 19 Oct intent: "i would expect the whole store to be searched from embeddigns", and "build the rest and vector based search alongside it and have that for the expert search" (WI-4.3, F139 to F141).
  - Owner: the search and embedding components; the semantic mode's view is a frontend item.

The sub-Workflow **Draft the questions** (new, a composition of existing steps) is used by Modelling mode and by Competency questions:

| Step | Kind | What it does |
|---|---|---|
| `draft` | agent | the existing "Draft competency questions" step. Reads the intent, the raw entries, the reviewed annotations if any, and the existing questions. Writes candidates in plain language with their evidence and no invented expected answers |
| `consolidate` | tool | **new**, no LLM. Gives a candidate that matches an existing question that question's ID; flags possible duplicates and never merges them; makes the rest new questions, "not checked" |
| `check` | tool | Run the checks, questions phase, against the *current* model. It shows which questions the model already answers and which are model gaps |
| `review` | person | Review the change, with Talk with the agent (E2), looping back to `consolidate` |

**Annotation mode (new root; nested unchanged in Modelling mode)**

1. `examples`: Select similar examples, with the pool of accepted annotation sets and a count of 5.
2. `annotate` (agent): reads the raw entries, the full label list, the guideline, the corpus description and the examples. No expanded text. Writes annotations and its short answer.
3. `check_annotations` (tool, a new definition over the existing validators): exact spans, valid labels, no overlaps.
4. `review_annotations` (person): edit, save, send to the agent, or scrap. Talk with the agent loops back to 3.
5. `save_annotations` (tool, Merge the change): a new version of the annotation set.

**Competency questions (new root; replaces "Draft competency questions" as the entry point)**

1. `intent` (person): Describe the request.
2. `questions`: Draft the questions.
3. `merge` (tool): Merge the change.

**Modelling mode (new root)**

1. `intent` (person): Describe the request. What should the model express, and which questions should it answer?
2. `annotation`: Annotation mode.
3. `questions`: Draft the questions. It has no merge of its own: the questions merge in step 12.
4. `term_candidates` (tool): Find term candidates.
5. `equivalent_terms`: Match equivalent terms.
6. `slice` (tool): Select the ontology slice, from the raw entries, the reviewed annotations and the pinned model. No expanded text.
7. `examples`: Select similar examples, with the pool of accepted modelling examples and a count of 3.
8. `propose` (agent): reads steps 1 to 7, plus the plan if one was requested. Writes the change set (patches in RG's namespace, plus the entry's ABox as a modelling example) and the **coverage record**: for each reviewed question, what answers it and why, or why not.
   - It drafts no questions of its own.
   - If it finds a question missing, it lists that in the coverage record as "suggested by the agent". Step 9 stages it as a candidate, and step 11 reviews it *(provisional; his 30 Oct "Yes" to the modelling step adding questions shown as "not checked")*.
9. `coverage` (tool): the consolidate step again, now updating coverage and staging any suggested questions.
10. `check` (tool), in this order:
    - syntax and evidence;
    - the graph of the model plus the proposal, and whether the affected examples still fit;
    - reasoning on today's engine profile (OWL 2 RL, with its limits shown); an inconsistency blocks;
    - SHACL; a blocking violation needs a fix;
    - the questions.
11. `review` (person): per term, add, merge into an existing term, or reject. For the whole change: edit, approve, scrap, or Talk with the agent, which loops back to 9.
12. `merge` (tool): the model change and the question set together.

Beside the main line: `plan` (agent, on request, feeds step 8) and `assess` (agent, on request after step 10; advice only).

**Extraction (new root, `derived_from` the new Modelling mode)**

1. `plan` (tool): Plan the batches.
2. `review_plan` (person).
3. `run_units` (tool, on request), for each unit:
   - context (tool): the raw unit, earlier results and the slice;
   - examples: Select similar examples, with the pool of accepted ABox examples and a count of 3;
   - `extract` (agent): ABox only, raw text, no schema-edit tools;
   - check (tool): as step 10 of Modelling mode;
   - unit review (person), with Talk with the agent.
4. `assemble` (tool).
5. `check_vita` (tool).
6. `review_vita` (person): one accept decision.

Notes:
- **A vita in one unit:** steps 3's unit review and 6 are one decision, not two.
- **No annotation pass and no question drafting.** Statement evidence anchors are mandatory.
- **If E4 doesn't land tonight:** extraction runs one entry as one unit, with no plan, and says so *(provisional)*.

**Build the annotation guideline (new root)**

1. `render` (tool).
2. `coverage` (tool): Check trigger coverage, on raw text.
3. `check` (tool).
4. `review` (person).
5. `merge` (tool).

There are no examples and no agent.

**Retired from active use once the new roots are reviewed** (history stays readable):
- Prepare the entry, as an input for agents;
- Check trigger coverage, as a separate Workflow;
- Correct knowledge data;
- Accept the knowledge data, for new extractions;
- `plan`, `assess` and `assistant` as main-line steps.

### 0.5 Pools and the seed (decision 4A)

- **Both pools start empty.**
  - The annotation pool loses the four seeded annotation sets.
  - The modelling pool has no audited RG starter examples: `server/seed/rg/items/few-shot-examples/` holds only two fictional test-data items for shapes.
  - A Run with an empty pool works without examples and says so. Its reviewed and merged results fill the pool.
  - No examples are invented to fill a pool *(provisional; WI-5.4: starter examples are audited with the historians, never a made-up gold set)*.
- **Seed changes:**
  - the six recorded runs in `server/seed/rg/rg-derived/saved-runs/` leave the seed;
  - so do the four annotation sets in `server/seed/rg/rg-derived/items/artifacts/annotations-of-*.json`.
- **On the server,** a migration removes these seeded Runs and annotation sets. It is proven on a disposable copy first (D-7). Anything people added on top (forks, comments) stays, and the migration reports it *(provisional)*.

### 0.6 What lands tonight, and what follows

- **Must land:**
  - raw text for every agent;
  - Select similar examples with pool and count, for annotation and modelling;
  - Draft the questions, nested in Modelling mode and Competency questions;
  - the propose prompt reading questions, with the coverage record;
  - the ordered checks before extraction acceptance (E3);
  - the five new roots in RG, side by side;
  - the seed migration;
  - the four `check-one-owner` rules;
  - the vocabulary edits in the same commits.
- **Lands if it fits:** E1 (provisional), E2, E4, E6.
- **Follows:**
  - E5;
  - the slice-against-Haiu comparison;
  - the example-count measurement;
  - the library-tool slice option.

### 0.7 The three review loops (Sol plus Terra, each in its own sandbox)

Each loop runs its Runs on its own disposable stack, with fictional accounts and RG's seed, and never on the server database. Sol reads the definitions and the logs; Terra drives the app.

| Loop | What it runs | It passes when |
|---|---|---|
| **L-A** | Modelling mode on one RG regest, end to end: annotation, one Talk-with-the-agent round, questions, proposal, checks, review and merge | the agents' recorded inputs contain no expanded text; the 5 and 3 examples are raw; the coverage record names every reviewed question; merge saves the model and the questions together |
| **L-B** | Annotation mode alone, then Extraction of one vita, including a deliberately inconsistent ABox | the inconsistency is blocked before acceptance; one accept decision for one vita |
| **L-C** | Competency questions alone, then Build the annotation guideline | a duplicate candidate is flagged, not merged; the guideline is merged without any agent call |

All three must also find: the old roots still run unchanged; the new roots show "(neu)"; every step starts as 0.3 says.

### 0.8 Discrepancy check against v1, the v1-era notes and his words (2 Nov, 20:05)

Three Sol checks compared section 0 with v1's code and branches (A), the v1-era design notes (B) and his collected
words (C). Their reports, with every citation:
`carry-over/workflow-discrepancies-2026-11-02-{A,B,C}.md`. They made 46 findings, which merge into the items below.
The companion checked the blockers' v1 evidence in the code. **Resolved** items follow v1 or his recorded words, so
nothing is re-asked. **Open** items wait for his answer before the final deployment; the recommendation is built
provisionally meanwhile.

**Resolved, tonight if at all possible** (these change what gets built now):
- **R1 · Edits are rechecked** (B1, blocker). An edit or term mapping in a review makes a new revision. Checks run again on it, and approval names that exact revision. Stale results never authorise changed content. (WI-8.3; v1 acceptance rechecked, trace S10.)
- **R2 · Each subentry vector includes its vita header** (A6). This is v1's encoding (`legacy/deps/Embedding/src/embedding/lemma_embedding.py:177-182`). It is recorded in the index identity, and it applies tonight because the index is built tonight.
- **R3 · Two ranking policies on the one ranker** (A5). Annotation uses mean pooling, as v1's NER did. Modelling and extraction use per-subentry selection, as v1's OPA did through `selection_logic`. The policy is a parameter of `rank`, not a second retrieval path.
- **R4 · The research intent reaches annotation and extraction too** (A9). It is a visible, editable input, as in v1's refactor recipes. It counts as instruction; the sources stay the evidence.
- **R5 · The modelling ABox carries source anchors like extraction's,** and they survive merge (C1, B11; WI-6.2).
- **R6 · Extraction asserts only what the passage states** (A12; WI-9.4). Claims are typed explicit, interpretive or unresolved, and interpretive ones are refused before acceptance.
- **R7 · The example cut-off is the policy he accepted on 27 Oct** (A4, B2, C6). "Renewed" means last changed at a model version. The cut-off is named by version label, as a project setting with no cut-off by default. Examples that use retired terms drop out. Among several accepted versions of one source, the newest compatible version is used.
- **R8 · The checks' profile is an input** (C2). Today only OWL 2 RL is available, and the page says so. SHACL and the questions run on its closure. An unavailable profile reports "cannot run", never "pass".
- **R9 · New terms carry their raw trigger forms** (A10). This includes `stringInRG`-style word forms, the definition and examples, so the guideline can render them. v1's rule stays that a label without its own trigger gets no inherited examples.
- **R10 · Extraction pins a released model, a vetted extraction Workflow and pilot evidence** before a large batch (B4; decision 3A).

**Resolved, after tonight** (views or follow-ups for the orchestrator to schedule):
- **R11 · Release regenerates the guideline.** The release Workflow runs the deterministic renderer for changed ontology or label inputs and publishes the guideline with the module set, as v1 did (A3, B9).
- **R12 · Merge review keeps v1's choices:**
  - after each proposal revision, the matcher shows type-compatible, scored targets for each new term;
  - per field, the reviewer chooses what to keep when merging;
  - this follows his "at least the same amount of choices" (A7; WI-10.3).
- **R13 · The review shows what is needed to decide:**
  - the snippet alone, and merged;
  - the Turtle;
  - a regest view with raw passages, ABox assertions and anchors;
  - ontology terms opening beside it;
  - the guideline beside the annotations.

  (A11, C5; WI-9.5, WI-10.6, WI-6.7.)
- **R14 · Starter examples.** After the deploy, fresh Runs on chosen entries produce starter proposals. These are marked unapproved and are for his and the historians' audit. This corrects 0.5's "No examples are invented", which misread WI-5.4: he asked for starter examples to audit, never for a gold set (C4).
- **R15 · Question review.** The tool stays conservative. The person may merge, split or defer questions, and sees an added/revised/dropped diff with reasons (B12).
- **R16 · Batch auto-accept.** A per-batch setting accepts fully valid results without a person, for review steps marked automatable. It is off by default (B5; WI-2.7).
- **R17 · Versions follow his semantic-version policy:** 1.0.0 at a project's first start, small increments, and suggested bumps by diff. The existing versioning owner handles it (B6, C20).
- **R18 · Rerun from any output** reuses completed frozen results (B8; WI-12.4). This uses the existing fork and attempt contract.
- **R19 · The intent spec gains his settled words that it had left out:**
  - release and library publishing as Workflows;
  - skills;
  - memories (personal only);
  - the two edit paths;
  - Run lifecycle controls;
  - the source graph;
  - library inheritance;
  - one owner for annotation validation;
  - the embedding evaluation and licence check;
  - LLM route and cache;
  - retire versus withdraw;
  - the language of stored agent text.

  (C7 to C19; added to `workflow-intent.md` as WI-14.)

**Open, for Johannes** (numbered as put to him on 2 Nov):
- **O1 · "Talk with the agent" on change-set reviews (E2), even if the landing is later.** His words require it on every review, and loop L-A tests it, but section 0 listed E2 as "if it fits" (A2, B13, C3). *Recommend: must land, even if the landing moves later.*
- **O2 · Overlapping annotations.** v1 allowed them: "allowing overlaps but preventing re-matching" (`legacy/pipelines/NER/src/ner/scripts/llm_and_validation.py:77`). Section 0 and today's annotate prompt forbid them (A1, blocker). *Recommend: allow them, as v1 did.* The check refuses only exact duplicates of the same label and span.
- **O3 · Rule-based mapping as an alternative to extraction by an agent.** v1's refactor had it: `steps/kinds/map.py`, `map_recipe.yaml` (A8, B10). *Recommend: keep the producer slot typed so a mapping tool can fill it later, and don't build it tonight.*
- **O5 · Merging a revision that was never checked** (raised by the orchestrator's E2 lead at 20:06, while checking R1).
  - **Today:** "No check run blocks nothing here: it needs the acknowledgement" (`server/src/dmw/content/reviews/rules.py:80-93`). That follows his Q-40 of 20 Oct: "logical inconsistency blocks a merge; other failing checks and conflicts need the explicit acknowledgement".
  - *Recommend:*
    - every new revision gets its checks run automatically;
    - merging a revision with no check run at all is refused;
    - "cannot run" (R8) still needs his acknowledgement, shown as "cannot run", never as a pass;
    - Q-40's acknowledgement for other open findings stays.
  - *Alternative:* keep today's rule.
  - This changes his own earlier decision, so nothing is built for it until he answers.
- **O4 · Inspecting before agent steps, with 5A.** He wants to review filled inputs "beofre the step goes", and to run like a notebook. 5A starts steps on their own (B7, C7, C21). *Recommend: a per-Run switch, "Stop before agent steps".* While it is on, an agent step waits, shows every filled input and the prompt, and runs when he presses Run. It defaults to on for a Workflow not yet proven, and to off for a finished one (WI-2.7). Tool steps still start on their own.

**His answers (3 Nov, 00:27; verbatim in `sources/johannes-intent-2026-10-27-frontend.md`, "His answers to the open
discrepancy items").** These win over O1 to O5 above.

- **O1 · Talk with the agent is an option, never a requirement.** Every review can end with approve, edit or reject
  and be done. The requirement taken from his words is WI-10.4: a Talk step "that shoudl be somethign that can be done
  on any review step". Today that option exists on annotation and instance-data reviews (`response.talk`), not on
  change-set reviews; E2 adds it there. *Default (companion, provisional): E2 lands if it fits; it does not hold the
  landing. L-A's Talk round runs on the annotation review.*
  - **How E2 is built (his follow-up, 00:49: "review steps share a common class right? … i jsut want to majke sure
    thigns are modular abuild and not throw away").** Today every review is a person step, and the Talk step is one
    shared item (`talk-with-the-agent`) that a review pins. But the review answer has four flat kinds with no common
    part: `review_output`, `review_change_set`, `decide_results` and `review_memory`
    (`server/src/dmw/content/process/step_responses.py:48-143`). Only `review_output` has `talk` and `comment`, and
    `dmwp:offersTalk` is limited to it (`dmw-process.ttl:1680-1690`). So E2 lifts the reviewed input, the comment
    and the Talk option into **one common review part**, which each kind specialises with its own decisions:
    approve or edit; merge, send back or scrap; accept or reject; confirm or discard. `offersTalk` widens to that
    common class in the same commit. There is no second Talk and no Talk built for each kind. If E2 doesn't land
    tonight, it's built this way when it does.
- **O2 · Overlaps allowed, decided.** "we should make sure that we don'T get the models performance trashed because of
  it, because usually you wouldn't have those." So: the prompt tells the agent overlaps are allowed but rare (nested
  or genuinely double readings only); the check refuses exact duplicates of label and span; the loops compare overlap
  counts and annotation quality on the starter entries against tonight's no-overlap baseline and report it.
- **O3 · Not his intent; not carried.** v1's refactor (agent-built, early October) added "map": for a source made of
  fixed fields, such as a table row, an authored recipe maps each field straight to a property, with no LLM
  (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/corpus/mapping.py:1-40`,
  `steps/mapping.py:77`). His recorded words never ask for it; their only "rule based" is the label list
  (`sources/johannes-intent-2026-10-20.md:93`). *Decided (00:50): nothing built, no slot work, not carried. "the
  researcher can use the DMW to build exactly that themselves as a tool": a mapping is a library tool item a
  researcher writes, used as a tool step, like any other.*
- **O4 · Decided, A, with pull execution.**
  - Nothing runs by itself. He picks a step: Run, or "Run to here" (exists:
    `frontend/src/features/threads/page/steps/StepRow.tsx`, `runReach.ts`). Its dependencies run on their own only if
    every input is filled (default, earlier output or external data). A dependency with an open input stops and asks.
  - The per-Run "Stop before agent steps" switch lands too: with it on, an agent dependency stops and shows its filled
    inputs and prompt before it goes.
  - **An agent step's prompt template is an input,** shown in the step with its placeholders and their filled values.
    Today it hides under a collapsed "Technical" toggle (`StepRow.tsx:121-128`).
  - **Its tools, skills and LLM route show in the step with their defaults.** Today they are chosen only in the step
    editor (`frontend/src/features/processAuthoring/steps/AgentStepBehaviour.tsx:54-108`).
  - **Changing any of them in a Run is a step edit in that Run,** recorded, and the Run derives (WI-12.5).
  - **Values a person fills now become defaults later:** saving the Run as a Workflow makes a derived Workflow whose
    defaults are the values used (WI-2.4 "more and more inputs becoming fixed defaults", WI-2.6). The orchestrator
    checks whether this exists; if not, it follows.
  - The review loops test all of this ("make sure its done proper and also reviewed with the review loops").
- **O5 · Decided, A, and no dead end.** Every new revision is checked automatically; a merge with no check run is
  refused. A check that cannot run says **why** and names the owner layer of the cause, and the page offers that fix
  as the next action: a missing reasoning profile → change the check step's profile input (a Workflow edit) or the
  administrator makes the profile available; a bad input → back to the producing step, edit in review or Talk with the
  agent; a Workflow defect → "Improve this process". Acknowledging stays as the last way through, recorded, so a person
  is never stuck. Q-40's acknowledgement for other findings stays.

## Check against Johannes's intent (DMW Grilling, 2 Nov)

**Meets his intent:**
- **Raw text for every agent; expansion only inside example retrieval; one abbreviation table** (WI-4.2, WI-3.4).
- **One shared example sub-Workflow,** used for annotation (5 examples, as v1's NER) and for modelling and extraction (3, as v1's OPA) (WI-5.1, WI-5.2).
- **One skeleton, "Develop a result",** under annotation, modelling, extraction and competency questions; the guideline uses it without examples (WI-3.1, WI-2.5).
- **Annotation mode nested unchanged in Modelling mode; extraction derived from the build-out, ABox only** (WI-3.2, WI-3.3).
- **"Talk with the agent" after every review of an agent's output,** sent to the agent that made it (WI-10.4, WI-6.6).
- **Competency questions from intent during modelling, consolidated into one set,** with the current prompt's ban on new questions removed. It proposes FR-MODEL-9 wording to settle tension 14.3 (WI-8.1).
- **Reasoning, then SHACL, then questions, before every acceptance, extraction included.** It is honest that today's engine can't give a full OWL-DL closure (WI-8.2, WI-8.3).
- **Plan, assess and the process assistant move beside the main line;** five entry points remain (WI-1.9).
- **Rebuilt in DMW itself,** in ten reviewable change sets, each tried on one entry first (WI-13.2 to WI-13.4).

**Does not yet meet it, or needs his word:**
1. **Agent steps start "on request" by default, "for cost control"** (section 3.2). His rule is different: a step whose inputs are all covered runs on its own, and "more and more inputs becoming fixed defaults" (WI-2.4, WI-2.7). On-request starts should be his choice, not the skeleton's default. Added as decision 5 below.
2. **The skeleton needs a new engine feature,** E1, typed definition slots. That is an ADR he accepts (decision 1). The fallback, 1B, shares less.
3. **Six engine changes (E1 to E6) and six library changes (L1 to L6)** are a whole package of work, which the orchestrator plans. The change sets in 11.2 are the order, not a commitment to dates.
4. **Not measured:**
   - the ontology slice's recall against Haiu (WI-7.4);
   - whether 5 and 3 examples are the right counts;
   - cache savings.

   The proposal says so itself.

**Corrections it made to my review,** each checked in the code:
- extraction does record `derived_from`;
- annotation and instance-data reviews already offer "Talk with the agent";
- the modelling prompt forbids new questions (`propose-the-model-change.md:71`).

The review is corrected.

**Decided (Johannes, 2 Nov, about 19:23): all five recommendations taken** ("I take all recommendations",
`docs/sources/johannes-intent-2026-10-27-frontend.md`, section "The combined intent spec, the review and the design
proposal"):
1. **1A:** a pinned skeleton with typed slots.
2. **2A:** one project pattern module.
3. **3A:** readiness per reviewed batch plan.
4. **4A:** a seed without the six recorded runs and the four annotation sets.
5. **5A:** agent steps start on their own once their inputs are complete, unless marked "on request".

He reviews the result only once it runs: the new Workflows are built **in the RG project, side by side with the
current ones**, so he can review all of them there and change them from there. Reuse as much as possible.

**Gap found by Johannes (2 Nov, about 19:26): nothing proposes competency questions from his intent before
modelling.** Sections 5 and 8 let the modelling agent invent question candidates in the same turn as its proposal.
That is not his WI-8.1: questions come "from users intent", are handed to the modelling step, and the agent argues
which ones its proposal answers.

**Companion's correction:** nest the Competency questions Workflow in Modelling mode, without its own merge, as step 3,
right after annotation:
- **3.1 Draft questions from the intent** (agent; the existing "Draft competency questions" step);
- **3.2 Consolidate** (tool; the same step as 8);
- **3.3 Review the questions** (person), with Talk with the agent.

Step 7 then reads the reviewed questions and does not invent new ones. Step 8 updates the coverage, and step 12 merges
the questions together with the model. This makes the modelling Workflow nest two existing Workflows: Annotation mode
and Competency questions.

**Reuse ledger (asked for by Johannes, 2 Nov, about 19:29: "make sure that we don'T get new code for thigns that
already existed and were already vetted").** Every piece below has its existing owner, and acceptance matches the
diff against these rows:
- a "revise" row grows no new module;
- a new file outside the "new" rows needs the orchestrator's yes first;
- superseded code goes in the same package.

| Class | Pieces |
|---|---|
| **Reused as is** | runner and flattening (A2); batch scheduler, plan and assembly built-ins (A7); CheckEngine, reports and cache (A6); change sets, review, merge, curator rules (A9); Talk with the agent and session resume (A4); the `submit_annotations` validator and ABox term checks (A5); typed inputs, fit service and input cards (A8); `derived_from` (A3); the ontology slice (`content/ontology/slice/`) and `read_ontology_slice`; Find term candidates; Render the annotation guideline; Check trigger coverage; Match equivalent terms |
| **Revised in place** (same item IDs, new versions) | the prompts of annotate, propose, extract and draft questions (L2, L3); step definitions without `expanded` and with example inputs; Select similar examples with pool, count and table inputs (L1); `embed_units` and `vector_query` switched to the pinned HisQu/Embedding package (CO-3: "The seed tools are not yet switched to it"); the check order and extraction scopes (E3); talk on change-set review (E2); the type-fit rule (E6); batch adapter steps (E4); the five Workflows (L6); `dmwp:offersTalk` and `dmwp:DraftQuestionsWorkflow` |
| **New** | E1 typed definition slots (with an ADR); E5 shared cache prefix groups; the Consolidate competency questions tool; as definitions and types only: Check the annotations, the coverage artifact type, the embedding-only text type |

**Mechanical guard:** add `just check-one-owner` rules as ratchets:
- abbreviation expansion only in the expand tool;
- slice selection only in `content/ontology/slice/`;
- example ranking only in the embedding package's adapter;
- check ordering only in the check engine.

**Open measurements:**
- the slice's recall against Haiu, in a small comparison reviewed by historians (WI-7.4);
- the example counts;
- whether a project can replace the built-in slice with a library tool of the same type (WI-4.4).

**Decision 5, added by the companion: when an agent step starts.** Option A: on its own once its inputs are complete, unless the Workflow marks it "on request" (his WI-2.4 rule). Option B: always on request, as the proposal suggests. **Recommend A.** It is his recorded rule, and cost is still controlled by "run up to here" and by the Workflow's own marks.

## 1. Recommendation and scope

Keep five knowledge-work entry points: **Annotation mode**, **Modelling mode**, **Extraction**, **Build the annotation guideline**, and **Competency questions**. Make their common execution structure a real, pinned sub-Workflow named **Develop a result**. Specialise it through explicit definition bindings, not copied chains or an executable Workflow supplied by an agent at run time. Keep task-specific outputs and checks. [WI-1.4, WI-1.9, WI-2.5, WI-3.1–3.4]

The skeleton, in five lines:

1. Bind the raw sources, intent and exact data versions; prepare the needed context.
2. Retrieve compatible examples through one shared sub-Workflow.
3. Produce a typed proposal with the bound prompt, tools and agent session.
4. Check that exact proposal; for RDF, reason, run SHACL, then run questions.
5. Review, save or send edits and a prompt to the same agent; recheck before acceptance.

The fifth line is a loop, not a second independent generation. Merge or knowledge-data acceptance is the consuming Workflow's explicit final action. The guideline binds a deterministic producer and no example retrieval. [WI-3.6, WI-6.6, WI-8.2, WI-10.1–10.5]

**Owner/level:** library curators own compositions, prompts and defaults. Module B owns definitions, fitting, pinned composition and content review. Module C owns execution, sessions and batches. Module D owns check semantics and knowledge-data acceptance. The embedding component owns vector encoding and indexing. Johannes owns domain choices and acceptance of the proposed definition-format extension. Do not implement these responsibilities in corpus-specific prompts or a second runner.

**Scope:** a proposal only. The only file written is this file. No application, build, test, service or legacy program was run. No repository file, requirement, ADR, seed or owner-intent record was edited. The external sources in section 12 inform limited recommendations; they do not override WI.

## 2. Evidence and corrections to the review

Read the intent first, then the review, then the v1 trace. Current files were then inspected as static evidence. Paths below are relative to `C:/Users/Johannes/Documents/DMW/v2` unless they begin with `legacy/`. Historical citations are carried from the supplied v1 trace, not represented as fresh legacy runtime verification.

| Evidence ID | Finding and consequence |
|---|---|
| EV-1 | `docs/workflow-intent.md`, WI-1.1–WI-13.6, is the contract. Section 14's first and sixth tensions are resolved here by keeping expanded text out of every agent and the ontology slice. |
| EV-2 | `docs/carry-over/v1-workflow-traced.md`, S1–S11 and §2: original NER and OPA shared a pattern, not identical code. The later refactor shared recipe, context, provider loop and typed checking. Its default extraction recipe did **not** activate example retrieval. This proposal deliberately adds that retrieval to extraction. |
| EV-3 | `server/seed/library/items/workflows/extraction-extract-instance-data.json:2` already has `derived_from`, naming an exact build-out version. Review gap 2 is inaccurate about missing ancestry. The actual gap is substantive reuse, batch composition and visible ancestry; keep the existing field. |
| EV-4 | `server/seed/library/items/steps/review-the-annotations.json` and `review-the-instance-data.json` already pin **Talk with the agent** in `response.talk`. `content/process/step_responses.py:48` and `threads/preparation/talk_turns.py:1` implement its review-output contract. Review gap 4 is too broad. Change-set review and result-decision responses still have no such field (`step_responses.py:82`, `:94`). |
| EV-5 | `server/seed/library/items/prompts/propose-the-model-change.md`, How to work, item 4, explicitly forbids new questions. Its step's `allowed_item_kinds` permits `competency_question`. Fix both prompt behaviour and consolidation; the allowed kind alone does not satisfy WI-8.1. |
| EV-6 | `server/src/dmw/content/services/change_sets/instance_data.py:83` checks terms and SHACL at submission. Its `_run`, around line 150, removes competency-question checks; ordinary submission uses `consistency=False`, while publication enables consistency. Thus extraction is not wholly unchecked. It lacks the required complete, visible check sequence before acceptance. |
| EV-7 | `server/src/dmw/content/process/workflows.py:85` defines `SubWorkflowUse` with only key, pinned Workflow and role. It has no parent input bindings or definition substitutions. `flattening.py:103` flattens fixed pinned children. A genuinely parameterised skeleton cannot be supplied by seed JSON alone. |
| EV-8 | `docs/components/workflows.md`, W-15 and As built: instance-data extraction, documents existing plan/assembly built-ins and unit execution with dependencies and resume. Shared frozen cache groups and the shipped plan/review sequence are still missing. Do not rebuild the scheduler. |
| EV-9 | `docs/adr/0031-work-happens-in-threads.md`, D1–D4, puts edits and reviews in Runs. ADR-0032, D1–D12 and the 28 Oct revision, provides open semantic types over existing representations. D11 does not permit executing an arbitrary Workflow value. |
| EV-10 | `server/src/dmw/content/process/workflow_rules.py:225` still checks overlap of value kinds. ADR-0032 D7 requires every possible output type to fit. `workflows.py:165` restricts outcome references to direct steps. Shared typed composition needs those existing contracts completed, not a separate fit rule. |
| EV-11 | `server/seed/library/items/tools/embed-units.py:91` records whole-document aggregation and says the package CLI sees the first 128 tokens. That is not v1's header-plus-subentry path. Current retrieval recall, Haiu parity and provider cache savings are **not confirmed**. |

Other current anchors: `docs/components/workflows.md` W-3–W-7, W-11–W-15 and F105; `docs/components/processes.md` P-13, P-15, P-16, P-18; `docs/components/checks.md` H-01 and pipeline; `server/src/dmw/data/checks/engine.py:1`; `server/src/dmw/content/process/graph/dmw-process.ttl`.

Resolve the five old-map errors explicitly: raw agent input; five annotation versus three modelling examples; accepted-only eligibility is a v2/refactor policy rather than original NER enforcement; preserve all selected labels; trigger coverage is a read-only report in this design rather than v1's ontology rewrite. [WI-4.2, WI-5.1–5.4, WI-6.4, WI-3.6; v1 trace M1–M5]

## 3. Typed contracts and the skeleton

### 3.1 Type notation

Use `dmwp:` = `https://w3id.org/hisqu/dmw/process#`. `T[]` means `{type: T, many: true}` on a port, not a new collection class. `T?` is an optional input. All stored references name exact versions. Labels below abbreviate existing types or proposed library refinements; none is a new Python result envelope by implication. [WI-2.2–2.3; ADR-0032]

| Name used below | Representation and meaning |
|---|---|
| `Sources` | `dmwp:CorpusEntry[]`: ordered document/segment versions, corpus version and chosen segmentation. Raw text is read through `subject_text@1`; it is not a second source document. |
| `RawUnits`, `EmbeddingUnits` | `dmwp:TextUnit[]`. Distinct declared roles and provenance. The latter is derived, tool-private text; no agent input accepts it. |
| `Basis` | `dmwp:ContentVersion`, with the exact pinned closure of ontology modules, shapes, CQs, labels and compatible examples. Not an LLM route. |
| `Intent` | `xsd:string`, stored verbatim with its Run entry and selected source references. A reusable default is visible and editable. |
| `Labels`, `Guideline`, `Table` | `dmwp:LabelList`, `dmwp:Artifact`, `dmwp:Artifact`. The table uses existing `dmw-abbreviation-table/1`. New library artifact subtypes may make pickers precise. |
| `Examples` | `dmwp:RankedReference[]`, resolved by `few_shot_examples@1` to raw source plus a compatible accepted output, rationale and version references. |
| `Index` | `dmwp:DerivedData`, using the embedding index manifest, encoder revision, preprocessing, aggregation and content digests. |
| `Annotations` | `dmwp:Annotation[]` / existing `annotations` result. Quote, source version, segment and exact span; linked to label-list and Basis versions. A stored annotation-set item is `dmwp:AnnotationSet`, not the span array itself. |
| `ABox` | `dmwp:ExtractionResult` / `instance_data`: stable individual IRIs, assertions and evidence anchors. Each unit keeps its source membership. |
| `Proposal` | `dmwp:ChangeSet`, with `holds` narrowed per specialisation. A modelling proposal holds ontology-module patches, ABox few-shot items, CQ items and any reviewed companion label/shape changes needed for consistency. |
| `Report` | `dmwp:CheckReport`, naming exact inputs, candidate digest/head, engine/profile and each outcome. Never a bare success flag. |
| `Questions` | `dmwp:CompetencyQuestion[]`, referenced at exact versions. Plain-language candidates may omit executable query/expectation and remain `not_checked`. |
| `Coverage` | New library artifact subtype of `dmwp:Artifact`: question reference, intent/source evidence, proposed axiom or term, argument, actual check status, unresolved reason. It does not replace CQ items or CheckReport. |
| `Plan`, `Assembly` | Existing `dmwp:Artifact` items with `dmw-batch-plan/1` and `dmw-abox-batch/1`. Their plan/unit/digest/source contracts stay intact. |
| `Review` | Existing response parts: edited `result`, `choice: xsd:string`, `comment: xsd:string`. New review provenance links carry the producing turn and exact checked candidate; do not wrap everything in an untyped JSON object. |
| `Saved` | Exact annotation/content item version, merged content version or `dmwp:RecordedResult`, according to the destination. |

The LLM route is Run execution setup: `dmwp:LlmRoute` with `dmwp:runsWith`, not an ordinary data input. The current vocabulary already corrected this after ADR-0032. The preparation view still shows the route choice and capability requirements. [WI-11.4; `dmw-process.ttl:933`, `:992`]

### 3.2 One definition, explicit specialisations

**Develop a result** owns the phase order and the review loop. Its definition slots are `context`, `examples`, `produce`, `postprocess`, `check`, and `review`. Context/examples/postprocess may be absent only by a declared specialisation that has no such dependency. An absent slot creates no waiting card or runtime skip decision. The remaining ports must still fit. [WI-1.9, WI-2.5, WI-3.1, WI-12.1]

Definition slots are **new authoring support**, not currently accepted `/2` JSON fields. A saved specialisation pins the skeleton and each bound step/sub-Workflow version. Its prompt is pinned by its bound producer step. The existing flattener resolves this fixed tree to ordinary steps, with a fixed output type for every placement. Definition bindings cannot be supplied by Run inputs or selected by an LLM. No arbitrary function call, runtime class registry or dynamic inherited patch is introduced. E1 requires an explicit format/spec decision before implementation; Decision 1 gives the alternatives.

Data bindings remain the existing selectors, declared inputs, defaults and `from_step/part` wiring. Add parent-to-child exposed-input binding, so two uses of **Select similar examples** can bind different pools/counts in one Run. Existing `role: input` controls presentation only. New child inputs must not be mistaken for an implicit scheduler. [WI-2.2, WI-3.4, WI-11.1–11.5; EV-7]

Required inputs are Sources and Basis for entry work; Intent is additionally required for build-out and CQ authoring. Labels and Guideline are required for annotation. Extraction requires the frozen Basis and, for batch execution, a reviewed Plan. Role selectors may prefill these with exact resolved versions; missing required values keep the step waiting. `pool` is an `xsd:string` choice naming the accepted-result category, `count` an `xsd:integer` greater than zero, and preprocessing policy an exact tool/configuration pin. Count defaults are 5/3/3. Optional annotations, prior-part context and plan text default to absent, never invented content. The required producer/check/reviewer definition bindings are exact item versions at authoring time; reviewer membership is resolved by existing curator scopes, not an editable person-name string. Source selection and Intent have no invented default. [WI-2.2, WI-10.7, WI-11.1]

| Skeleton key | Kind | Inputs → outputs | Start | Existing item or change | Intent |
|---|---|---|---|---|---|
| `context` | tool, or composed tool steps | `Sources, Basis, Labels?, Guideline?, Annotations?` → bound context, `OntologySlice?`, `TermCard[]?` | automatic | Existing selectors and **Select the ontology slice**; no new context runner | WI-4.1, 7.3–7.4, 11.3, 11.6 |
| `examples` | tool sub-Workflow | `Sources, Basis, pool, Table, count` → `Examples` | automatic | Revised **Select similar examples**, section 3.4 | WI-3.1, 4.2–4.4, 5.1–5.3 |
| `produce` | agent, or tool for guideline | raw sources, typed context, `Intent?`, rendered examples → one fixed result type plus `answer: xsd:string` for an agent | on_request for agent; automatic for tool | Bound existing producer/prompt, revised below | WI-2.5, 3.6, 6.4, 7.2, 9.1, 11.2 |
| `postprocess` | tool | typed result → same candidate plus referenced supporting items | automatic | CQ consolidation for modelling/CQs; absent otherwise | WI-7.1, 8.1, 10.7 |
| `check` | tool | exact candidate, sources, Basis and check scope → `Report` | automatic | Existing check owners; E3 exposes missing result checks | WI-6.4, 8.2–8.4, 9.1 |
| `review` | person | exact candidate, Report, source view → edited result, choice, comment | automatic | Existing review views/responses, extended by E2 | WI-6.5–6.7, 9.5, 10.1–10.10 |
| `revise` | agent, attached to review | reviewer edits + request + originating turn → updated result of `produce` | on_request | **Talk with the agent**, extended to every agent-origin review path | WI-6.6, 10.4, 11.4 |

`automatic` on a person step opens a waiting step; it never supplies an answer. `on_request` on a producer is deliberate cost control, not an optional phase. A vetted batch specialisation may explicitly set that producer to `automatic`; having complete/defaulted inputs alone never changes `start`. [WI-2.4, WI-12.1; W-7]

```mermaid
flowchart LR
  C[Bind raw sources and context] --> E[Select similar examples]
  E --> P[Produce typed result]
  P --> Q[Consolidate if required]
  Q --> K[Check exact candidate]
  K --> R[Review in this Run]
  R -->|changes and request| T[Talk with the same agent]
  T --> P
  R -->|save edits| K
  R -->|approved current candidate| O[Return result and decision]
  R -->|scrap| X[Stop without acceptance]
```

This is a semantic loop, not a claim that `/2` accepts cyclic `input_bindings`. Implement it through the existing review/rerun log transition and E2. Each revision has its own output identity; checks and approvals on old output identities cannot authorise the new result. Run graphs show the revision history. [WI-10.2–10.5, WI-12.4]

### 3.3 What each use binds

| Use | Prompt / producer | Labels or data model | Output kind | Example pool | Checks | Reviewer |
|---|---|---|---|---|---|---|
| Annotation | Revised **Annotate an entry for modelling** / **Annotate the entry for modelling** | Full selected label list, guideline and matching Basis | `annotations`, stored as versioned annotation-set content | Compatible accepted annotations; default 5 | Exact raw quote/span, label validity, duplicates and configured overlap rules; annotation/content constraints | Participant editing; acceptance by the existing label/content curator authority |
| Modelling | Revised **Propose the model change** | Pinned core stack, project modules, annotations, relevant slice and conventions | `change_set`: self-contained TBox proposal plus per-entry ABox/examples and linked CQs | Compatible accepted modelling examples; default 3 | Anchors and term alignment; reasoning → SHACL → CQs on proposed union; compatibility of existing examples | Curators of all changed content kinds |
| Extraction | Revised **Extract instance data from an entry** | Frozen vetted Basis; no schema-edit tools | `instance_data` only | Compatible accepted ABox/modelling examples, ABox projection only; default 3 | Source evidence, known terms and no TBox edits; reasoning → SHACL → scoped CQs on unit and assembled vita | Knowledge-data curator; no duplicated confirmation step |
| Guideline | **Render the annotation guideline**, deterministic | Label list, ontology term cards and term-property bindings | `change_set` holding guideline artifact | None | Label references, trigger report, content checks | Guideline/label curator |
| CQs | Revised **Draft competency questions** | Relevant Basis, verbatim intent and source evidence | `change_set` holding CQ items and test examples | None by default; existing CQ items are context, not similar-example retrieval | Test-data validation, reasoning → SHACL → executable CQ expectations | CQ curator and any affected linked-content curators |

Different `result` types are statically known after binding; the caller never receives an unrestricted union. The same reviewer UI does not grant the same permissions. Linked changes remain one reviewable change set with existing curator coverage. [WI-2.2–2.5, WI-6.2–6.3, WI-7.2, WI-10.7]

### 3.4 One example sub-Workflow

Rename no task-specific duplicate into existence. Extend **Select similar examples** with exposed `pool`, `count`, `Basis`, `Sources`, `Table` and index policy inputs. Invoke it for annotation and again for modelling. Extraction uses the same definition with a different eligible-result projection. [WI-5.1–5.3]

| Key | Kind | Inputs → outputs | Start | Reuse/new | WI |
|---|---|---|---|---|---|
| `eligible` | tool | pool scope, Basis, source revisions → eligible raw `TextUnit[]` and exact example refs | automatic | Extend existing `source_scope@1`/example owner; explicit compatibility/deprecation filter | 5.3–5.4 |
| `expand` | tool | raw candidate/query units, one `Table` → `EmbeddingUnits` | automatic | **Expand abbreviations** / `expand_abbreviations`; embedding-only boundary | 4.2, 3.4 |
| `index` | tool | eligible expanded candidate units, raw identities, index parameters → `Index` | automatic, memoised | **Embed the candidate examples** / `embed_units`, revised adapter | 4.3–4.4 |
| `rank` | tool | Index, expanded query units, source exclusions, count → `Examples` | automatic | **Rank the examples by vector similarity** / `vector_query`, revised adapter | 5.1–5.2 |

The index path may consume previously expanded units through a revised explicit preprocessing contract. It must not call its package's private abbreviation table as well. Both index and query pin the same artifact table, expansion algorithm version and digest. Cache raw identities separately from expanded encoding text. Materialise raw examples through their references; never feed the expanded query or expanded example bodies to an agent. No alignment map is needed for agent quoting because agents quote raw sources. [WI-4.2–4.4]

Reuse the embedding component's header-plus-subentry support, with the user's segmentation, rather than silently preserving the current first-128-token whole-document shortcut. Compare old index manifests before reuse; matching corpus alone is insufficient. Re-encode only incompatible or changed units. Ontology-term lookup and example retrieval remain different tools. Lexical/fused ranking may help term lookup; it must not replace embedding ranking for examples. [WI-4.1, WI-4.3, WI-5.1, WI-7.4; EV-11]

Choose **5 annotation examples and 3 modelling/extraction examples** as editable defaults. This preserves the traced NER/OPA starting points and gives compact ABox extraction context. It is not a measured quality optimum. The renderer and ranker use the same count. Exclude the current sources by identity, not merely exact text; filter acceptance, permissions, Basis compatibility, current source revision and deprecation **before** ranking. Return fewer with the reason when the eligible pool is small. Do not pad with incompatible examples. [WI-5.1–5.4; v1 S5/S8]

On a Basis change, check affected examples first. Renew compatible ones explicitly; otherwise retain their history but exclude them from the new pool. Reviewed results can be promoted as versioned examples by the same curator action when authorised. A stored draft is not eligible. [WI-5.3–5.4, WI-6.3, WI-9.1]

### 3.5 Review, cache and stopping rules

Every agent-result review has a visible **Talk with the agent** action/step, attached to its actual producing turn, even after deterministic checks or consolidation. Send the staged diff and an editable prompt. Reuse that producer's output contract and permissions. If a change set contains outputs from several agents, target a selected originating agent and scope the diff; do not send it to whichever agent ran last. [WI-10.4, WI-11.4]

Continue/resume the existing session first. API routes may rebuild from the recorded exchange; show that fact. Identical context is not proof of a cache hit. Record route-reported cache use or `unknown`. A strict same-native-session guarantee across unavailable providers is **not confirmed** and must not be claimed. Keep stable instructions, Basis and guidelines before changing source text. [WI-6.6, WI-11.4; current F105 TA-4]

Accepting unchanged output makes no gratuitous agent call. Editing then saving rechecks the new candidate. Requesting agent revision submits a new candidate and reopens review. Scrapping stops. Generation correction uses the existing turn's bounded tool rounds and timeout; no added autonomous retry loop. An unresolved failure leaves a recorded candidate for explicit recovery. [WI-6.4, WI-10.2–10.5, WI-12.9]

A tool-only guideline or deterministic batch-plan review has no previous agent session. Its normal revision returns to the producing tool with edited inputs. If an agent participated in that proposal, its review also offers talk to that recorded session. Do not create a meaningless LLM call solely to manufacture a session. This reconciles general review support with WI-3.6's deterministic guideline: “same agent” is applicable wherever an agent produced the reviewed content, not an invented provenance claim.

## 4. Annotation mode

Starts from one or more source entries and the pinned label/guideline Basis. This same Workflow version is nested in build-out. It exports reviewed annotations, their saved version and the review comment, never expanded text. Annotation-only remains useful without modelling. [WI-3.3, WI-6.1–6.7]

```mermaid
flowchart LR
  S[Raw entries and pinned labels] --> E[Shared example retrieval: annotation]
  subgraph A[Develop a result: annotation]
    E --> P[Annotate raw entries]
    P --> C[Check spans and labels]
    C --> R[Review annotations]
    R -->|edits and prompt| T[Talk with annotation agent]
    T --> P
    R -->|save edits| C
  end
  R -->|approved exact candidate| M[Save versioned annotations]
  M --> O[Annotations, saved version, comment]
```

| Key | Kind | Typed inputs → outputs | Start | Reuse/new | WI |
|---|---|---|---|---|---|
| `annotation.examples` | tool composition | Sources, Basis, Table, annotation pool, 5 → Examples | automatic | **Select similar examples**, revised shared item | 3.1, 5.1–5.3 |
| `annotation.produce` | agent | raw Sources, Labels, Guideline, corpus description, Examples → Annotations | on_request | **Annotate the entry for modelling**, revised prompt; remove `expanded`, add examples and visible inputs | 4.2, 6.1, 6.4, 11.1–11.2 |
| `annotation.check` | tool | Annotations, Sources, Labels, Basis → Report | automatic | New visible step over existing annotation validators; no new validator | 6.3–6.4 |
| `annotation.review` | person | Annotations, Report, raw source/guideline view → Review, staged content Proposal | automatic | **Review the annotations**, E2 joins edits and authorised acceptance | 6.5–6.7, 10.1, 10.5, 10.7 |
| `annotation.revise` | agent | edits, request, originating annotation turn → Annotations | on_request | **Talk with the agent**, already offered; retain its session link | 6.6, 10.4, 11.4 |
| `save_annotations` | tool | approved current Proposal, Report → saved AnnotationSet version, Annotations, comment | automatic | **Merge the change** through existing content authority; E2 adapts the annotation review's proposal handoff | 6.3, 10.2–10.3 |

The content destination already used by annotation is retained. A non-curator may save a draft and ask the required curator; editing never silently grants merge authority. Do not additionally create a second “accepted annotation” store. The document page reads that annotation-set version with its source spans. [WI-6.3, WI-6.5, WI-10.7]

## 5. Modelling mode: build-out, ending in merge

The expert chooses entries and states what they need to express. Annotation is a reusable child. Context lookup uses raw entries, reviewed annotations and the pinned ontology; examples may suggest relevant terms but are never evidence for the current entries. No expanded reading reaches the slice. [WI-4.2, WI-7.1–7.4]

```mermaid
flowchart LR
  I[Selected entries and researcher intent] --> A[Annotation mode]
  A --> C[Find candidates and ontology slice]
  C --> E[Shared example retrieval: modelling]
  subgraph M[Develop a result: modelling]
    E --> P[Propose TBox, ABox and CQ coverage]
    P --> Q[Consolidate competency questions]
    Q --> K[Reason then SHACL then questions]
    K --> R[Review snippet and proposed union]
    R -->|changes and prompt| T[Talk with modelling agent]
    T --> P
    R -->|save edits| K
  end
  R -->|current approval| G[Merge the change]
  C -. requested .-> PL[Plan the modelling work]
  K -. requested .-> AS[Assess the result]
```

| Key | Kind | Typed inputs → outputs | Start | Reuse/new | WI |
|---|---|---|---|---|---|
| `intent` | person | Sources, optional saved Intent → Intent | automatic | **Describe the request**, revised wording; prefilled inputs can satisfy it explicitly | 1.2, 7.1, 8.1, 11.1 |
| `annotation` | person/tool/agent composition | Sources, Basis, Labels, Guideline → Annotations, saved version, comment | inherited child starts | Revised **Annotation mode**; exactly the standalone version | 3.1–3.3, 6.2–6.3 |
| `term_candidates` | tool | Annotations, term cards, reference vocabularies → candidate `xsd:string` | automatic | **Find term candidates**, current carrier retained | 7.3, 7.6 |
| `equivalent_terms` | tool composition | raw Sources, Basis → RankedReference[] | automatic | **Match equivalent terms**; existing dense/lexical/fuse steps | 3.4, 7.4, 10.3 |
| `model.context` | tool | raw Sources, Annotations, Basis → OntologySlice, TermCard[] | automatic | **Select the ontology slice**; remove expanded input; offer nearby-term tools | 4.2, 7.4, 11.6 |
| `model.examples` | tool composition | Sources, Basis, Table, modelling pool, 3 → Examples | automatic | Same **Select similar examples** | 3.1, 5.1–5.3 |
| `model.produce` | agent | Sources, Intent, Annotations, slice, candidates, Examples, open Questions → Proposal, Coverage | on_request | **Propose the model change**, revised prompt and declared inputs | 6.2, 7.1–7.3, 7.5–7.6, 8.1 |
| `model.postprocess` | tool composition | Proposal, candidate Questions/Coverage, existing Questions → consolidated Proposal and Coverage | automatic | New **Consolidate competency questions**, shared with CQ Workflow | 7.1, 8.1, 10.7 |
| `model.check` | tool | Proposal at exact head, Basis, source/test data, affected examples → Report | automatic | **Run the checks**, ordered existing engine plus E3 contract | 5.3, 8.2–8.4 |
| `model.review` | person | Proposal, Coverage, Report, mappings, snippet and union views → Review | automatic | **Review the change**, extended talk linkage | 10.1–10.3, 10.6–10.9 |
| `model.revise` | agent | review edits, prompt, proposal origin → new Proposal/Coverage | on_request | **Talk with the agent**, E2 extends it to change sets | 10.4, 11.4 |
| `merge` | tool | exact reviewed Proposal and current Report → merged ContentVersion | automatic | **Merge the change**; retain current authority and conflict checks | 7.2, 10.2–10.3 |

The proposal is self-contained **relative to its explicitly pinned imports**: its own TBox patches, per-entry ABox, prefixes, evidence, mappings and module dependencies are inspectable together. It does not copy imported ontologies. Keep Daniel's recorded 0.5.0/0.7.7 basis pins; extend in project namespaces. The historians' taxonomy remains a tool-readable reference for proposing new terms. [WI-1.6, WI-7.2–7.6]

Review preserves the v1 choices add, merge into an existing term, and reject, plus send-back, small edit and scrap. A term merge updates affected ABox IRIs and reports any removed assertions before rechecking. It must not accept the TBox while leaving an incompatible ABox. Provenance annotations linking statements to raw passages are separate from the first-stage “what this contains” labels. [WI-6.2, WI-10.3, WI-10.6; v1 S10]

**Optional agents:** `plan` sits beside context preparation and supplies an optional plan input only when requested; `assess` sits beside a check report and supplies advisory findings only. Neither is a blocking placeholder in the sequence or approval authority. **Talk to the process assistant** belongs beside the whole Run, through existing **Improve this process**. It proposes process change sets, never replaces domain revision. No optional agent is removed from the library solely because it leaves this main line. [WI-1.3, WI-1.9, WI-11.6, WI-12.3, WI-13.3–13.5]

## 6. Extraction: derived, batched, ABox only

Derive it from the exact vetted Modelling mode version, retaining `derived_from`. Reuse Develop a result, retrieval, context tooling, review continuation and checks. Bind an ABox-only producer and frozen Basis. Do not run new-term candidates, taxonomy alignment, TBox proposal, or CQ authoring inside a frozen extraction. Report such gaps as evidence for a later build-out. Initial contains-annotations are optional compatible context, not a mandatory duplicated annotation pass. Statement-to-source provenance is always mandatory. [WI-3.2, WI-6.2, WI-9.1–9.4]

```mermaid
flowchart TB
  S[Scope, vetted Workflow and frozen Basis] --> P[Plan batches]
  P --> R[Review and freeze plan]
  R --> B[Run plan with existing batch executor]
  subgraph U[Each unit: Develop a result, extraction]
    X[Raw entries, repeated head and earlier-result refs] --> E[Shared example retrieval]
    E --> A[Extract ABox only]
    A --> K[Reason then SHACL then questions]
    K --> H[Review unit result]
    H -->|changes and prompt| T[Talk with that unit agent]
    T --> A
    H -->|save edits| K
  end
  B --> X
  H -->|reviewed unit refs| V[Assemble complete vita]
  V --> C[Check assembled vita]
  C --> F[Review assembled vita and accept]
  F -->|revise named part| T
  F --> O[Accepted ABox and evidence]
```

| Key | Kind | Typed inputs → outputs | Start | Reuse/new | WI |
|---|---|---|---|---|---|
| `plan` | tool | source scope, Basis, exact extraction Workflow, budgets and complexity hints → Plan | automatic | New library **Plan the batches** using existing `builtin:plan_batches@1` | 9.1–9.3 |
| `review_plan` | person | Plan and its coverage/budget diagnostics → frozen reviewed Plan | automatic | New library binding of existing `review_output` artifact view | 9.2–9.3, 11.2, 12.1 |
| `run_units` | tool | reviewed Plan, vetted pins, Run route setup → unit RecordedResult[] and completion manifest | on_request | New step adapter E4 over existing batch executor, not another scheduler | 9.1–9.3, 12.7–12.9 |
| `unit.context` | tool | plan unit, raw Sources, Basis, prior checked ABox refs → raw unit context, OntologySlice | automatic | Existing unit preparation, `earlier_results@1`, slice tooling | 4.1–4.2, 7.4, 9.3–9.4 |
| `unit.examples` | tool composition | Sources, frozen Basis, compatible ABox pool, Table, 3 → Examples | automatic | Same **Select similar examples**; freeze per cache group | 3.2, 5.1–5.3, 9.1 |
| `unit.produce` | agent | raw unit, prior refs, slice, Examples, instructions → ABox | automatic in reviewed batch; on_request in pilot | **Extract instance data from the entry**, revised for grouped/partial vitae and raw input | 4.2, 9.1–9.4 |
| `unit.check` | tool | ABox, Basis, unit scope, CQ scope → Report | automatic | New visible library step, E3 extends existing instance-data/check authority | 8.2–8.4, 9.1 |
| `unit.review` | person | ABox, Report, raw passages → reviewed unit result/decision | automatic | **Review the instance data**, E2 integrates result decision where authorised | 9.1, 9.5, 10.3–10.5 |
| `unit.revise` | agent | edited ABox, prompt, unit's originating turn → updated ABox | on_request | Existing **Talk with the agent**, preserving unit origin through assembly | 10.4, 11.4 |
| `assemble` | tool | Plan and final checked/reviewed part refs → Assembly | automatic | `builtin:assemble_vita_abox@1`, existing batch assembly owner | 9.1, 9.3–9.4 |
| `check_vita` | tool | complete Assembly, Basis, actual vita graph and scoped Questions → Report | automatic | Same E3 check service on assembled scope | 8.2–8.4, 9.1 |
| `review_vita` | person | Assembly, Report, unit evidence → accept/reject/send-back, Saved result | automatic | Revised **Review the instance data** + existing acceptance authority in one view/action | 9.1, 9.5, 10.1–10.4 |

The unit review and vita review serve different artifacts only for a split/grouped vita. For one complete vita in one unit, the unit and assembled result have the same effective graph: reuse the check and one curator decision. Do not ask twice. Split units may be reviewed individually without declaring a partial vita accepted as complete. An assembly never gets accepted if a required part is absent or stale. [WI-1.9, WI-9.1, WI-10.9]

Keep the existing plan schema: original regest boundaries, repeated head references, dependency order, explicit context/output budgets, and unplannable units. No silent truncation. A changed predecessor invalidates dependent results for the new plan revision; historical results remain. Revisions of an assembly select its originating unit(s); never send all changes to the last finished unit's session. [WI-4.1, WI-9.3–9.4, WI-10.4, WI-12.4]

The orchestrating agent is a requested entry action beside this Workflow. It proposes inputs for the same planner and executor after pilot vetting, shows the plan and uses existing route permissions. It creates no private pipeline. Cached context is grouped by exact Basis, instructions, tool definitions, examples and compatible LLM route. Stable individual IRIs are retained through corrections; no cross-vita entity matching is added. [WI-9.1–9.4, WI-11.4; FR-DATA-1, 2, 8]

## 7. Build the annotation guideline

Build the guideline once per relevant label/ontology version, then reuse the accepted artifact. Fold trigger coverage into this Workflow. Raw-text coverage is the chosen v2 behaviour: the explicit current brief confines expansion to embedding. Do not replicate v1's auxiliary resolved-text scan or its automatic trigger deletion. [WI-3.5–3.6, WI-4.2, WI-6.3–6.7]

```mermaid
flowchart LR
  B[Labels, ontology and raw corpus] --> R[Render guideline]
  R --> C[Check trigger coverage and content]
  C --> H[Review guideline and misses]
  H -->|revise source inputs| R
  H -->|approved exact candidate| M[Merge guideline]
  H -. agent-origin changes only .-> T[Talk with originating agent]
  T --> R
```

| Key | Kind | Typed inputs → outputs | Start | Reuse/new | WI |
|---|---|---|---|---|---|
| `guideline.produce` | tool | Labels, ontology TermCard[], term-properties artifact → guideline Proposal | automatic | **Render the annotation guideline** / `render_annotation_guideline` | 3.6, 6.3, 6.7 |
| `coverage` | tool | raw corpus TextUnit[], term cards, term-properties artifact → Report, missed RankedReference[] | automatic | **Check trigger coverage** / `check_trigger_coverage`; folded from separate root | 3.5–3.6, 4.2 |
| `guideline.check` | tool | Proposal, Basis, coverage report → Report | automatic | **Run the checks** and existing label-reference validation | 6.3, 8.3 |
| `guideline.review` | person | guideline Proposal, Reports, source inputs → Review | automatic | **Review the change**, same review contract | 10.1–10.3, 10.7–10.9 |
| `guideline.revise` | agent, only with a recorded agent origin | edit diff, request, originating turn → revised source Proposal | on_request | **Talk with the agent**; absent for a wholly deterministic origin | 3.6, 10.4 |
| `merge` | tool | reviewed checked Proposal → saved guideline version | automatic | **Merge the change** | 3.6, 6.3, 10.2 |

Review misses as evidence, not proof a label is wrong. Change a label/trigger in a linked staged proposal, rerender against that candidate Basis, and review the resulting guideline together. Never hand-edit generated guideline text as a competing source of truth. No-op regeneration needs no new version or review. [WI-3.4–3.6, WI-10.7]

## 8. Competency questions and tension 14.3

**Recommendation:** make questions from intent during modelling; keep **Competency questions** as the separate Workflow for formalising, consolidating and maintaining that same versioned set. Both reuse **Consolidate competency questions**. This preserves the separate process required by WI-7.1/FR-MODEL-9 without postponing all questions until after modelling. Replace the current modelling prompt's prohibition. [WI-1.2, WI-8.1; EV-5]

In modelling, the producer emits question candidates and a Coverage artifact with its ontology/ABox proposal. For every relevant existing or new question it states the source intent, what the proposal adds, why that could answer the question, and the actual test result or “not checked”. An argument is not an executed check. Unanswered questions retain their IDs and reasons. [WI-8.1, WI-8.4]

**Consolidate competency questions** is a small tool sub-Workflow: read existing items and candidate refs, preserve exact-ID updates, flag possible duplicates, and stage the candidate set in the same change set. Similar wording alone never automatically merges meanings. The modelling agent or CQ agent proposes the semantic grouping; the curator decides. This tool is reused, not another independent CQ database. [WI-3.4, WI-8.1, WI-10.7]

```mermaid
flowchart LR
  I[Researcher intent and source evidence] --> D[Draft or formalise questions]
  O[Open questions from modelling] --> D
  subgraph Q[Develop a result: competency questions]
    D --> C[Shared CQ consolidation]
    C --> K[Reason then SHACL then executable questions]
    K --> R[Review questions and expected answers]
    R -->|changes and prompt| T[Talk with CQ agent]
    T --> D
    R -->|save edits| K
  end
  R -->|approved current candidate| M[Merge question set]
  M --> B[Open questions available to modelling]
```

| Key | Kind | Typed inputs → outputs | Start | Reuse/new | WI |
|---|---|---|---|---|---|
| `intent` | person | source references, saved Intent? → Intent | automatic | **Describe the request**, allow exact prior intent as a prefilled value | 1.2, 8.1, 11.1 |
| `questions.produce` | agent | Intent, Sources/Annotations?, Basis, open Questions, Coverage? → CQ/test-data Proposal | on_request | **Draft competency questions**, revised prompt: no fixed quota, no invented expected facts | 7.1, 8.1, 8.4 |
| `questions.postprocess.collect` | tool | proposed candidate refs, existing Questions → deduplication candidates and complete linked set | automatic | New step over existing CQ item reads; shared consolidation sub-Workflow | 3.4, 8.1 |
| `questions.postprocess.stage` | tool | proposed resolutions, candidate set, exact Proposal head → consolidated Proposal/Coverage | automatic | New typed adapter over existing change-set edits; not an automatic semantic merger | 8.1, 10.7 |
| `questions.check` | tool | Proposal, Basis, test examples, expected results → Report | automatic | **Run the checks** | 8.2–8.4 |
| `questions.review` | person | Questions, source intent, test data, Coverage, Report → Review | automatic | **Review the change**, E2 talk support | 8.1, 10.1–10.5 |
| `questions.revise` | agent | review diff, prompt, CQ producing turn → updated Proposal | on_request | **Talk with the agent** | 10.4, 11.4 |
| `merge` | tool | exact approved checked Proposal → saved Questions / ContentVersion | automatic | **Merge the change** | 8.1, 10.2 |

A new natural-language question may remain `not_checked` while it lacks a query or trustworthy expected result. Do not fabricate an executable test merely to turn it green. Formalised questions keep their source evidence, independent expected answers and test-data scope. Existing questions' queries/expectations must not be weakened to fit a proposal. Missing ontology support remains an open question. [WI-8.1; FR-MODEL-3–4]

Proposed replacement text for FR-MODEL-9's conflicting sentence: “Competency-question candidates arise from researcher intent during build-out. A reusable consolidation process feeds the same versioned project question set; the separate competency-question Workflow formalises and maintains it.” This file proposes the wording; it does not amend the approved requirements. Tension 14.3 is a recommended reconciliation, not silently claimed acceptance.

## 9. Checks and acceptance

Use one check contract, supplied by its existing owner. The ordered phases below are visible inside each RDF check step, with the input graph and result of each phase. They need not be separate independently scheduled Workflows. [WI-8.2–8.4; FR-DATA-7]

1. Validate syntax, typed output and raw evidence anchors. Reject forbidden extraction TBox declarations before semantic checking.
2. Build the candidate graph from exact imported Basis plus proposed TBox/ABox or actual extraction graph. Check affected example compatibility when the Basis changes.
3. Run reasoning for the configured, supported OWL profile. Record the closure and consistency/unsatisfiable-class findings. Logical inconsistency blocks acceptance and merge.
4. Run SHACL on that closure. A blocking violation needs a corrected proposal or an explicitly reviewed shape revision, then new checks. Extraction cannot revise its frozen shapes in place.
5. Run scoped executable competency questions on that closure and their declared data. Show `pass`, `fail`, `cannot_run`, or `not_checked` distinctly. Save the full report with input identity.

E3 also changes the existing submission path: retain its early syntax/term/evidence refusal, but make semantic validation use this ordered pipeline. Do not leave a hidden SHACL-only pass before reasoning and call the later visible ordering sufficient. Reuse an identical cached report when the explicit check step asks for the same candidate and scope; do not pay for the same validation twice. [WI-8.2–8.3]

Questions with fixed expected rows over their own test examples must not be evaluated against arbitrary unit data as if every unit should contain those rows. Keep two explicit scopes: regression questions over their pinned fixtures plus the candidate ontology, and questions declared applicable to the actual unit/vita. Both say what graph was queried. A schema-regression pass is not proof that a particular extraction is complete. [WI-8.1–8.4, WI-9.1]

Known limitation: the embedded engine documents incomplete OWL RL inconsistency coverage and no full DL classification (`docs/components/checks.md:118`, `:138`, `:489`; `data/checks/consistency.py:178`). This is not solved by reordering cards. A Run requiring a stronger profile must wait for a capable existing-engine adapter, or explicitly use a supported profile whose limits are shown. An unavailable required check is not a pass. Do not promise a full OWL-DL deductive hull from today's embedded engine. E3 owns the capability contract and required adapter work; exact delivery is **not confirmed**.

Open unanswered CQs may be saved and merged as open work under the existing review policy. Logical inconsistency and blocking SHACL findings cannot be waived by a CQ “not checked” label. Nonblocking CQ findings and acknowledged gaps remain visible; never require every research question to be solved before one sound ontology increment can merge. [WI-8.1–8.3, WI-10.3]

Acceptance checks the exact candidate digest/head, Basis, report and reviewer authority. Editing, tool regeneration, term remapping, parent changes or assembly changes makes the prior approval/check inapplicable to the new candidate. This is enforced at acceptance/merge, not only by the sequence or its displayed `outcome_conditions`. [WI-6.3, WI-8.3, WI-10.2–10.7, WI-12.4]

Merge ends build-out. Ontology release is a separate existing Workflow that checks a frozen version and produces release artifacts. Do not turn every entry's merge into an ontology release. Preserve example/label/guideline compatibility when preparing that release. [WI-5.3, WI-8.5]

## 10. Required changes, by owner

### 10.1 Already supported: reuse these contracts

| ID | Capability and evidence | Use |
|---|---|---|
| A1 | Generic agent/tool/human definitions; pinned prompts, selectors, contracts, role bindings; W-3–W-7 | Task-specific producers remain configurations. |
| A2 | Fixed nested Workflows, exports, deterministic flattening and role presentation; P-13 | Keep the single runner and nested graph groups. |
| A3 | Exact `derived_from` and `prov:wasDerivedFrom`; P-16/P-18 and actual extraction JSON | Keep history and explicit repins. No dynamic parent updates. |
| A4 | `review_output` talk attachment, native resume/rebuild and per-unit session identity; F105, EV-4 | Extend this path rather than add a “regenerate” service. |
| A5 | Annotation anchoring, ABox-only terms checks and submission SHACL; EV-6 | Expose/reuse them in reports. Do not replace them with prompt-only checks. |
| A6 | CheckEngine, CheckRequest, CheckReport, ordered embedded checks and result cache | Extend supported inputs/scopes and capability reporting; reuse hashing and storage. |
| A7 | Plan/assembly built-ins, unit dependencies, selection anchoring and completed-call resume; W-15 | Reuse scheduler and provenance identities. |
| A8 | Typed declarations, hierarchy, fitting service, preparation/input forms, run overrides, outcome conditions | Complete their use; no new type system or form generator. |
| A9 | Edit an item / Improve this process, change sets, curator review and Merge the change; ADR-0031 | Rebuild library content through DMW. |

“Supported” here means documented and/or statically present, not that a live deployment was exercised. Exact historical seed pins and their availability in a running installation are **not confirmed** by this read-only task.

### 10.2 Six engine capability changes needed

The count is **6**, E1–E6. These are bounded capabilities to implement or complete, not a prediction of six commits. Item scripts and UI work are listed separately so the engine count is not inflated or hidden.

| ID | Needed capability | Owner, existing contract and reason | Observable acceptance case |
|---|---|---|---|
| E1 | Static skeleton specialisation and parent-to-child input binding | B definitions/flattening, C consumes plan. Extend fixed composition, with a reviewed definition-format amendment. Pin skeleton plus definition-slot assignments; fit all exposed data ports. No runtime execution of a Workflow-valued input. [WI-3.1–3.4, 2.2–2.6] | One skeleton version is used by annotation and modelling with different producer/check/review pins and counts. Changing the skeleton creates a new version; old Runs retain their plans. |
| E2 | One review transition contract with provenance-aware talk and final decision | C review/talk orchestration; B content review and D result authority keep their decisions. Extend `review_change_set` and `decide_results`, carry producing turn through check/consolidation/assembly, save staged edits and recheck before final action. Do not add another storage owner. [WI-6.6, 10.2–10.7] | A curator edits a change set or ABox, sends the diff to its producer, sees revised checks, and accepts only that revision. Extraction needs one person decision for one complete result. |
| E3 | Ordered, profile-aware checks for extraction candidates and assemblies, enforced at acceptance | D CheckEngine; B constructs exact requests. Reuse submission checks; add consistency and applicable CQs before acceptance, distinguish fixture/data scopes, expose engine limits and required capability. Complete or connect reasoning support for the chosen profile. [WI-8.2–8.4, 9.1] | A logically inconsistent unit and a cross-part inconsistent assembly are blocked before acceptance. Missing required reasoning reports cannot-run, never pass. Human-edited candidates use the same gate. |
| E4 | Batch operations callable and observable as ordinary Workflow tool steps | C batch owner, existing built-in adapter boundary. Review/freeze plan, start/reuse its batch, collect unit outputs and expose assembly completion as steps. Keep existing identities/resume and invalidate dependencies when a reviewed part changes. [WI-9.1–9.3, 12.7–12.9] | One-entry and split-vita runs show plan → children → assembly → review. Resume does not repeat a completed paid call. Partial assembly cannot be accepted as complete. |
| E5 | Frozen shared prefix groups across compatible extraction units | C preparation/connector. Reuse render/cache/session machinery. Freeze example-set, tool-definition and stable-input digests per group; record actual provider cache evidence or unknown. This is distinct from keeping one unit's session. [WI-9.1, 11.4] | Compatible units receive identical stable prefix bytes; changed Basis/examples create a new group. Raw source and dynamic evidence remain distinct. |
| E6 | Complete one typed fit rule and nested outcome validation | B declarations/fitting and Workflow validation. Replace kind-overlap checks with ADR-0032 D7; resolve nested exports/outcomes in the existing flattener. Support the skeleton's concrete typed contracts and decline unsafe unions. [WI-2.2–2.3, 12.3–12.5] | Annotation output cannot feed an ABox-only input. Every possible output must fit. An outer Workflow can require the current nested check and final review outcome. |

### 10.3 Tool and library changes; not new engine mechanisms

| ID | Change | Owner and reuse |
|---|---|---|
| L1 | One table and explicit preprocessing for candidates/query; compatible pool/count inputs; source-identity exclusion; segment-aware vectors | Retrieval library tools plus embedding component. Revise `expand_abbreviations`, `embed_units`, `vector_query` adapters and existing selectors. No second embedding package or private table. [WI-3.4, 4.1–4.4, 5.1–5.3] |
| L2 | Raw-only prompts; complete visible context declarations; annotation/modelling/ABox example projections | Library steps/prompts. Keep output validators; pin revised items. [WI-4.2, 5.2, 6.4, 11.1–11.2] |
| L3 | CQ Coverage artifact and shared consolidation steps; new-question prohibition removed | Existing CQ/content owner, not a new CQ service or database. [WI-8.1, 10.7] |
| L4 | Explicit annotation-check and extraction-check steps, plan/assembly adapter steps, combined result review | Thin library definitions over E2–E4 and existing validators. [WI-6.4, 8.2–8.4, 9.3] |
| L5 | Trigger coverage inside guideline, raw corpus only; source edits rerender | Existing guideline/trigger tools. No automatic ontology rewrite. [WI-3.5–3.6, 4.2] |
| L6 | Five root compositions, shared skeleton and explicit derivation pins; retire superseded active entry points | Library curators through change sets. Preserve all historical versions. [WI-1.9, 3.1–3.5, 13.1] |

**Views to complete, not extra execution engines:** expose every filled input and rendered prompt before/after running, including selector-derived corpus description, labels, guideline, route and examples. Use the existing preparation service. Show an instance graph beside the Run, nested groups, revision/talk edges, per-document progress and source-to-result links. Distinguish person/tool/agent with the existing axes and plain labels. Show ancestry/reverse derivations and base/project/sub-Workflow grouping. The current presence of graph/input components is not evidence all these journeys work. [WI-10.6, WI-10.10, WI-11.1–11.3, WI-12.1–12.9, WI-13.5–13.6]

### 10.4 Vocabulary changes, separately

1. **Reuse:** `dmwp:Workflow`, `StepDefinition`, `WorkflowStep`, `usesDefinition`, `Parameter`, `TypeAlternative`, `exports`, `valueType`, `holds`, `schema:multipleValues`, `schema:valueRequired`, `prov:wasDerivedFrom`, `prov:used` and existing session/route terms. Do not invent NER/OPA engine kinds or collection classes. [WI-2.3–2.5, 13.2; ADR-0032; `dmw-process.ttl:219`, `:588`, `:600`, `:1198`, `:1320`]
2. **New core composition vocabulary for E1:** represent a static definition slot, its permitted StepDefinition/Workflow class, and the exact bound definition at a placement. Candidate names `DefinitionSlot` and `bindsDefinition` require the core vocabulary owner's naming review. They describe executable definitions, not ordinary runtime data ports. Existing `usesDefinition` remains the resolved pin. Add corresponding shapes and lossless graph projection with the implementation. [WI-3.1, 11.3, 13.2]
3. **Extend existing review graph semantics for E2:** allow `offersTalk` on all appropriate review responses, with originating activity and reviewed candidate provenance. Use PROV relations for use/derivation; only add a DMW property if the existing graph cannot distinguish the required link. Do not create a second “feedback” step kind. [WI-10.4, 13.2; `dmw-process.ttl:1638`, `:1680`]
4. **Library artifact subtypes:** question Coverage, batch Plan/Assembly, abbreviation table, guideline, and embedding-only text semantics where needed. Prefer subclasses of existing Artifact/TextUnit bases with schemas. Counts remain port cardinality. No new runtime representation is required merely for a more precise picker label. [WI-2.2–2.3, 8.1, 9.3]
5. **Check provenance:** reuse CheckReport and existing outcome statuses. Record profile, graph scope and candidate identity through existing report metadata; extend its contract and graph together where missing. A closure/fixture distinction must be queryable, not a caption alone. [WI-8.2–8.4, 13.2]
6. **CQ Workflow definition:** broaden `dmwp:DraftQuestionsWorkflow`'s current definition, which specifically mentions a fork at reviewed annotations, to cover recorded intent and modelling question candidates too. Keep the IRI and purpose; apply the project's version policy for changed semantics. [WI-8.1, 13.2; `dmw-process.ttl:480`]

These are proposed vocabulary edits only. No vocabulary release or new store format is authorised by this report itself.

## 11. Library reduction and rebuilding in DMW

### 11.1 What remains and what goes

**Five knowledge-work entry points:** Annotation mode; Modelling mode; Extraction; Build the annotation guideline; Competency questions (rename/update **Draft competency questions**, retaining its identity and history).

**Shared parts:** Develop a result; Select similar examples; Consolidate competency questions; existing Match equivalent terms. Annotation mode is both an entry point and a nested reusable Workflow. Static specialisations are displayed under their parent/use, not as extra unrelated recommended Workflows. [WI-1.9, WI-3.1–3.4, WI-13.6]

Retire **Prepare the entry** as a general agent-input process. Move its **Expand abbreviations** step under example retrieval. Retire the standalone **Check trigger coverage** and **Correct knowledge data** entry points: their work is in guideline construction and extraction review. Remove `plan`, `assess` and `assistant` placements from modelling's main sequence. Fold a duplicate extraction entry point if an installation still has one; only one is present in the inspected seed, so a second current item is **not confirmed**. [WI-1.9, WI-3.5, WI-4.2]

Keep **Accept the knowledge data** for imported/legacy results that have no originating decision path, but remove it as a second user decision for results already reviewed and accepted in the new extraction. Keep **Improve this process**, **Edit an item**, import, release, memory and shape-authoring Workflows in their existing areas. “Few Workflows” here reduces knowledge-work duplication; it does not delete unrelated product capabilities. Retired versions and Runs remain readable and reproducible. [WI-1.3, WI-3.4, WI-10.3, WI-12.3, WI-13.1–13.6]

### 11.2 Ordered, reviewable change sets

Each row is a proposed DMW change set, authored in a Run with **Edit an item** or **Improve this process**, inspected as a diff/graph and merged through its own review. A code prerequisite is implemented by its owning module through the project's development process, then its library/vocabulary content is proposed in DMW. An agent editing Workflow data cannot manufacture an unsupported engine feature. [WI-13.2–13.5]

| Order | Content change set | Preconditions and review | Small trial |
|---|---|---|---|
| CS-1 | **Develop a result** skeleton, typed ports and one annotation binding | Decision 1 and E1/E6; review phase order, concrete pins, exports and feedback attachment before further roots | One fictional/raw entry; verify that bindings resolve and the old Workflow stays unchanged |
| CS-2 | Shared example retrieval, one abbreviation table, declared pool/count and index identity | L1; preview the raw/expanded boundary and eligible sources. Existing compatible corpus vectors are retained | One query, five annotation/three modelling slots; observe exclusion of subject and deprecated example |
| CS-3 | Annotation mode wired to skeleton; raw-only prompt, check, review/save, talk | E2 annotation path, L2/L4; review full input cards and exact spans | One entry; edit one span, talk to its producer, recheck and save a version |
| CS-4 | Modelling binding: raw slice, intent input, examples and TBox/ABox proposal; optional agents moved beside it | Existing term tools and CS-3; proposed new ports remain visible | One selected entry for mechanics; two or more real entries for term-generalisation evidence |
| CS-5 | CQ consolidation, Coverage artifact, revised modelling/CQ prompts and linked question set | Proposed FR-MODEL-9 wording reviewed; retain open-question status and independent expectations | One entry/intent creates an unanswered question; existing question is linked without duplicate |
| CS-6 | Ordered check/review/merge tail for modelling and CQs | E2/E3; inspect closure scope, current candidate/head, provenance and curator coverage | One proposal, one manual edit, one send-back, then merge; deliberately invalid candidate remains blocked |
| CS-7 | Guideline Workflow with trigger coverage and deterministic regeneration | L5; inspect misses, proposed source edits and generated artifact together | One label/example for mechanics; full corpus coverage remains a separate check, not proved by one entry |
| CS-8 | Extraction derivation and ABox-only unit specialisation | Exact vetted build-out/Basis pins, E2/E3; remove expanded input and duplicate accept card | One complete vita; attempt forbidden schema term; revise in the same unit session |
| CS-9 | Extraction plan/review/run/assembly composition and frozen cache groups | E4/E5; review plan, budgets, route, fixed prefix and completeness gate | One vita first, then a grouped unit and a split vita; one-entry success does not prove batching |
| CS-10 | Root grouping, superseded-item retirement and selected seed cleanup | Confirm working replacements and Decision 4. Repin project bindings explicitly; do not alter old Runs | Open old and new Runs; follow ancestry and document attachments |

Pilot checks are behavioural acceptance proposals, **not run** here. Start with one entry wherever indicated. Only expand to grouped/split extraction after the same unit Workflow is vetted. Record counts, actual tokens, cache readings, check times and completed-unit identities. Set budgets from those measured trials; no throughput or cost estimate is supported by this design-only investigation. [WI-9.2, WI-11.4, WI-12.9]

## 12. Field practice used, and its limits

- **ODK/OBO releases:** OBO's [Ontology Development Guidelines](https://obofoundry.org/docs/DevelopmentGuidelines.html) separate edit and release files and recommend merged imports in the release. The [ODK project schema](https://github.com/INCATools/ontology-development-kit/blob/master/docs/project-schema.md) exposes components, pattern ontology support and release/import configuration. This supports an explicit release process after checked authoring. It does not mandate a release after each regest, a second runner, or copying ODK's deployment technology. [WI-8.5]
- **Patterns:** ODK's configurable pattern ontology/components provide evidence that pattern content can have a distinct maintained home. They do not establish that every pattern needs its own graph. Recommend one project pattern module initially, with separate namespaces/imports only where reuse or ownership justifies them; Decision 2 remains Johannes's domain organisation choice. [WI-7.5]
- **CQs:** Wiśniewski et al., [Competency Questions and SPARQL-OWL Queries Dataset and Analysis](https://arxiv.org/abs/1811.09529), finds that natural-language question patterns and query signatures are not one-to-one. This supports keeping intent, formalisation and executed result distinct. Automatic equivalence from similar wording is not justified. It is supporting evidence, not a substitute for the historian's meaning. [WI-1.2, WI-8.1]

No claim is made that an XD, OBO or ODK method has been benchmarked on RG. Ontology-slice recall versus Haiu and the retrieval ranking/count trade-off need a small historian-reviewed comparison after the Workflow is runnable. They are **not confirmed**. This proposal chooses reversible defaults rather than opening an unrelated research programme.

## 13. Open decisions for Johannes

These are the remaining project choices. The raw-text boundary, reasoning order, ABox-only extraction, shared example retrieval, same-agent revision and final modelling merge are already fixed by intent and are not re-asked.

1. **How should the shared skeleton be stored?** Option A: a pinned skeleton with typed definition slots, exact definition bindings and parent input bindings; DMW resolves those to the existing runner's fixed steps. Option B: complete separate derived Workflow sequences sharing only leaf definitions and common fixed children. **Recommend A.** It makes the shared skeleton an actual visible dependency, so annotation and modelling cannot drift by copied orchestration. B is closer to today's P-16 representation but leaves more repeated structure. A needs a narrowly scoped definition-format/ADR extension owned by module B and accepted by Johannes; it does not enable dynamic execution of Workflow values. This blocks CS-1 implementation, not review of this proposal. [WI-3.1–3.4; ADR-0032 D11; EV-7]

2. **How should ontology design patterns be grouped?** Option A: one project pattern module and namespace, with named pattern resources inside it. Option B: a module/namespace per independently reused pattern family. **Recommend A initially**, splitting a family when it has an independent import/release or curator need. Both keep patterns apart from historians' domain terms. Evidence from ODK supports separation but does not decide this project's boundary. [WI-7.5; tension 14.4]

3. **What declares a data-model/Workflow pair ready for large extraction?** Option A: each reviewed batch plan pins a released Basis, a vetted extraction Workflow and pilot evidence, without a project-wide “complete” flag. Option B: additionally require a curator-controlled project readiness state. **Recommend A.** Readiness then belongs to the exact versions and corpus scope being run; continued build-out on newer versions does not invalidate an older vetted extraction. The required pilot vetting is not optional in either choice. This is the still-open readiness question in W-13. [WI-3.2, WI-9.1–9.2]

4. **Which demonstration annotation sets should remain in the seed?** Option A: remove old recorded Runs and all four historical annotation sets from active seed content; keep only explicitly audited starter examples. Option B: remove old Runs but retain individually named, compatible annotation sets as labelled starter material after historian audit. **Recommend A**, unless Johannes identifies useful sets for B. WI-6.8 already rules out old failed Runs; the open choice is which annotation/example content is genuinely wanted, not whether to keep failed history as a demonstration. Apply this to future seed content, not to deleting users' existing Run history. The review's six Runs/four sets inventory is not a fresh deployed inventory. [WI-1.8, WI-5.4, WI-6.8; tension 14.5]

## 14. Traceability, remaining risks and verification record

| Contract area | Design home |
|---|---|
| WI-1.1–1.9 | Five roots, full ontology plus ABox, corpus-neutral roles, no forced path; sections 1, 5–6, 11 |
| WI-2.1–2.7 | Versioned definitions versus Runs, typed ports, three visible execution kinds, explicit derivation, graduated defaults; sections 3, 10 |
| WI-3.1–3.6 | Shared skeleton, nested annotation, derived extraction, one retrieval process and deterministic guideline; sections 3–8, 11 |
| WI-4.1–4.4 | User segmentation, raw agents, one abbreviation source, reusable corpus index; sections 3.4, 5–7 |
| WI-5.1–5.4 | Embedding retrieval, compatible accepted pools, counts and promotion; section 3.4 |
| WI-6.1–6.8 | Annotation types, spans, versioned saving, guideline view, feedback and seed decision; sections 3.3–3.5, 4, 13 |
| WI-7.1–7.6 | Intent/source selection, TBox+ABox, pinned core/project namespaces, slice and reference roles; section 5 |
| WI-8.1–8.5 | Intent-derived CQs, consolidation, ordered checks, profile limits and separate releases; sections 8–9, 12 |
| WI-9.1–9.5 | Frozen ABox-only extraction, batch planning, cache, stable IRIs, unit/vita review; section 6 |
| WI-10.1–10.10 | Review as current Run step, staged edits, talk, authority, snippet/union/source views; sections 3.5, 4–9 |
| WI-11.1–11.6 | Declared inputs, visible frozen prompt/context, route/session, parameterised tools and lookup skills; sections 3, 10 |
| WI-12.1–12.9 | Explicit starts, compatible deviations, immutable fork history, nested/sub-Run graph and document progress; sections 3, 6, 10–11 |
| WI-13.1–13.6 | Reviewed library changes through DMW, vocabulary changes with runtime, origin/use grouping; sections 10–11 |

Inherited risks: E1 is absent today; review attachment is incomplete; current extraction submission omits consistency/CQs; type fitting is not uniformly enforced; reasoning profile coverage is limited; retrieval/Haiu recall is unmeasured. Proposed risks: static specialisation adds definition-format complexity, so keep it confined to typed pinned slots and existing flattening; assembly-to-origin revision must never target the wrong session. No implementation correctness is claimed.

Investigation trail: H1 “no extraction ancestry” → read actual extraction JSON → rejected, EV-3. H2 “no annotation/extraction talk” → read pinned-review declarations and talk contract → rejected in that broad form, EV-4. H3 “extraction has no validation” → read InstanceDataService and human output checks → narrowed to missing pre-acceptance consistency/CQs, EV-6. H4 “existing nested format can bind a generic skeleton” → read SubWorkflowUse and flattener → rejected, EV-7. H5 “allowing CQ output means modelling generates CQs” → read prompt and output contract → rejected, EV-5. Some discovery searches used nonexistent guessed directories or Windows path wildcards and returned errors; subsequent reads used discovered exact files. These were read-only search errors, not application failures or test results.

Evidence from this turn: read-only `Get-Content`/`rg` outputs, including command chunk `315b05` (initial intent read, exit 0). Current file evidence is identified above by path and section/line. No build/test/gate command was issued. No live Run, saved seed-pin blob resolution, deployment, throughput, recall or cache-hit claim was tested. Repository commit identity and tree cleanliness were not assessed; this is a working-file design review. The deliverable's final readback check is reported in chat with its command result.

Would build this way again: **yes**, with one statically bound skeleton, one retrieval owner and the existing check/review/runner owners. If module B cannot express E1 without a general runtime language, choose Decision 1B as an explicit interim compromise rather than disguise duplicated chains as shared composition. Resource use here was bounded static reading, short source lookups and one proposal artifact; there is no measured application-run cost to report.
