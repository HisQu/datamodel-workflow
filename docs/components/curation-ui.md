# C-B3a · Curation and merge: one review page, candidate proposals, working together

Status: proposed, 2026-10-20; build steps 1 to 4, CU-4, CU-9, the CU-10 inbox and v1's
remaining merge choices built provisionally, awaiting acceptance (2026-10-21,
[As built](#as-built-2026-10-21)) · Owners: web app (`frontend/src/features/reviews/`), module B
for the new records (`dmw.content.candidates`, `dmw.content.reviews` marks and requests) ·
Revises the M5 review page ([reviews.md](reviews.md), "As built in M5"); keeps R-1 to R-9 ·
Mockups: [curation-review.html](../mockups/curation-review.html),
[curation-inbox.html](../mockups/curation-inbox.html)

Johannes, on Q-80 (j)
([verbatim](../sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim)):
"We should have the merge dialog condensed and made easier to navigate currently its too
many cards but the functionality still needs to be there, please come up with a good
design for the curation and merge steps and proposal of candidates, thats new anyways for
the collaborative aspect."

And the selling point he named on 2026-10-19
([verbatim](../sources/johannes-intent-2026-10-19.md#how-to-notice-dmw-does-better-than-xd-same-day-verbatim)):
no single ontology designer as the bottleneck; a change shows what it conflicts with; the
team decides or discusses; someone approves; admins decide who.

## Responsibility

Let each curator see what waits for them, go through a change set unit by unit in one
place, decide or discuss each unit, resolve possible duplicates, and merge, send back or
scrap the exact head they saw.

## Satisfies

FR-VERSION-3 to 6, FR-ACCESS-3, NFR-1 (usability first), UX-7 and UX-25 (full page, v1's
merge-review strengths kept), V-8 of [vector-search.md](vector-search.md) ("a check kind in
review comes later": this is it), Q-80 (j).

## The problem, in the current pages

| Page | What it does well | Why it is hard to use |
|---|---|---|
| v2 M5 review (`frontend/src/features/reviews/page/`) | Every function: item cards with plain-language triples, conflicts by level, checks, discussions per item and per change set, decisions, merge with acknowledgement, a "next open item" button | One long column: a card per changed *item* (a whole module is one card), then separate panels for term discussions, conflicts, checks, discussion and decisions. A conflict is far from the change that causes it. Seven panels to scroll. |
| v1 merge review (`legacy/dmw/datamodel-workflow/frontend/src/components/ontology/review/`) | Per entity: add, merge or reject; ranked candidates (its API sent lexical, synonym and structural scores; the page showed only the total); field-level add, replace or reject; an open-decisions counter; "jump to next unresolved"; blocking conflicts | A modal over a modal (UX-7); every entity a full card with every field; raw Turtle editing; one generated TBox against one ontology only (UX-25). |

## What is kept, and where it goes

Nothing is dropped. This table is the test of "the functionality still needs to be there".

| Function today | New place |
|---|---|
| Header: title, state, head, proposer (M5 `ReviewHeader`) | top bar |
| Blocking count, levels, missing approvals, open items, next open (`ReviewSummaryBar`) | top bar progress and finding chips; key `n` |
| Card per changed item with triples, open new and old, "looked at", item discussion (`ItemCard`) | one outline row per **unit** (CU-2); the focus pane; "looked at" becomes a mark (CU-5) |
| Term discussions (`TermDiscussionsPanel`) | the context pane of the term's unit |
| Conflicts by level, rerun (`ConflictsPanel`) | "Affected items" group, and "Used by" inside each term's unit; rerun in the checks row |
| Checks (`ChecksPanel`) | "Checks" group; a chip in the top bar |
| Change-set discussion | the pinned "Conversation" row |
| Decisions list, approve, request changes, scrap, resubmit, merge with acknowledgement (`DecisionPanel`) | top-bar actions and the decide drawer (CU-7); history in the Conversation row |
| v1: per entity add, merge, reject; ranked candidates; field choices | candidate proposals inside the term's unit (CU-6) |
| v1: open-decisions counter, next unresolved, blocking | top bar counters, `n`, open findings (R-3) |
| v1: Turtle editing of TBox and ABox | a curator's Turtle edit of a module or shapes graph, and a term rename (IRI), committed onto the reviewed head, on someone else's change set too (`propose_change`); or send back to the Thread, edit with the ontology browser, or use the ABox view ([abox-view.md](abox-view.md)) |
| v1: download of the proposal (txt, md, json: explanation, TBox, ABox) | "Download": the proposal as Markdown (origin, explanation and history, statements per term, duplicates and resolutions, decisions) and each changed module or shapes graph as Turtle |
| v1: publish with a version bump and a commit message | merge with an optional release note and version label (major, minor, patch), recorded with the merge decision |

## Decisions

### CU-1 · One page, three panes: outline, focus, context

```
┌ top bar: title · state · head · proposer and origin · progress · findings · presence · actions ┐
├──────────── outline ────────────┬──────────── focus ─────────────┬──── context ────┤
│ filter: All · Needs me · Open   │ one unit at a time             │ who decides     │
│ Conversation                    │ plain-language summary first   │ who is here     │
│ Changes (by term and item)      │ before → after per field       │ discussion of   │
│ Affected items                  │ possible duplicates            │ this unit       │
│ Checks                          │ used by …                      │ marks of others │
│                                 │ [Technical details]            │ ask someone     │
│                                 │ action bar: OK · needs change  │                 │
└─────────────────────────────────┴────────────────────────────────┴─────────────────┘
```

- Route `/reviews/<change set>/<unit key>`, so a link opens one unit; the back button
  steps through units.
- Below 1100 px the context pane folds into a tab of the focus pane; below 720 px the
  outline becomes a drawer.
- No modal holds the review (UX-7). The decide drawer (CU-7) is the only overlay, and it
  closes with Esc.

### CU-2 · The outline lists review units, grouped, worst first

A **unit** is the smallest thing a curator decides on. One row per unit:

| Unit kind | Key | What it gathers |
|---|---|---|
| `conversation` | `conversation` | the change-set discussion, origin Thread, decision history (pinned first) |
| `term` | `term:<IRI>` | every added and removed triple about one term, in any module; findings about it; candidate proposals for it |
| `item` | `item:<item id>` | a changed non-RDF item: competency question, example, label list, prompt, step, Workflow, tool, skill, artifact |
| `affected` | `affected:<item id>` | a connected item with `conflict` or `check` findings that the change set does not touch |
| `check` | `check:<check id>` | a failing or not-runnable check; passing checks are one summary row |

Groups, in order: Conversation · Changes (sub-groups: classes, properties, individuals,
then item kinds) · Affected items · Checks. Inside a group, rows sort by: needs me, then
level (`conflict`, `check`, `info`), then name.

Each row shows: kind icon, display name (label, not IRI), change (`added`, `changed`,
`removed`), the worst level, a "possible duplicate" chip, comment count, my mark, and the
avatars of the curators who can approve it, ticked when they did on this head.

Filters: **All**, **Needs me** (units I curate without my mark, plus candidates and
pending label terms I may resolve), **Open** (not marked by anyone on this head),
**Uncertain** (the units CU-9 leaves out of a bulk Mark OK: a finding above `info`, an
open candidate at or above `review_threshold` (CU-6) or a failing check; each is marked on its own, or in bulk after CU-9's
confirmation, while a low-scored candidate among them may still be kept in bulk under CU-9's Keep
new, #180 and Johannes's "6. Yes" of 13 Nov 19:58), **Possible duplicates**, and a text
filter (`/`).

Grouping by term is what condenses the page: a module with 40 changed triples about 6
terms becomes 6 short rows, each with its own conflicts and duplicates, instead of one
long card plus a separate conflicts panel.

The outline is a pure function, `reviewOutline(review, candidates, marks, viewer) → groups`,
in plain TypeScript with tests, next to the existing `reviewPageState.ts`.

### CU-3 · The focus pane: plain language first, Turtle on request

| Unit | Shows |
|---|---|
| `term` | a sentence ("Adds the class **Abbey**, a kind of **Religious house**: …"); a before → after table of label, definition, parents, domain, range, restrictions; possible duplicates (CU-6); "Used by" (connected items and their findings); for new individuals in an example, a link into the ABox view |
| `item` | its kind and its change (new, changed, removed) as two chips, its name on its own line exactly as written (#235); the kind's own diff: fields for questions, prompts and steps (W-1 kinds); for an example, the ABox view; for a label list, the label diff and the decisions it needs (CU-4) |
| `affected` | the finding: which term changed how, and how this item uses it; open the item; comment |
| `check` | the check's result and message; for SHACL, the focus nodes in plain language; each finding's severity (violation, warning, info), a pass with warnings in the warning tone and one with info only in the info tone, and, where findings fold away, their counts by severity (#236) |

**As built, a competency question** (23 Dec): the review reads it as people do, through the one view its item page
uses too (`features/items/question/`): its example answer, its query and how it is asked, what must come back for its
check to pass, its tags, the questions consolidated into it, and the system and day it was imported from. Of a changed
question, what stayed stands once and what changed before and after. The importing system's own IDs and columns stay
in the stored file. The overview lists the changed items that are no terms below the changed terms, each opening its
unit.

"Technical details" (`t`) shows the N-Triples and Turtle of the unit, as Daniel's viewer
does with "Technische Details" (issue #115). It stays off by default.

The action bar at the bottom of every unit: **OK** (`o`), **Needs change** (`x`, asks
for a note), **Comment** (`c`). **Next unresolved** (`n`) is in the sticky decision bar only,
one control for the review's selection (OW-10).

### CU-4 · Label lists in review

A changed label list unit ([label-lists.md](label-lists.md)) shows three blocks:

1. **Labels:** added, removed and changed labels, as effective labels (not the file).
2. **Needs a decision:** pending terms (include or exclude, singly or in bulk with one
   reason), parent and child overlaps (allow or exclude one), and `orphaned` or `drifted`
   adjustments (re-target to the suggested renamed term, update, or drop).
3. **Rules:** the rule set version and the ontology modules it was generated from, and
   whether it is in step.

When an ontology change leaves a label list out of step, the list appears under
Affected items with **Regenerate here** (label-lists L-7). Decisions here are edits: they
commit to the change set (`propose_change`), and the label list's curator approves the
result.

### CU-5 · Marks: per-unit verdicts that roll up into one decision

A **mark** is a reviewer's verdict on one unit at one head: `ok` or `needs_change` (with
a note). Marks never count as approval and are never needed to approve or merge; R-1
decisions still do. The page says so once, where the marks are. They replace the
browser-only "looked at" of M5 and give the progress counters their data.

| Field | Meaning |
|---|---|
| `change_set_id`, `reviewer`, `unit_key` | whose verdict on what |
| `verdict` | `ok` or `needs_change` |
| `comment_id` | for `needs_change`: the note is a comment (R-7) on the unit's subject, so it is discussable at once |
| `head`, `unit_digest` | the head and a digest of the unit's content there |
| `at` | server time |

- **Carried over when nothing changed.** When the head moves, a mark stays valid if the
  unit's digest at the new head is the same (a term's digest: its sorted added and removed
  triples; an item's: its blob IDs). Only units that really changed lose their marks. So
  re-approving after a small fix is quick, though the approval itself must still name the
  new head (R-1).
- **Roll-up:** "Approve" sends R-1's `approve` with the covered items. If some of my units
  have no `ok`, the page asks once ("3 of your units are not marked; approve anyway?").
  "Request changes" pre-fills its comment with my `needs_change` notes and their links.
- **Visible to the team** or private until submitted: Q-85. Either way marks are stored
  on the server, so they follow the reviewer between devices.

### CU-6 · Candidate proposals: "this new term may duplicate X"

New for the collaborative aspect, and v1's add/merge/reject in DMW form.

**A candidate proposal** says that a term the change set adds may duplicate a term that
already exists at the diff base. Record `content_term_candidates`:

| Field | Meaning |
|---|---|
| `candidate_id`, `change_set_id`, `found_at_head` | identity |
| `term`, `target` | the new term and the existing term it may duplicate |
| `scores` | `total` and, where known, `lexical`, `semantic`, `structural` (0 to 1). v1's API carried a lexical, synonym and structural breakdown, but its page showed only the total; v2 shows the breakdown as evidence |
| `evidence` | list of `{kind, text}`: `lexical` ("label 'Abtei'@de equals altLabel of Monastery"), `semantic` ("cosine 0.91 on the term cards"), `structural` ("same parent: Religious house"), `usage` ("Monastery is used by 4 examples, 2 questions"), `rationale` (an agent's or person's words) |
| `source` | `builtin_lexical`, `tool_run` (`ThreadEntryRef` of the `match_equivalent_terms` result), `agent_turn` (`ThreadEntryRef`), or `person` (user ID) |
| `state`, `resolution` | below |

**Where proposals come from** (all the same record):

| Source | When | How |
|---|---|---|
| Built-in lexical matcher | every head, with the conflict check | normalised labels, alternative labels and local names in all languages, Jaro–Winkler as v1, plus a structural bonus for a shared parent, domain or range. Only terms of the same kind are compared. Server-side, pure, no LLM. |
| The `match_equivalent_terms` sub-workflow | in the Thread, before proposing (Q-80 (j), V-8) | its `item_refs` with scores become proposals through the MCP tool `propose_term_candidates`; embeddings stay on the PC (C-3) |
| The agent | any turn with the tool | the same tool, with a `rationale` |
| A person | in review: "May duplicate…" on a term, then pick the target from term search | `source: person` |

Proposals for the same term and target merge their evidence; the row shows the best one
and "2 more".

**Resolving** is an edit on the change set (needs `propose_change`; usually the proposer
or the curator), committed by the server as one commit:

| Resolution | Edit |
|---|---|
| **Keep new** (not a duplicate) | none; optionally "as a narrower term of X" adds `rdfs:subClassOf X` (or `rdfs:subPropertyOf`); optionally **into module M**: the new term's statements move from the change set's modules into ontology module M (v1 refactor `merge/decisions.py`: an add names its target document) |
| **Merge into X** | X must be of the same kind (below). The new term's declaration (`rdf:type`) goes. Each other statement about it follows the field choice of its predicate. Every use of its IRI in the change set's own items is rewritten to X in the same commit: statements of its modules and shapes that name it as object or predicate (inside blank-node axioms too), example output graphs, competency-question SPARQL (R-5's scanner: full IRIs and prefixed names, not strings or comments) and label-list term links |
| **Drop new** | every statement that names the new term goes from the change set's RDF items (a blank-node axiom as a whole), and its label-list links go; refused with `invalid_value` and the list while a competency question of the change set asks about it, since a query cannot lose its term (merge instead, or edit the question) |

Uses outside the change set cannot name a term it adds; once another change set uses it,
the conflict check reports those uses as for any changed term (R-5). The resolution keeps
a **dropped-statements report**: per edited item, how many uses were rewritten and how
many statements were added and removed, and the statements removed without a replacement
(skipped fields, dropped uses) in N-Triples, up to the diff listing limit. v1 returned only
a count and the dropped subjects of its ABox step (`abox_dropped_triples`,
`abox_dropped_subjects` in `ontology_merge_review.py`), and its page never showed them.

**Type compatibility.** A merge target must be a term of the same kind: a class onto a
class, an object property onto an object property, a datatype property onto a datatype
property, an annotation property onto an annotation property, an individual onto an
individual. Otherwise `invalid_value` ("Incompatible kinds"), as v1's refactor refused
(`merge/decisions.py`, `ontology.merge.target.incompatible_type`). v1 also allowed object
onto datatype properties; v2 does not, since OWL keeps the two apart. The matcher and
`propose_term_candidates` propose same-kind targets only.

**Field choices** (v1's add, replace, reject per predicate): for each predicate but
`rdf:type` where the new term has values X lacks, `add` to X, `replace` X's values in the
same languages, or `skip`. As in v1, an added label (`rdfs:label`, `skos:prefLabel`)
becomes an alternative label of X unless X has it already, and a replaced label replaces
X's label in that language; identical fields have nothing to choose. Defaults come from
configuration (`[content.candidates.field_defaults]`: `skip` for labels and definitions,
`add` for alternative labels and examples, `other_fields` (`skip`) for the rest, so X's
identity stays unless someone chooses otherwise; v1 defaulted to add). The page shows the
two terms side by side, field by field, and folds identical fields away.

The edits come from one pure function, `term_resolution_edits(head contents, term,
target, resolution, field choices) → ItemEdit[]` (content D-17 patches), tested offline.

```mermaid
stateDiagram-v2
  [*] --> open: proposed
  open --> resolved: keep new · merge into X · drop new
  open --> superseded: term gone at a later head
  open --> dismissed: target gone, or a person dismisses it with a reason
  resolved --> [*]
```

- An open proposal stays open across heads while its term and target exist (the evidence
  is about the terms, not the head).
- **At merge:** open proposals with `total` at or above `[content.candidates]
  review_threshold` (0.85; the spec proposed 0.75, raised provisionally on 2026-10-21 after the RG trial, where Jaro–Winkler gave unrelated labels 0.75 to 0.8) are open findings: they need a resolution or the merge
  acknowledgement (R-3), like a conflict. Below the threshold they show as `info`.

```mermaid
sequenceDiagram
  actor Ada as Ada (ontology curator)
  participant UI as Review page
  participant S as Server
  Ada->>UI: unit "Abbey": may duplicate Monastery (0.86)
  UI->>UI: show evidence, compare side by side
  Ada->>UI: Merge into Monastery, field choices: add altLabel "Abtei"
  UI->>S: POST …/candidates/{id}/resolve {expected_head, merge_into, fields}
  S->>S: term_resolution_edits → one commit
  S->>S: checks, conflict check, lexical matcher on the new head
  S-->>UI: new head, marks on unchanged units carried over
  UI-->>Ada: next unresolved unit
```

### CU-7 · Deciding and merging

Top-bar actions, always visible: **Request changes**, **Approve**, **Merge** (or
**Resubmit** for the proposer of a sent-back change set), and **Scrap** in the overflow
menu. Each opens the decide drawer:

- the decision kind and a comment (required for request changes and scrap, as R-1);
- the units I cover and their marks;
- for merge: every open finding at this head, listed, not just counted: failing and
  not-runnable checks, missing runs, `conflict` findings, open candidate proposals over
  the threshold, pending label terms; the acknowledgement note (R-3);
- logical inconsistency blocks the merge with no acknowledgement (Q-40 answer); the
  drawer says which axioms. So does a shapes violation the change brings (Q-40 revised
  29 Oct, R-3): the page lists each with its shape, focus and message, and the ones the
  base already had apart, which don't block; the leading action is the send-back, its
  comment holding the violations.

Merge is disabled with a reason in words: "Waiting for Bo (label list)", "Head changed
since you opened it: reload", "Inconsistent: 2 axioms".

### CU-8 · Keyboard

| Key | Action |
|---|---|
| `j` / `k`, `↓` / `↑` | next / previous unit |
| `n` / `Shift`+`n` | next / previous unresolved unit (needs me first, then worst level) |
| `o` | mark OK |
| `x` | needs change (opens the note) |
| `c` | comment on this unit |
| `t` | technical details on or off |
| `1` / `2` / `3` | on a candidate: keep new / merge into the shown target / drop new |
| `i` / `e` | on a pending label term: include / exclude |
| `/` | filter the outline |
| `a` / `r` / `m` | open the drawer to approve / request changes / merge |
| `?` | list of keys |
| `Esc` | close the note or drawer |

Keys never fire inside text fields. The outline is an ARIA tree, the focus pane a
labelled region; every key has a visible button.

### CU-9 · Bulk decisions, only where safe

| Bulk action | Allowed on | Never on |
|---|---|---|
| Mark OK | selected units with no finding above `info`, no open candidate at or above `review_threshold` and no failing check; with one confirmation that names their counts, units with any of those too | the conversation, affected items and checks: they are no change |
| Keep new | candidate proposals with `total` below `bulk_keep_threshold` (0.5) | proposals at or above it |
| Include or exclude | any selection of pending label terms, with one reason | `orphaned` adjustments (each needs its own target) |
| Merge into X | — | always one by one: it rewrites uses |

Bulk actions show the exact list before they run, and write one mark or one commit per
unit, so the record stays per unit.

**Marks with findings, in one step** (changed 16 Dec, built provisionally, awaiting
acceptance). A mark is the reader's own aid: no approval or merge reads it (CU-5), and it
settles no finding, which the merge's one acknowledgement or block decides (R-3). So a person
may mark every changed unit as seen at once, units with findings included, after one
confirmation that names how many have something open. Johannes, 16 Dec 18:51 (on the import
of a major upstream release): "He would have to click like 200 times or so on gesichtet and
is just fed up with that"; with 3 Dec 10:02, conflicts "gesamtheitlich ignorierbar". A
project that wants the old strictness has no setting for it yet: module A's project rules
are a stored format, so that setting is the owner's decision (reported, not built).

### CU-10 · Working together: who decides what, what waits for me, who is here

**Who must decide what** comes from what exists: curator assignments (module A, Q-29)
give, for each touched item, who can approve (R-2); the units inherit them. The context
pane says it plainly: "Ontology module 'Fictional core': Ada (you), Cy · approved: Cy".
A touched item nobody curates says "No curator assigned; an admin can assign one", since
nobody can merge until then.

**Waiting for me** (`/reviews`, the default view; mockup
[curation-inbox.html](../mockups/curation-inbox.html)):

| Section | Contents | Source |
|---|---|---|
| To approve | change sets where I curate a touched item without my current-head approval, with "3 units for you · 1 conflict" | R-9 `to_review` |
| Asked of me | open review requests to me | review requests (below) |
| My proposals | mine that were sent back; mine with failing checks, open candidates or pending label terms to resolve | change-set records, findings |
| Affects my items | open change sets with findings on items I curate but that the change set does not touch: I may comment, I do not block | conflict check findings |
| Recently merged | as R-9 `merged` | R-9 |

The Reviews tab badge counts "To approve" plus "Asked of me".

**Presence.** While a review is open, the page subscribes on the browser's live socket
(threads T-15): `subscribe_review {change_set_id}`. The server answers and then pushes
`review_presence` (who has the page open and which unit they focus) and `review_changed`
(new head, decision, mark, candidate or comment). Presence is not stored. The page shows
avatars in the top bar and "Bo is here" on a unit someone else focuses, so two curators
do not resolve the same duplicate twice. A commit by someone else shows "New head by Bo:
2 units changed · reload".

**Hand-off: review requests.** "Ask someone to look" on a unit or the whole change set
creates a request:

| Field | Meaning |
|---|---|
| `request_id`, `change_set_id`, `from`, `to` | who asks whom |
| `units` | optional unit keys; empty = the whole change set |
| `note` | 1 to 2000 characters |
| `state` | `open`, `done`, `declined`, `withdrawn`, with history |

A request grants nothing: the picker shows who curates which of the units, and anyone
with `comment` rights can be asked to look. It becomes `done` when `to` submits a decision
or marks all requested units. This is also how a curator hands their part to a
co-curator.

```mermaid
stateDiagram-v2
  [*] --> open: asked
  open --> done: decision or all units marked by the recipient
  open --> declined: recipient declines, with a reason
  open --> withdrawn: asker withdraws
```

### CU-11 · The whole curation flow

```mermaid
flowchart TB
  P[Proposal: agent in a Thread, or a person] --> H[change-set head]
  H --> AUTO[on every head:<br/>checks · conflict check · lexical duplicates]
  AUTO --> IN[Waiting for me: curators of touched items<br/>Affects my items: curators of connected items]
  IN --> RP[Review page: outline of units]
  RP --> U{unit}
  U -->|looks right| OK[mark OK]
  U -->|needs work| NC[needs change + note = comment]
  U -->|possible duplicate| CD[keep new · merge into X · drop new<br/>= commit, new head]
  U -->|label list| LD[regenerate · include/exclude · re-target<br/>= commit, new head]
  CD --> H
  LD --> H
  OK & NC --> D{decision}
  D -->|approve| AP[approval on this head]
  D -->|request changes| SB[sent back → Thread revises → resubmit] --> H
  D -->|scrap| SC[scrapped, reason recorded]
  AP --> M{every touched item covered?<br/>open findings acknowledged?<br/>consistent?}
  M -->|yes| MG[merge: one new version]
  M -->|no| W[waiting: named people or findings]
```

## Provided interface

Additions to module B (same conventions as [reviews.md](reviews.md#provided-interface)):

| Service · operation | Input | Output | Errors |
|---|---|---|---|
| `candidates.propose` | change set, head, term, target, scores, evidence, source, actor | `TermCandidate` | `review_decision_stale`, `invalid_value` (term not added at the head, target not at the base) |
| `candidates.list` | change set | proposals with states | not found |
| `candidates.resolve` | candidate, expected head, resolution, field choices, reason, actor | `ChangeSetView` | `content_version_conflict`, `invalid_value` (drop with uses) |
| `candidates.dismiss` | candidate, reason, actor | `TermCandidate` | `illegal_state_transition` |
| `reviews.mark` · `unmark` | change set, head, unit key, verdict, note, actor | `ReviewMark` | `review_decision_stale`, `invalid_value` |
| `reviews.request` · `decline_request` · `withdraw_request` | change set, to, units, note; or request and reason | `ReviewRequest` | not found, `illegal_state_transition` |
| `reviews.inbox` | project, caller, coverage function | the five sections of CU-10 | — |

HTTP, behind module A's session:

| Route | Needs |
|---|---|
| `GET /content/change-sets/{id}/candidates` · `POST …/candidates` | `read_project` · `comment` (a person's proposal) |
| `POST /content/change-sets/{id}/candidates/{c}/resolve` · `/dismiss` | `propose_change` |
| `PUT /content/change-sets/{id}/marks/{unit key}` · `DELETE …` | `review_change` on an item of the unit, or `comment` for `affected` and `conversation` units |
| `POST /content/change-sets/{id}/review-requests` · `POST /review-requests/{r}/decline` · `/withdraw` | `comment` |
| `GET /projects/{project}/reviews?view=for_me` | `read_project` |

MCP: `propose_term_candidates {change_set, head, candidates[]}` (allowed when the step's
output contract is a change set). Live socket: `subscribe_review`, `review_focus`
(client to server, throttled to one per second), `review_presence`, `review_changed`.

`review_view` (R-1's `ReviewView`) gains `candidates`, `marks` (per Q-85's answer) and
`units`: the server computes unit keys and digests once, so the web app and the carry-over
rule agree.

## Invariants

1. A mark names its head and the unit's digest; it counts at a later head only with the
   same digest. Marks never count as approval.
2. A candidate resolution is exactly one commit, made by `term_resolution_edits`.
3. Every function of the M5 review page and of v1's merge review has a place (table above).
4. Presence is never stored; requests and marks are records with history.
5. The page acts only on the head it shows; any write names it (R-1).

## Frontend structure

Files under about 500 lines, by concern (AGENTS.md), replacing `page/`:

```
features/reviews/
  inbox/        ReviewsInboxPage, InboxSection           (was list/)
  outline/      reviewOutline.ts (+ test), OutlineTree, OutlineRow, OutlineFilters
  focus/        FocusPane, TermUnit, ItemUnit, AffectedUnit, CheckUnit, TechnicalDetails
  candidates/   CandidateBlock, CompareColumns, FieldChoices, candidateModel.ts (+ test)
  labels/       LabelListUnit, PendingTermsTable
  context/      ContextPane, WhoDecides, PresenceBar, RequestDialog
  decide/       TopBar, DecideDrawer, mergeReadiness.ts (+ test)
  state/        reviewPageState.ts (marks, focus, carry-over), keyboard.ts (+ test)
```

`diff/plainTriples.ts`, `ConflictLevelBadge`, `ChecksPanel`'s rendering and
`DiscussionPanel` are reused.

## Testing

Pure, offline: `reviewOutline` grouping, sort and filters; unit digests and mark
carry-over; `mergeReadiness` (every reason in words); the key map; candidate evidence
merging. Server: `term_resolution_edits` for keep, merge (IRI rewrite in modules, shapes,
examples, SPARQL, label list adjustments; field choices) and drop (refused with uses); the
lexical matcher on fictional terms; marks and requests with stale heads. End to end with
fictional data: Bo proposes *Abbey*; the matcher proposes *Monastery*; Ada merges it into
*Monastery*; Cy's marks on unchanged units carry over; the label list's curator decides
two pending terms; Ada merges with one acknowledgement.

## Build order

1. Outline, focus and context panes over today's `ReviewView` (no new server state):
   the page is condensed and every function is kept. Half a day.
2. Marks with carry-over, and the inbox. Half a day.
3. Candidate proposals: lexical matcher, record, resolution edits, MCP tool. One day.
4. Presence and review requests. Half a day.

## Open points

New: [Q-130](../open-questions.md#q-130--splitting-a-change-set-during-review) (splitting a change set during review: not designed, not built). Q-85 (are marks visible to the team before a decision?). Kept: Q-40 (answered:
inconsistency blocks), Q-41 (answered: merge per term), Q-75. Thresholds and field
defaults are configuration.

## Carry-over

None. v1's merge review (`OntologyReviewPanel.tsx`, `OntologyMergeEntityCard.tsx`,
`ontologyMergeDecisionState.ts`, types in `src/types/ontologyMergeReview.ts`) is design
evidence for CU-6 (operations, ranked candidates with lexical, synonym and structural
confidence, field actions) and CU-2 (counter, next unresolved). No code is carried.

## As built (2026-10-21)

Built provisionally, awaiting acceptance: build order steps 1 to 4, CU-4 as far as label
lists exist, CU-9, the CU-10 inbox, and v1's remaining merge choices (Johannes, 2026-10-20:
"the merging is very important to be complete"). The rules that decide who may answer a
request or decide in bulk are provisional too.

- **Server:** `dmw.content.candidates` (the domain types and their state machine; the pure lexical
  matcher `lexical.py`; `statements.py`; `comparison.py` for the side-by-side view;
  `resolution.py` with `term_resolution_edits`, `require_compatible` and
  `term_rename_edits`); `dmw.content.reviews.units` (unit keys and digests from the whole
  diff) and `marks.py` (carry-over by digest); services `candidate_matching.py` (runs after
  every conflict check of an open or sent-back change set), `candidates.py` (propose, list,
  resolve, dismiss, rename) and `review_marks.py`; MongoDB records `content_term_candidates`
  and `content_review_marks`. A resolution commits without checks, is recorded with its
  proposal, and then the checks run, so the matcher on the new head finds it resolved.
  Open proposals at or above `review_threshold` are open findings (R-3,
  `open_candidate_count`): a merge needs their resolution or the acknowledgement. Settings:
  `[content.candidates]`.
- **Routes:** `GET|POST /content/change-sets/{id}/candidates`, `POST …/candidates/{c}/resolve`
  and `…/dismiss`, `POST …/term-renames`, `GET …/units`, `PUT …/marks` (the unit key in the
  body, since term keys hold IRIs). The merge takes an optional `release_note` and
  `version_bump`.
- **MCP:** `propose_term_candidates` (`dmw.api.mcp.tools.curation`): `tool_run` with the entry
  of the `match_equivalent_terms` result, else `agent_turn`. It is not yet in the endpoint's
  registry: the step catalogue (`dmw.threads.preparation.step_catalogue.catalogue`, the engine lane's) must
  list it in the same commit, and a test holds the two together.
- **Web app:** `/reviews/<change set>?unit=<unit key>` (a query parameter, not a path segment:
  unit keys hold IRIs). `outline/` (`reviewOutline.ts`: groups, order, filters, next
  unresolved), the open-decisions chip, first-lines sentence and bar headline (they render
  module B's served `open_decisions`, `content/reviews/rules.py`: a block, the one
  confirmation with the findings it covers, the approvals other curators still owe once the
  viewer merges; never unmarked units or findings shown only to look at; 3 Dec), `focus/` (term, item, affected and check units, a
  changed class's definition before and after, the Turtle editor, rename, technical details),
  `candidates/` (targets with the score
  breakdown and evidence, the side-by-side comparison, keep · merge into · drop with field
  and module choices, dismiss, "may duplicate another term"), `context/` (who decides, marks,
  the unit's discussion), `decide/` (download), `state/keyboard.ts`. The conversation unit is
  the overview: decision history, term discussions, term alignments
  (`TermAlignmentsPanel`), every conflict by level with rerun, and the checks. The change-set
  picker offers other people's open change sets to anyone with `propose_change`. The M5
  pieces that stay are in `page/`; the index page and its sidebar are in `list/`, and the
  inbox sections in `inbox/`.
- **Inbox (CU-10, Q-124):** `GET /projects/{project}/reviews/inbox` (a route of its own, not
  `?view=for_me`, since it answers sections, not a list) and the pure `reviews/inbox.py`.
  Q-124 decided that curators inspect and merge and people propose, so the inbox has four
  sections, each row saying why it is there: **Waiting for me** (I curate a touched item
  without my approval on the head, or someone asked me to look, with their note), **Sent
  back to me** (my proposals, with who sent them back and their comment), **My open
  proposals** (what each still waits for: approvals, failing checks, possible duplicates to
  resolve, my open requests) and **Recently merged** (ten). A change set I proposed stays
  in my own sections, so nothing shows twice. CU-10's "Affects my items" section is not
  built; Q-124's four sections replaced it. `/reviews` opens on the inbox ("For me"; "Open"
  and "Recently merged" stay as tabs); the Reviews sidebar lists "Waiting for me", and the
  Reviews tab badge counts it (refreshed every two minutes).
- **Review requests (step 4):** `dmw.content.reviews.requests` (record and state machine:
  `open` → `done` · `declined` · `withdrawn`, with history), `content_review_requests`,
  `services/review_requests.py`. `POST /content/change-sets/{id}/review-requests` (needs
  `comment`; the person asked must be a project member; unit keys must exist at the head),
  `GET` the same, `POST /content/review-requests/{r}/decline` (only the person asked, with a
  reason) and `…/withdraw` (only the asker). A request is done when the person asked
  decides on the change set, or has current marks on every requested unit; a request for
  the whole change set is done by a decision only. The context pane lists the requests of
  the unit in focus (all of them on the conversation unit) and has "Ask someone to look":
  a member, this unit or the whole change set, and a note; the picker says who curates
  which of the unit's items (`GET /projects/{project}/curators`).
- **Presence (step 4):** a heartbeat, not a socket subscription: `PUT
  /content/change-sets/{id}/presence {unit_key}` every 15 seconds while the page is visible
  (and 0.4 seconds after the reviewer stops on a unit), `DELETE` on leaving. It answers who
  is here, the head, and an activity stamp over decisions, marks, candidate proposals and
  requests. Presence lives in the server process's memory (`reviews/presence.py`), an
  entry is forgotten 45 seconds after its last heartbeat, and nothing is stored. The page
  shows avatars in the header, "Also here" on the outline row and the unit, reloads quietly
  when the stamp changes on the same head, and offers "Reload" when the head moved
  (without the committer's name: the heartbeat does not carry it). Provisional deviation
  from CU-10's `subscribe_review` on the live socket: the socket belongs to module C and a
  heartbeat needs no push hub; it is one process's view, so a server with several workers
  would need a shared store.
- **Bulk decisions (CU-9):** `POST /content/change-sets/{id}/marks/bulk-ok` (needs curation
  of an item of every chosen unit) and `POST …/candidates/bulk-keep` (needs
  `propose_change`, a reason). The pure rule `reviews/bulk.py` refuses the whole selection,
  with the reasons per unit, if any unit is not a term or item unit, or, unless the request
  confirms them (`with_findings`), has a `conflict` or `check` finding, an open candidate proposal that needs a resolution
  (`TermCandidate.needs_resolution`, the rule the counter and chips use), or a failing
  check of its items; keeping in
  bulk refuses proposals that are not open or score at or above `bulk_keep_threshold`
  (now in the candidate listing). Each unit gets its own mark and each proposal its own
  resolution. The conversation unit offers both, as a list to narrow and confirm. Bulk
  include or exclude of pending label terms is not built: label lists have no pending terms
  yet.
- **Label lists (CU-4):** `labels/` in the web app. **Labels:** added, removed and changed
  labels by key, with each changed field before and after. **Needs a decision:** labels
  that link a term the change set removes or renames (from the conflict check); "Link X
  instead" (renamed) or "Drop the link" commits the edited label list onto the head shown
  (`commitItemEdits`, `propose_change`), keeping the stored definition's other fields.
  **Rules:** label lists are written by hand today, so the block says there is nothing to
  keep in step. Pending terms, parent and child overlaps, `drifted` adjustments,
  regeneration and "Regenerate here" wait for label-lists L-1 to L-7 (generated layer,
  rule sets, adjustments), which are not built.
- **Not built:** CU-10's "Affects my items", `usage` evidence from the matcher, the label
  list decisions that need label-lists L-1 to L-7, and a split (Q-130). Marks are visible
  to the team, as Q-85's proposal (a).
