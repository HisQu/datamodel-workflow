# DMW interface foundation: how the platform is used

Draft for review, 2026-10-03. No mockup is built until we agree on this document.

**What this is:** every user story, interaction and piece of information the interface has to carry, and how each should be shown and used. The mockup later implements this document.

**Scope:** the platform serves any document corpus and datamodel (plan G6). RG appears only as the example; every screen and story is meant generically.

**Each decision is marked:**
- **F (forced):** follows from an agreed source, which is cited.
- **D (derived):** a design choice, with its reason.
- **Q (question):** something only you can decide. There are only two.

**Sources:**
- `refactor_plan.md`: §0 purpose, success scenario and review rubric; §3 platform model, contracts, sources, pipelines; §4 modes, release, provenance; §9 threads and the authorized WP9a layout
- `Contracts.md`: §1 the central rule, §5 steps, §6 pipeline, §7 orchestration, §8 API map and roles
- workpackage acceptance criteria WP1–31
- the existing frontend: its components and its UI texts (`en/common.json`)
- the decisions in [Workflow-System-Design.md](Workflow-System-Design.md)
- comparable tools (section 11)

---

## 1. The platform in one page

**Purpose (plan §0):** researchers develop a datamodel alongside a source corpus, configure workflows for their research questions, and use the reviewed model to extract information. It runs as a loop:
- **Mode A (design with the sources):** request and source reading → proposed CQs → candidate concepts, relationships, shapes and example data → checks → historian correction → revised design.
- **Mode B (extract with the reviewed model):** apply a fixed release to more sources, inspect results and evidence, and send unresolved cases back to Mode A without changing earlier accepted work.

**Observable success (plan §0):**
1. Start from two source records and an ordinary question, with no prepared CQs.
2. Read the whole conversation.
3. Correct an interpretation.
4. Inspect the resulting question, model, shape and example revisions.
5. Accept the reviewed work.
6. Approve a tested extraction release and apply it to another record.
7. Return a source-grounded exception to design, without changing earlier accepted work.

**The review rubric (plan §0).** Every review screen must let the reviewer answer:
1. Can I trace each assertion to the exact source passage?
2. Can I tell explicit evidence from interpretation?
3. Do I see ambiguity or missing evidence, without invented certainty?
4. Does the result answer the intended question?

The correction and its reason are recorded.

**Separate authorities (plan §0, F):** technical conformance, historical judgment, draft acceptance, catalogue promotion and extraction release are **distinct actions**. The interface must never merge two of them into one button. Likewise, an AI review is an assessment, never an approval (plan §3.7).

---

## 2. Who uses it

**Roles (Contracts §8, F):** reader, researcher, reviewer, curator, admin. Explicit task permissions cover corpus read and edit, running workflows, reviewing, accepting and publishing. The interface shows an action only to someone allowed to take it. Anyone else sees why it's unavailable.

**Jobs (D).** One person can do several of these. You, Johannes, represent both operator and historian (plan §0).

| Job | What they do | What they need from the interface |
|---|---|---|
| **Domain expert**, e.g. a historian (reviewer, researcher) | reads documents, judges interpretations, corrects, accepts | the source always visible; plain language; the one decision that's due; technical detail only on request. Some are non-technical and older (plan G8) |
| **Modeller** (researcher, curator) | shapes the datamodel: CQs, terms, shapes; merge review and publication | diffs against the current release, contract checks, links from data to terms |
| **Workflow designer** (researcher) | composes pipelines, prompts, examples, tools and review points; tests | the connected overview, a text-first prompt editor, exact previews, safe versioning |
| **Corpus curator** (curator) | imports, corrects sources, maps structured data | revisions, conflicts, who uses which revision |
| **Release manager** (curator who may publish) | release candidates, pilots, batches, exports | evidence, CQ outcomes, batch progress, exceptions |
| **Admin** | project settings, members, policies | auditable settings, roles |

---

## 3. The design direction already in the app

The existing frontend is the baseline (plan §0 and §9.4, Contracts §8: Patrick's merged work). "Existing dialogs are references for minimum functionality on the new inline surfaces" (plan, header).

### 3.1 Patterns to keep

| Pattern | Where it is today | What it teaches |
|---|---|---|
| A top bar with view segments, branch, language, theme and profile | every page | fixed, predictable global navigation |
| A drawer for record navigation and process actions: random, previous/next, ID search, short-ID format, filter, annotation batches, export | Regest | moving through records is one gesture; process actions sit next to the record list |
| A record page in fixed order: source revisions → full text → annotations → ontology → CQs, with the record's threads at the right | Regest | records are always laid out the same way |
| Split view: record left, ontology right, resizable | Split | side by side is a first-class way of working |
| Ontology viewer: source/version, structured/raw, entity-type tabs, hierarchy plus entity details (labels, definitions, parents, children, domain, range, incoming and outgoing relations), resizable | Ontology | **the** way to show a term |
| Annotation review **on the text**: select text to add an annotation, pick the label, edit and delete; per-section entity tables; a notice for entities that can't be placed; Accept / Reject (confirmed) / Retry | NER review dialog | review means working on the source, not on a list |
| Model review as a **diff against an ontology version**: a legend (new, changed, existing), summary counts, TBox and ABox, an explanation, prompts behind a "Debugging" disclosure, entity-matching decisions; Accept / Reject / Retry / Merge | ontology review dialog | changes are always shown against what exists; technical detail is opt-in |
| TBox and ABox side by side, resizable, with "modelling decisions and reasoning" on request | Ontology field | reasoning is available but folded |
| A **semver dialog**: current version → next version; change type patch / minor / major, each with its meaning; markdown change notes | VersionBump | versioning is an explicit, explained decision |
| Guidelines generated from the ontology, read-only, with a version picker and "latest changes" | Annotations → Guidelines | guidelines follow the release |
| The labellist editor: choose the ontology classes that are annotation labels | Labellist | **the link from label to class already exists** |
| Source revisions: view a revision, revision details, edit sections with a reason, preview, save; "existing results" when the source changed | Sources | corrections are revisions with reasons |
| Threads (WP9a, authorized): linked records left, conversation in the middle, thread list right; status badges with icons | Threads | the agreed work layout |
| Visual language: cards with the heading left and actions right; one primary (filled) action; secondary details behind disclosures; chips for types; icon status badges | everywhere | keep exactly this |

### 3.2 Weaknesses to fix, not copy

- Help text under almost every heading repeats what the heading says ("Model results appear in linked threads").
- Review happens in **modal dialogs** that hide the source, the ontology and the conversation. The plan replaces them with inline surfaces.
- The thread list uses large cards that repeat the date and record.
- The Pipelines overview draws the steps in one line, and the step editor is a long form.
- "Generate in thread" is a separate button per section (annotation, ontology). That's task-specific, which Contracts §1 forbids.

---

## 4. The objects and how they link

"Anything linked under the hood is one click away" (D, your requirement). Each link below is a click target wherever the object appears.

### 4.1 Objects

| Object | Identity people see | Exact identity | Opens as |
|---|---|---|---|
| Corpus | name | corpus id | Sources list |
| Record (document) | `regest-1`, `@1/14` | document id | record view (Regest) |
| Source revision | v3 | revision hash | record at that revision |
| Segment | header, subentry 2 | `SegmentRef` | record, scrolled and highlighted |
| Annotation | a labelled span | in a result revision | highlight on the record |
| Label | "Pfründe" | class IRI through the labellist | its class |
| Term (class or property) | label / IRI | IRI at a release | ontology entity details |
| Ontology release | `core 1.4.2` | Git commit + closure hash | ontology viewer at that release |
| CQ | question text | catalogue revision | CQ catalogue entry |
| Shape | shape name | catalogue revision | shape entry |
| Pipeline (workflow) | `NER & OPA 2.3.0` | Git commit + recipe hash | Pipelines at that version |
| Step (node) | `annotate`, `model`, `review` | step id in the recipe | node in the overview with its editor |
| Step type | "Benefice spans 1.0.0" | commit + hash | palette entry and editor |
| Thread | title + request | thread id | thread view |
| Run (attempt) | attempt 2 | prepared-run hash | run status in the thread |
| Step result | the output of `model` in run 2 | checkpoint | that output, read-only |
| Draft | draft revision 2 | item + revision | review |
| Decision | reviewed, changes requested, rejected (+ reason) | item | the review entry in the thread |
| Accepted result | the accepted annotation or model | accepted record | record view, current accepted |
| Example | an accepted result used to teach | the accepted record + its version | the example on its source |
| Batch | name, N records | batch id | batch overview / review queue |
| Release candidate, pilot, extraction release | `release r4` | release hash | release view |
| Export | operation | operation id | export status |
| Connection, runner | name | id | Profile |

### 4.2 Link rules (D)

- **L1** A record reference (`@1/14`, a linked record, evidence) opens the record **at the exact revision used**, with the span highlighted.
- **L2** A label opens its class, through the release's labellist. A class shows its annotation label and guideline text.
- **L3** A term in any output (model statement, TBox line, CQ query) opens the term at the release the run used. Proposed new terms open as "proposed in this draft".
- **L4** A result opens the step that produced it and that step's frozen inputs: sources, release, examples, prompt revision, model (W30-AC4, plan §4.2).
- **L5** A thread opens its exact pipeline version. A pipeline lists its threads and runs (today: "Saved runs and threads").
- **L6** An example opens on its source, with its output, who accepted it and when, and the version it was made under.
- **L7** A CQ opens its catalogue revision, origin thread, query, expected answer and latest observed result.
- **L8** An accepted result opens its acceptance decision, provenance and export status.
- **L9** A batch lists its runs, and each run links back to its batch.
- **L10** A release opens its pilot evidence, CQ outcomes and the batches run under it.

**Where a link opens (D):**
- **in the other pane by default,** so your focus stays where it is (see 8.2)
- **in a new tab** with Ctrl or a middle click
- **back** returns to the previous content of that pane

---

## 5. User stories

**How to read each table:**
- **ID:** the story's identifier.
- **Story:** the user wants to …
- **Source:** where it's agreed.
- **Shows:** what must be on screen.
- **Interaction:** how it's done.

### A. Sources and records

| ID | Story | Source | Shows | Interaction |
|---|---|---|---|---|
| A1 | find a record by ID, short ID, search or filter; random; previous/next | existing drawer, plan §3.5 (colleague's search) | list with ID and text start; current filter | the drawer as today; the search belongs to the colleague's work |
| A2 | read a record: full text and sections (header, subentries) at the current revision | existing Regest | text in readable size; section labels | as today |
| A3 | correct a text: edit a section, give a reason, preview, save as a new revision; get a conflict if someone else saved first | W26-AC1/2/3 | revision, author, reason, preview of the change | existing source-revision panel |
| A4 | see who uses which revision (threads, accepted results), and know that old drafts keep their exact quote | W26-AC1, "existing results" | per revision: users | in the revision panel |
| A5 | import sources: upload, check the staged batch, activate | W27, plan §3.6 | staged records, problems, missing records | existing import panel |
| A6 | see prepared segments and derivatives tied to a revision | W26-AC5 | segments, method, parent revision | existing derivatives panel |
| A7 | reference a record with `@` wherever I type | W29-AC7, plan §9.1 | suggestions with the exact revision | type `@`, choose by keyboard |
| A8 | keep several records open next to my work | your requirement | record tabs | open from any link; tabs stay until closed |

### B. Starting work

| ID | Story | Source | Shows | Interaction |
|---|---|---|---|---|
| B1 | start work on a record by choosing a pipeline (not a task button) | Contracts §1; plan §9.1 (start from the document view) | pipelines that apply to this record, with version and description | one "Start with a pipeline ▾" on the record; replaces the per-section "Generate in thread" |
| B2 | start on a selection, a saved search or many records (batch) | plan §9.4, W21 | count, pipeline, model, automation checkbox | from the drawer's process actions (where "Annotation batches" is today) |
| B3 | say what I want in plain language; get guidance if I leave it empty; annotation-only pipelines need no request | W13-AC4, plan §3.4 and §9.1 | the request field, with guidance only when needed | the first message of the thread |
| B4 | see exactly what will be sent before anything runs | W8-AC1, W29-AC3 | rendered messages, sources, examples, release, model, limits | "Preview" before "Run"; zero model calls |
| B5 | choose the connection and model, and see limits | plan G8, W17 | connection, model, guard or quota if known; unknown stays unknown | a picker next to Run |
| B6 | start a discussion without running anything | plan §9.1 | the thread with linked records | "New thread" without a pipeline |

### C. Following runs

| ID | Story | Source | Shows | Interaction |
|---|---|---|---|---|
| C1 | see what needs me, what runs, what's done | plan §9.2, G4 | status per thread; "needs you" first | the thread list (inbox) |
| C2 | see which step a run is at, and cancel | W9 | the pipeline's steps with run status | the step strip in the thread |
| C3 | on failure or "needs input", see why and what to do next | W13-AC5, plan §9.2 | cause in plain words + the next action (retry, change connection, fix the input) | the open step shows it |
| C4 | close the browser and come back without losing or duplicating work | W13-AC3 | current state after reload | — |
| C5 | notice new results, like an unread mark | plan G4 (T3-like) | unread dot | the list marks it |

### D. Reviewing and correcting (the core)

| ID | Story | Source | Shows | Interaction |
|---|---|---|---|---|
| D1 | read the conversation: the request, the assistant's replies, my messages | plan §9.1 | message bodies, authors, times; run details folded | the readable middle of the thread |
| D2 | judge a result with the rubric: trace, explicit vs interpretation, ambiguity, answers the question | plan §0 | each assertion linked to its passage; marked interpretation; missing evidence marked in the source; the questions and whether each is answered | see D3–D6 |
| D3 | review an annotation draft on the text: add, change or remove labels; see entities that couldn't be placed | W8-AC3, existing NER review | spans with labels on the source; allowed labels; unplaced entities | select text → label; click a span → change or remove (the existing editor, **inline**) |
| D4 | review questions and plans: origin, added / revised / dropped with reasons; decide keep, reword, merge, split, defer | W11-AC7, W31, the `decide` step | questions with status, origin and reason | a decision per question; one submit |
| D5 | review a model: changes against the base release (new / changed / existing), evidence per assertion, CQ results, checks | existing ontology review, plan §3.4 | diff with legend and counts; statements tied to evidence; CQ outcomes; check report | as the existing review, inline |
| D6 | review an extraction (Mode B): assertions with evidence under the release; send an exception to design | W21-AC7, plan §4 | assertions, evidence, release, checks | review; "Send to design" with passage and reason |
| D7 | ask for changes in my own words; get a new draft | W14-AC1, plan §9.1 | my message, then the new draft and what changed | the reply box |
| D8 | edit the result myself; this invalidates an earlier review acknowledgement | W12-AC5, the `edit` step | new revision, checks re-run | edit in place |
| D9 | mark reviewed or reject, separately from accepting and publishing | plan §0 | what each action does and doesn't do | separate actions |
| D10 | accept; if this record already has an accepted result for the same task and version, see the difference and confirm the replacement | plan §9.1, W5-AC2 | diff to the current accepted result | Accept → diff → confirm |
| D11 | offer an accepted model as an example | existing `shareExample` | eligibility | one action after acceptance |
| D12 | review two threads on the same record independently | W13-AC2 | which thread and which draft | — |
| D13 | inspect the technical record on request: prompts, tool calls, tokens, exact output, checkpoint | plan §9.1, W30-AC4 | everything recorded | folded "Run details" |
| D14 | compare two draft revisions | results `/diff` API, W11-AC7 | diff | choose two revisions |

### E. Continuing

| ID | Story | Source | Interaction |
|---|---|---|---|
| E1 | follow up in the same thread | plan §9.1 | the reply box |
| E2 | compact when the thread gets long, seeing what's carried over | plan §9.1, W14-AC2 | suggested when needed; shows the carry-over list |
| E3 | continue in a new thread | plan §9.1 | from the thread menu |
| E4 | send a Mode B case to design | plan §4, W21-AC7 | from the extraction review |
| E5 | rerun from a step, reusing earlier frozen results | Contracts §6.4, design decision 6 | from a done step |

### F. Datamodel and ontology

| ID | Story | Source | Interaction |
|---|---|---|---|
| F1 | browse the ontology at a release or branch, structured or raw | existing viewer | as today |
| F2 | jump from a label to its class and from a term in an output to its entity, and see both side by side | your requirement, L2/L3 | click opens it in the other pane |
| F3 | merge review: entity matching, contract checks, regressions on accepted examples | existing merge review, plan §3.4 | as today; check results next to the draft |
| F4 | publish a module or release with a semver bump and change notes; one commit and tag | existing VersionBump, W12 | the existing dialog |
| F5 | maintain the labellist and see the generated guidelines with their version | existing editors | as today |
| F6 | create, import and switch branches | existing | as today |

### G. CQ and shape catalogues

| ID | Story | Source | Interaction |
|---|---|---|---|
| G1 | see CQs with origin, revision, status (proposed, reviewed, unassessed), query, expected answer and observed result | W30-AC1, plan §3.4 | a catalogue table; a row opens details |
| G2 | edit a CQ as a new revision; stale edits conflict | W30-AC1/6 | edit → review |
| G3 | consolidate questions: keep, merge, split, defer, with reasons | W31 | decisions per row |
| G4 | see shape coverage and violations | plan §3.4 | in the catalogue and in reviews |

### H. Designing pipelines (Pipelines tab)

| ID | Story | Source | Interaction |
|---|---|---|---|
| H1 | choose an installed or saved pipeline, or start from a starter | W29-AC1 | picker at the top |
| H2 | see the connected overview: steps, typed bindings, inputs, review points, and **who acts at each step** (AI, computed, person) | plan §3.7, W30 | the overview canvas |
| H3 | edit the selected step's prompt as text; insert markers; reference materials with `@` | plan §3.7, W29-AC2 | text-first editor beside the overview |
| H4 | configure inputs: examples (version range, count, order, live top-n), ontology parts (relevant or full), corpus scope and grants, tools (inherited defaults, narrowed on demand) | plan §3.7, W29-AC1/8, W6 | input nodes and step settings |
| H5 | add steps from one searchable palette | plan §3.7 | "+ Add" |
| H6 | place review points; batches may only auto-accept fully valid results | Contracts §1, W21-AC3 | review nodes; automation is set per batch |
| H7 | validate without running; errors say what's wrong (cycles, missing outputs, unauthorized tools, incompatible types, budget) | W29-AC11, W30 | "Validate" |
| H8 | preview the rendered prompt for a record; test on a small sample | W29-AC6, W8-AC1 | preview; test run (an ordinary thread) |
| H9 | save as a new semver version; see the difference to the previous one; never overwrite a default | design decision 1, W8-AC2, W29-AC6 | Save → the VersionBump pattern |
| H10 | see the runs and threads of this pipeline | existing history | list beside the editor |
| H11 | save a configured step as a reusable step type | design doc §3 | from a step |
| H12 | manage reusable text components | existing blocks | as today |
| H13 | set where a pipeline applies (corpora, document kinds) | plan §3.7 | pipeline settings |

### I. Releases and batches (Mode B)

| ID | Story | Source | Interaction |
|---|---|---|---|
| I1 | prepare a release candidate from a reviewed model | plan §4.1, W20 | from the model thread or release view |
| I2 | run a pilot: same executor, no auto-accept, no export | plan §4.1, W21-AC6 | a batch flagged as pilot |
| I3 | review pilot results and CQ outcomes | plan §4.1 | the review queue |
| I4 | approve the release, pinning the candidate and its pilot evidence | plan §4.1 | an approval with an evidence summary |
| I5 | start a batch, optionally auto-accepting fully valid results | plan §9.3 (D4), W21-AC3 | the batch form |
| I6 | work through the batch's "needs review" results one by one | plan G4 | review queue with previous/next |
| I7 | watch batch progress and usage; unknown cost is never shown as 0 | W21, Contracts §4.10 | progress grid, usage |
| I8 | turn an exception into a design thread | plan §4 | "Send to design" |

### J. Export and integration

| ID | Story | Source | Interaction |
|---|---|---|---|
| J1 | export accepted, released results as a download or to a store; resume if interrupted | W22 | from the release view |
| J2 | link a DMW record or thread to its ResearchSpace entity | W24 | link chip |

### K. Change impact

| ID | Story | Source | Interaction |
|---|---|---|---|
| K1 | after a new release or pipeline version, see which accepted results are hit, by severity (breaks / check / unaffected) | design doc §7a | change dialog |
| K2 | create a migration pipeline seeded with what changed and why | design doc §7a | from the change dialog |
| K3 | run it over the hit results as a batch | design doc §7a | ordinary batch |

### L. Account and project

| ID | Story | Source | Interaction |
|---|---|---|---|
| L1 | manage connections: personal keys, runner pairing, test, usage policy | W17–W19, plan §10 | Profile |
| L2 | see usage on request, owner only | plan G9 | Profile |
| L3 | manage project settings, members and roles, auditable | Contracts §8 | project settings |

### M. Provenance

| ID | Story | Source | Interaction |
|---|---|---|---|
| M1 | from any accepted result, see the full lineage | plan §4.2 | from the result (L4/L8) |

---

## 6. Journeys

### J1 · The success scenario (plan §0), step by step

1. **Start.** On regest-1 (Regest view), *Start with a pipeline* → "NER & OPA 2.3.0". I link regest-2 too, and type my question. (B1, B3, A7)
2. **Preview** what will be sent, then **Run**. The thread opens with the request at the top. (B4, D1)
3. The steps run. The step strip shows `annotate ✓ → plan ✓ → model …`. (C2)
4. **Review.** The `review` step is open:
   - The records are on the left, with the model's evidence highlighted.
   - The middle shows what failed, the model as a diff against `core 1.4.2`, and the questions with their status.
   (D2, D5)
5. I click the label **Pfründe** → its class opens on the right; the review is hidden as a tab, not closed. I check the definition, then go back to the review tab. (F2, L2)
6. **Correct.** I write "keep the diocese as a place, like `@regest-17`" → a new draft appears, with what was added, revised and dropped, and why. (D7, D4)
7. I inspect the question, model, shape and example revisions, then **mark reviewed**. (D9)
8. **Accept**, with a diff to what's already accepted, if anything. (D10)
9. **Release.** Prepare a release candidate → pilot on two records → review → approve. (I1–I4)
10. Apply the release to regest-3 (a one-record batch). (I5)
11. One assertion lacks evidence → **Send to design** with the passage and reason → a new Mode A thread. Earlier accepted work is unchanged. (D6, I8)

### J2 · A historian's review session

Open the thread list → "Needs you" → the first item opens its review step with the source in view → decide (request changes, edit, mark reviewed, reject) → move straight to the next item that needs you. (C1, D2–D9, I6)

### J3 · Adapting a pipeline for a non-RG corpus (W29-AC5)

1. Pipelines → open "NER & OPA" → Customize.
2. Swap the corpus input and adjust the `annotate` prompt.
3. Narrow the example range.
4. Validate → preview on a record → test on 3 records → save as `1.0.0` of the new pipeline. (H1–H9)

### J4 · Release and batch with exceptions

1. Approve the release.
2. Start a batch of 200 with auto-accept.
3. Fully valid results are accepted; the rest go to the review queue.
4. One case goes to design. (I5–I8)

### J5 · A new ontology release hits old work

1. Publish `core 2.0.0`.
2. The change dialog shows 12 hit results: 3 "breaks", 9 "check".
3. Create a migration pipeline → batch → review. (K1–K3)

---

## 7. Forced decisions (F)

| # | Decision | Source |
|---|---|---|
| F1 | The work layout: sources at left, work and conversation in the middle, thread list at right | plan G4, §9.1 (authorized WP9a) |
| F2 | Two entry points to one conversation: the record view (with related threads at right) and the thread view | plan §9.1 |
| F3 | Message bodies, authors and chronology come first; run and audit details are expandable | plan §9.1 |
| F4 | Review happens on inline surfaces. The old dialogs set the minimum functionality | plan header, §9.4 |
| F5 | One pipeline creator, one runner; no task-specific buttons or screens | Contracts §1 |
| F6 | Human review is a step: a durable pause with an explicit decision. AI review never approves | plan §3.7, Contracts §5 |
| F7 | Review, acceptance, catalogue promotion, publication and release are separate actions | plan §0 |
| F8 | Drafts live only in threads. Accepting over an existing accepted result shows the difference first | plan §9.1 |
| F9 | Statuses: queued, running, needs review, needs input, failed, accepted, discarded | plan §9.2 |
| F10 | Auto-accept is a batch checkbox, and only fully valid results are accepted automatically. Every result stays individually reviewable | plan §9.3 (D4), W21-AC3 |
| F11 | Preview equals the run, with zero model calls | W8-AC1, W29-AC3 |
| F12 | Pipelines: one searchable palette, a connected overview, a text-first editor for the selected step; tools inherit defaults and are narrowed on demand; no repeated tool lists | plan §3.7, W29-AC2 |
| F13 | Layout, zoom and collapsed groups are outside the pipeline's identity | plan §3.7, W30 |
| F14 | The tab is called **Pipelines**, and it replaces the separate batch interface | plan §3.7 |
| F15 | A run freezes its inputs; done steps are fixed; changes create new attempts | plan §0, Contracts §6.3 |
| F16 | Intent first: no CQs, SPARQL or shapes required before starting | plan §3.4 |
| F17 | Ontology releases use semver; guidelines and labellist share the release's version | labellist contract, existing VersionBump |
| F18 | Pipelines and step types use semver, with the bump suggested from the diff | your decision, 2026-10-03 |
| F19 | The example version range is set per example input by the user | your decision, 2026-10-03 |
| F20 | Review points are placed by the person building the pipeline | WP29/30, your answer |
| F21 | Old results are flagged only when a change hits them, by severity, with a migration pipeline on offer | your decision, design doc §7a |
| F22 | `@` references with keyboard selection and the exact revision | W29-AC7, plan §9.1 |
| F23 | Unknown cost or quota is shown as unknown, never as 0 | Contracts §4.10 |
| F24 | Visual language: the existing tokens, cards, buttons, badges and top bar | Contracts §8, plan §9.4 |
| F26 | **Domain-neutral:** the interface speaks of corpus, document, segment, datamodel release, pipeline and step. Corpus-specific words ("Regest", "header/subentry", `@1/14`) come from the project's corpus adapter and configuration. So RG still sees "Regest", and another project sees its own document kind | plan G6, §3 and §3.1, WP16, WP23 |
| F25 | Names are the contract names: `annotate`, `plan`, `model`, `review`, `accept`, … (no "Research plan" or "Model proposal") | Contracts §5 |

## 8. Derived design decisions (D)

### 8.1 What each object type looks like (one viewer per type, reused everywhere)

| Type | Viewer | Built from |
|---|---|---|
| Source record | text with sections; layers: plain / annotations / evidence of the open result | `AnnotationTextEditor` (existing) |
| Annotations | spans with labels on the source; editable during review | `AnnotationTextEditor` + the NER review behaviour |
| Questions and plan | list with status, origin and reasons; decisions per row | `CQProposalDetails`, `ReviewedSelectTable` |
| Model | diff against the base release (legend new / changed / existing, counts) · readable statements with numbered evidence · TBox / ABox / shapes as text on request | existing ontology review diff + `SourceEvidenceList` + a new statements view |
| Term | entity details | `OntologyEntityDetails` |
| Check report | passed / failed with the reason and where to fix | `DraftCheckStatus`, `ReportDetails` |
| Extraction | assertions with evidence | `ExtractionDraftReview` |
| Pipeline | the overview with nodes coloured by who acts (AI / computed / person) and edges labelled with the result type | `WorkflowOverview`, grown |

The same viewer appears wherever the type appears: thread, record view, pipeline test result, example preview.

### 8.2 Two sides, four views (your specification, 2026-10-03)

The work area has **two sides, left and right**. Each side shows one of four views, chosen independently at any time:

| View | What it is | Built from |
|---|---|---|
| **Document** | a document with its sections and layers (plain / annotations / evidence of the open result), revisions, and its threads | today's Regest view (configurable name: "Regest", "Petentenvita", …) |
| **Ontology** | release or branch, hierarchy, entity details, CQs and shapes, merge review | today's Ontology view |
| **Pipeline** | design mode (Pipelines tab), or run mode for the selected thread (run status per node, one node open) | today's Pipelines, grown |
| **Thread** | the full chat of a thread | the T3-style thread view (8.5) |

**How the sides behave:**
- **One view or two:** one side can be closed. The other then fills the width, which gives today's single-view pages. With both open, today's Split (document | ontology) is one of the combinations.
- **Each side chooses its own view at its top, like editor groups in VS Code** (your decision, 2026-10-03). A side's header has the view tabs (Regest · Ontology · Pipeline · Thread), the current item, back, "follows thread"/pin, split and close. The top bar keeps only global controls: title, layout (one or two sides), branch, language, theme, profile. "Split" is simply two sides open.
- **Each side keeps its own selection and its own back history.** Both sides are in the URL, so reload, back and shared links restore both (W30-AC4).
- **The sides follow the selected thread by default:** the document side shows the thread's documents with its draft's layers, the ontology side shows the release the thread used, and the pipeline side shows the thread's run. If you pin a side to something else, it stays.
- **Links always open in the other side,** switching it to the right view, so the side you're working in never changes under you. If the other side is closed, it opens. Ctrl or a middle click opens the link in the same side instead.

**Links between the views** (the matrix behind L1–L10):

| From | Click on | Opens in the other side |
|---|---|---|
| Document | an annotation label | **Ontology**: the label's class (through the labellist) |
| Document | a highlighted span or evidence | **Thread**: the thread and draft that produced it |
| Document | one of the document's threads | **Thread** (and its run in **Pipeline**) |
| Ontology | a class or property | **Document**: documents whose accepted results use it (needs a "used by" query in the backend) |
| Ontology | a CQ or shape | **Thread**: the thread it came from |
| Pipeline | a node in run mode | its output in the node panel; its evidence in **Document** |
| Pipeline | an input node (release, examples, corpus) | **Ontology** at that release, or **Document** for an example's source |
| Pipeline | "runs of this pipeline" | **Thread** |
| Thread | a chip (document, example, ontology part, step output) | **Document**, **Ontology** or **Pipeline**, at the exact version used |
| Thread | a term in a statement or query | **Ontology** at the thread's release |

**Within a view**, one decision at a time still holds. A thread's run shows one open node; done steps are one line; run details are folded. Prodigy and Linear make the same choice.

**Help text** appears only where an action has a consequence people can't see (F7). Text that repeats a heading is removed.

### 8.3 Who acts, and what edges mean (pipeline overview)

- Each node shows **who acts**: AI (with its model), computed (with its engine), or person (pauses the run; or "automatic in a batch when fully valid").
- An edge between steps carries a **typed result**, and it's labelled with that type (`annotations`, `plan`, `model`, `decision`).
- Edges from input nodes take the input's colour and need no label.
- Hovering an edge names both ends.
- The node's **Inputs** tab lists every binding exactly. Port names aren't repeated on the node.

### 8.4 Inbox

- **Grouped** by pipeline.
- **"Needs you" first;** batches appear as one row with progress.
- **Keyboard:** j/k to move, Enter to open; after a decision, focus moves to the next item that needs you (Linear's triage pattern).

### 8.5 Threads: the thread bar works like T3 Code (design contract, your specification, 2026-10-03)

Plan G4: "Inbox workflow like T3 Code". The thread bar copies T3 Code's thread list and adds manual ordering.

**The bar**
- A vertical bar at the right, on every page.
- **The list:** as in T3 Code, plus ordering. Sort by date or name, search, or **drag threads up and down** into your own order.

**Opening a thread**
- Click a thread → it **opens inside the bar**, and the bar widens a little.
- The other threads shrink to **status symbols**:

  | Symbol | Meaning | Thread statuses (plan §9.2) |
  |---|---|---|
  | green ✓ | done | accepted · (discarded / cancelled: muted ✓) |
  | blue ● | working | queued, running |
  | yellow ● | needs you | needs review, needs input |
  | dark red ! | error | failed |

- **Drag the divider** to widen the bar into a full chat, or narrow it. Collapse the thread back to the list.

**The chat**
- What **you sent** is clearly marked as yours.
- **Pulled-in data** (documents, examples, ontology parts, tool results, step outputs) sits in the message as a **short, collapsed chip**, the way T3 Code shows an attached file. Expanding a chip shows the content. Clicking it opens the content in the main area, in its own view.
- You can write new prompts and talk to the agent. A prompt from the chat can be **saved to a pipeline step**.

**Automation as an option, not as text**
- Wherever an action can be automated, it's offered as a plain button or option in place, without explanatory text. Examples: "Save to step", "Run on all", "Accept when fully valid".

**The main area stays free for the work.** While the thread is open in the bar, the main area shows its work view:
- **Pipeline run** (usually): the overview in run mode, showing the thread's exact version, run status per node, and one open node.
- **Batch:** the same view with counts per node, plus the review queue.
- **Discussion without a run:** the document view.
- **Question decision:** the CQ catalogue.

The bar is the conversation; the main area is where the work happens. Dragged wide, this gives the WP9a arrangement: documents in the main area, the conversation in the bar, the list as symbols at its edge.

**Backend note:** free chat with the agent outside a pipeline run needs a conversational step kind, or a minimal "converse" pipeline. Under the one-runner rule, it can't be a side channel. This isn't in the registry yet.

---

## 9. Questions only you can answer (Q)

| # | Question | Why it isn't settled | Options |
|---|---|---|---|
| Q1 | ~~Threads tab~~ | **decided:** no tab; the T3-style thread bar (8.5) | — |
| Q2 | ~~Input for Patrick~~ | **decided:** you decide; the mockup goes to the whole team next week. It must build on Patrick's design, and every change must be justified by a need | — |

---

## 10. Coverage: workpackages → stories

| Workpackage | Stories |
|---|---|
| WP5 thread storage and acceptance | D10, D12 |
| WP6 examples | H4 |
| WP8 prompts and annotation engine | B4, D3, H3, H9 |
| WP9 / 9a / 13 inbox | C1–C5, D1, F1–F3 |
| WP10 / 30 / 31 CQs | D4, G1–G3 |
| WP11 modelling | D4, D5, D7 |
| WP12 publishing | D8, F4 |
| WP14 continuation | E1–E3 |
| WP17–19 connections and runners | B5, L1, L2 |
| WP20 / 21 release and Mode B | D6, I1–I8 |
| WP22 export | J1 |
| WP24 ResearchSpace | J2 |
| WP26 / 27 corpus | A3–A6 |
| WP28 mapping | B2 and H with a `map` step |
| WP29 / 30 pipelines | H1–H13, A7, B4 |

---

## 11. Comparable tools consulted

- **[INCEpTION](https://inception-project.github.io/releases/37.4/docs/user-guide.html):** text in the centre, annotation sidebar, knowledge-base linking from a mention.
- **[Recogito](https://dh2018.adho.org/en/getting-to-grips-with-semantic-and-geo-annotation-using-recogito-2/):** linking entities to authorities, edit history and provenance in humanities annotation.
- **[WebProtégé](https://dl.acm.org/doi/fullHtml/10.1145/3308560.3317707):** resizable views per tab, layout remembered per user and project.
- **[VocBench](https://vocbench.uniroma2.it/doc/user/data_view.jsf):** structure on the left, an adaptive resource view on the right.
- **[Prodigy](https://prodi.gy/docs/review):** one decision at a time, keyboard first.
- **[Linear inbox](https://linear.app/docs/inbox):** priority first, j/k triage, focus moves on after an action.
- **[GitHub review](https://docs.github.com/pull-requests/collaborating-with-pull-requests/reviewing-changes-in-pull-requests/reviewing-proposed-changes-in-a-pull-request):** a pending review submitted once; approve vs request changes; suggested changes.
- **[Dify run history](https://docs.dify.ai/en/cloud/use-dify/debug/history-and-logs) and [Langflow inspection](https://www.langflow.org/blog/langflow-1-8/):** each node's last input and output inspectable in place.
- **[dockview](https://dockview.dev/):** a React docking layout with tabs, groups and splits, and a saved layout. A candidate for the pane model if `ResizableSplitPane` isn't enough.
- **[ComfyUI discussion](https://github.com/Comfy-Org/ComfyUI/discussions/13312):** unlabelled, identical-looking connections make graphs unreadable; label inputs and outputs in plain language.
