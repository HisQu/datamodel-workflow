# C-B7 · The ABox view and explained few-shot examples

Status: proposed, 2026-10-20 · Owners: module B (`dmw-few-shot-example/2`, its validation,
comment anchors), web app (`frontend/src/features/abox/`), MCP endpoint (submission
errors) · Revises [reviews.md R-6](reviews.md#r-6--few-shot-examples-become-an-item-kind) ·
Mockup: [abox-view.html](../mockups/abox-view.html)

Johannes, on Q-80 (i)
([verbatim](../sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim)):
the regest's ABox goes into the change set as a few-shot example, and "the reference how
we can show and interact with the abox view should come from Daniels issue that was
referenced earlier for the v2 design decisions".

## What Daniel's issue asks for

[HisQu/datamodel-workflow#115](https://github.com/HisQu/datamodel-workflow/issues/115),
"Darstellung der Ergebnisse neu konzeptionalisieren" (Daniel Motz), public project issue.
Quoted only where the design depends on it:

| # | Daniel's point | Quote |
|---|---|---|
| D1 | No Turtle by default | "Es soll möglichst kein TTL angezeigt werden." |
| D2 | Something graphical, for Nico | "man zieht an den Knoten und die kommen mit, damit man weiß, was dazugehört" |
| D3 | A process the user can follow | "Es benötigt einen durchdachten Prozess, den der Nutzer durchlaufen kann" |
| D4 | Explanations before Turtle | "Ich lasse mir die T-Box und A-Box Änderungen zuerst natürlichsprachlich erklären, stelle Rückfragen und dann erst kommt turtle." |
| D5 | He reviews the ABox in a structured viewer | "Die generierte A-Box schaue ich mir hauptsächlich über den Viewer (s.o.) an." |
| D6 | Marking and commenting exact passages | "Die Funktion zum Markieren und Kommentieren von Passagen in der Ausgabe der LLMs nutze ich sehr häufig." |
| D7 | Text versus added knowledge | "it should be obvious that it was not deduced from the text, but *added* using domain knowledge" |
| D8 | Separately reviewable claims (the agent's proposal he worked with) | "I'd record one factoid per person for each, so a historian can reject the doubtful one individually." |
| D9 | Open interpretation questions | the scope of an abbreviation "is a matter of reading, not T-Box"; uncertain points go to caveats "to resolve with Nico" |

**His viewer** (screenshot in the issue; the content is a real regest, so only its shape
is described here): a header with the document key, the number of regests and the date
range, and the status "alle Aussagen ungeprüft (Kandidaten)"; tabs *Übersicht*,
*Quellen*, *Argumentation*; a "Technische Details" switch; German and English. The
overview has a **timeline** (date, regest number such as `/1`, a typed badge such as
*Provision* or *Vakanz*, one sentence, nested statements such as the non-obstance
benefices, the archive reference on the right), a **benefices** table (each benefice with
the events that touch it), **conclusions** (statements marked *erschlossen*, inferred,
with the statements they rest on) and **persons** (name, role chips, regest numbers).

His comments in the issue are quote chips: each carries the exact quoted text, its start
and end, a short prefix and suffix, and his comment; he sends several at once as one
answer to the agent.

## Responsibility

Show the instance data of a document as statements a historian can read, check against
the exact text, question and decide one by one, and keep those statements, their
evidence and their open questions with the few-shot example they become.

## Satisfies

FR-VERSION-4 (the example in the change set with its TBox change), FR-VERSION-6
(comments on any item, here on exact passages), FR-DATA-3 and NFR-3 (every statement
traces to its evidence), NFR-1; Q-80 (i), Q-80 (e) ("we definitely need to make sure
that text actually exists that is annotated"), Q-69 (examples in prompts).

## Decisions

### AB-1 · Read in this order: explanation, statements, evidence, Turtle on request

The same view serves three places:

| Where | What it shows | What the user does |
|---|---|---|
| A Thread, after the modelling step | the proposed example before or after `propose_change_set` | reads, marks passages, asks, sends remarks to the agent (D4, D6) |
| The review page, as the unit of a changed few-shot example ([curation-ui.md](curation-ui.md) CU-3) | the example at the change-set head | marks each assertion, comments, requests changes |
| The example's item page | a merged example version | reads; comments |

Turtle is never the first thing on screen (D1). "Technical details" shows IRIs, each
assertion's triples and the whole graph.

### AB-2 · An explained example: `dmw-few-shot-example/2`

R-6's format gains an explanation layer. The output graph stays the canonical Turtle, so
the conflict check and the checks read it exactly as before.

```json
{
  "assertions": [
    {"about": ["http://example.invalid/fictional#provision1"],
     "basis": "text",
     "evidence": [{"input": 1, "quote": "de prov. de capel. s. Marie in Nirgend", "occurrence": 1,
                   "start": 73, "end": 111},
                  {"input": 1, "quote": "12 mai. 1421", "occurrence": 1, "start": 173, "end": 185}],
     "id": "a2",
     "statement": "Gerold Erdacht is provided to the chapel of St Mary in Nirgend on 12 May 1421.",
     "triples": ["<…#provision1> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <…#ProvisionEvent> .", "…"]},
    {"about": ["http://example.invalid/fictional#holding2"], "basis": "inference", "id": "a7",
     "premises": ["a2", "a6"],
     "statement": "Gerold holds the chapel from 1421: annates are paid once a benefice is taken up.",
     "triples": ["…"]},
    {"about": ["http://example.invalid/fictional#konrad"], "basis": "domain_knowledge", "id": "a8",
     "knowledge": {"note": "Konrad Wiesel appears as an agent of a merchant bank in the fictional register of agents.",
                   "source": "Fictional register of merchant agents, no. 17"},
     "statement": "Konrad Wiesel acts for a merchant bank.", "triples": ["…"]}
  ],
  "explanation": "The vita has two entries. The first grants Gerold, a monk of St Peter's at Sonstwo, a chapel …",
  "format": "dmw-few-shot-example/2",
  "inputs": [
    {"ref": "0192f0c1-…@5a1e…#subentry.1", "text": "Gerold Erdacht monach. mon. s. Petri Sonstwen. o. s. Ben. Nirgend. dioc. de prov. de capel. s. Marie in Nirgend (4 m. arg.) …"},
    {"ref": "0192f0c1-…@5a1e…#subentry.2", "text": "Gerold Erdacht: solv. 10 fl. pro annat. capel. s. Marie in Nirgend p. manus Konrad Wiesel …"}
  ],
  "item_id": "0192f0c9-…",
  "name": "Monk in an abbey",
  "notes": "",
  "output_turtle": "@prefix ex: <http://example.invalid/fictional#> .\n…",
  "questions": [
    {"about": ["a1"], "answer": null, "id": "q1",
     "options": ["Gerold's diocese", "the monastery's diocese", "both"],
     "question": "Does 'Nirgend. dioc.' belong to Gerold or to the monastery?",
     "state": "open"}
  ],
  "tags": ["benefices", "people"]
}
```

| Field | Rule |
|---|---|
| `inputs` | 1 to 20 texts, each with an optional `ref` (`SegmentRef` or `VersionRef`, NFR-16). A vita of several regests is several inputs; the view numbers them `/1`, `/2` as Daniel's viewer does. `/1` files read as one input from `input_text` and `source`. |
| `explanation` | Markdown, up to 20000 characters: the plain-language account the agent gives first (D4). |
| `assertions` | 1 to 500. `id` is a short key unique in the example. `statement`: one plain sentence, 1 to 2000 characters. `about`: the main IRIs. `triples`: N-Triples lines, each in the output graph. |
| `basis` | `text`, `inference` or `domain_knowledge` (AB-3). |
| `evidence` | for `text`, at least one `{input, quote, occurrence}`; the server finds the span and stores `start`, `end` in code points, as for annotations (W-6). A quote that is not in the input is refused. |
| `premises` | for `inference`, at least one assertion ID; no cycles. |
| `knowledge` | for `domain_knowledge`, a required `note` and an optional `source` (an IRI or a citation). |
| `structural` | optional `true`: scaffolding triples (source fragments, mentions) shown only in technical details |
| `questions` | 0 to 50: `id`, `question`, `about` (assertion IDs), optional `options`, `answer` (`null` or text), `state` (`open`, `answered`, `dropped`). |

**Coverage:** every triple of the output graph belongs to at least one assertion. An
example cannot hold a triple nobody explained. Together with the quote rule, this makes
"the text actually exists" (Q-80 (e)) and "every statement traces to its evidence" (NFR-3)
checkable on every commit.

Validation runs on commit (content D-14 style, all problems at once, with
`edits.<n>.content.assertions.<i>…` paths). The agent writes the example through
`propose_change_set`; a refused quote or an unexplained triple comes back during the turn,
so the agent fixes it in the same paid turn (W-6's reasoning).

### AB-3 · Three kinds of basis, mapped to the ontology's own vocabulary

| `basis` | Meaning | Shown as | Required |
|---|---|---|---|
| `text` | the statement is said by the text | the quote, highlighted in the source | evidence |
| `inference` | concluded from other statements (Daniel's *erschlossen*) | "inferred from a2, a6" with the chain | premises |
| `domain_knowledge` | added from knowledge the text does not contain (D7) | a distinct badge "added from knowledge", the note and source | note |

DMW's three kinds are fixed, because the view and the checks rely on them. What they mean
in a project's ontology is data: the view profile (AB-5) maps each to the ontology's own
terms. The core ontology already has them as `hico:InterpretationCriterion` values in
`rgo_core.ttl` (`coreApplied`): *algorithmic extraction* and *content extraction* for
statements from the text, *prosopographical inference*, *editors' index* and *editorial
convention* for statements from outside it. So a later export of extracted data
([knowledge-data.md](knowledge-data.md) K-3) can state the criterion in the project's own
terms without code.

### AB-4 · Open interpretation questions travel with the example

A question names what is uncertain, the assertions it touches, and the readings to
choose from (D9). It is part of the example's content, so it is versioned with it and
everyone who uses the example sees it.

- Asking: the agent writes questions into the example; a person selects a passage or an
  assertion and chooses "Ask a question" (AB-6), which adds one in the next commit (in a
  Thread, by the agent; in review, by the proposer).
- Answering: choosing an option, or writing an answer, is an edit; the agent then updates
  the assertions the answer changes. Discussion of a question is comments anchored to it
  (AB-7).
- Merging an example with open questions, and using it as a few-shot example, is Q-86.

### AB-5 · The overview is configured by a view profile, which is data

`dmw-abox-view/1`, an artifact (no new item kind), says how a project's statements are
grouped. The seed profile for RG follows Daniel's viewer:

**As built (2026-11-05):** `AboxView` also carries optional `roles`,
`{"statement": [class IRIs], "part": [class IRIs]}`, for class/subclass classification.
This slice supplies no wording or anchors; existing profile fields remain supported.
The sections below stay proposed. The later direction is an RDF display module
(Johannes, 4 Nov 21:17: "Yes that sounds very reasonable").

| Section | Selects | Sorted by | Row |
|---|---|---|---|
| Timeline | assertions about instances of `fco:Event` | a date property (configured) | date · input number · type badge (the class label) · statement; assertions that share an event nest under it |
| Benefices and roles | instances of `fco:ActorRole` (and subclasses) | label | the role · badges of the events that touch it |
| Persons | instances of `fco:Person` | label | name · role chips · input numbers |
| Inferred | `basis: inference` | — | statement · "from a2, a6" |
| Added from knowledge | `basis: domain_knowledge` | — | statement · note · source |
| Open questions | `questions` with `state: open` | — | question · options |

A section is `{title, select: {types: [IRIs]} or {basis: …} or {questions: open}, sort:
{property: IRI} or label, nest_by: property or none}`. The badge text is the class's
label from the term cards of the bound data model version (D-15), so a renamed class shows its
new name without touching the example. Another project writes its own profile; a project
without one gets a plain list of assertions by basis.

The header states the counts: "9 statements · 6 from the text · 1 inferred · 2 added from
knowledge · 2 open questions", and the review state ("not reviewed" in a Thread; "3 of 9
marked" in review).

### AB-6 · Working with the view

| Action | How | Result |
|---|---|---|
| Follow a statement to its text | click a statement | the source tab highlights its quotes; the side panel shows basis, evidence, premises, triples on request |
| Find what the text says that nobody modelled | the source tab | text not covered by any evidence stays unhighlighted |
| Mark a passage and comment (D6) | select text in the source, the explanation, a statement or a question; "Comment" | an anchored remark (AB-7) |
| Ask a question | the same selection; "Ask a question" | a remark of kind `question` |
| Decide a statement (D8) | Accept, Reject, Needs change on one statement (`o`, `x` as in curation-ui.md) | in review: a mark on the sub-unit `item:<id>#assertion:<aid>`; in a Thread: a remark |
| Send remarks (D6) | the remarks tray: "Send 3 remarks to the agent" | in a Thread: one message with the quotes and comments, as Daniel's quote chips; in review: the request-changes comment, and each remark a comment |
| Answer a question | choose an option | in a Thread: a message asking the agent to apply it; in review: a remark for the proposer |
| See the graph (D2) | a "Graph" tab: force layout, dragging a node pulls its neighbours | second wave (Q-87) |

Marks on assertions use curation-ui.md CU-5: each assertion's digest (its statement,
triples, basis and evidence) decides whether a mark carries over to a new head, so after
the agent fixes two statements, only those two need a new look. Marks are never written
into the example: the merge of the change set is what accepts it, and a rejected
statement has to be removed by a commit before that.

### AB-7 · Comments anchored to exact passages

A comment (reviews.md R-7) gains an optional `anchor`:

| Field | Meaning |
|---|---|
| `target` | `input` (with its number), `explanation`, `assertion` (ID) or `question` (ID) |
| `exact`, `prefix`, `suffix` | the quoted text and up to 32 characters around it (W3C `TextQuoteSelector`) |
| `start`, `end` | code-point offsets in the target at `at_version` (W3C `TextPositionSelector`) |

These are the same fields Daniel's quote chips carry (text, start, end, prefix, suffix,
comment). When the target text changes in a later version, the anchor is found again by
its quote and context; if it is gone, the comment shows "passage no longer present" with
the old quote. The same anchor works on Thread entries (an agent's explanation in a
Thread), so remarks on the agent's answer before any example exists are the same thing.

### AB-8 · How the ABox becomes a few-shot example in a change set

```mermaid
sequenceDiagram
  actor H as Historian
  participant A as Agent (modelling step)
  participant V as ABox view
  participant CS as Change set
  participant R as Review
  H->>A: the regest, the reading, the decisions so far
  A-->>V: explanation first, then statements with basis and evidence
  H->>V: mark passages, comment, ask, reject one statement
  V->>A: one message with the remarks
  A->>CS: propose_change_set: TBox patches, shapes, questions,<br/>and the example with its explanation layer
  CS-->>A: refused quote or unexplained triple? fix in the same turn
  CS->>R: checks (the example's graph is data), conflict check, duplicates
  H->>R: marks per statement, open questions stay visible
  R->>CS: merge: TBox and example as one version
```

- **One change set** holds the TBox change and the example (FR-VERSION-4). The example is
  checked as data (R-6), so a shape the new TBox brings is tested on it at once.
- **The conflict check** is unchanged: it reads the IRIs of `output_turtle`. A later TBox
  change that touches them flags the example first (FR-VERSION-5).
- **After merge**, the example is eligible for few-shot selection at that data model version
  ([vector-search.md V-7](vector-search.md#v-7--few-shot-example-selection-q-69)).
  Selector `few_shot_examples@2` renders it as `turtle` (input and graph, v1's format,
  Q-69's answer) or `explained` (input, statements with their basis, open questions, then
  the graph). Parameters: `render`, `include_basis` (default all three), and
  `open_questions` (`render` or `skip_example`, Q-86). `few_shot_examples@1` keeps
  rendering `/2` items as `turtle`.
- **Modelling and extraction mode** (Q-80 (h)): two Workflows. The modelling Workflow's
  step renders examples `explained` with every basis, so the LLM sees how text, inference
  and added knowledge are kept apart. The extraction Workflow can render
  `include_basis: [text]`, so it learns to extract only what the text says. Both are
  step parameters, so data.

## Provided interface

| Service · operation | Input | Output | Errors |
|---|---|---|---|
| `process_items.open_few_shot_example` | `VersionRef` | `/2` content (also for `/1` files), with resolved evidence offsets | not found |
| `examples.view_model` (pure) | example, term cards of the bound data model version, view profile | sections, counts, coverage of the inputs | — |
| `discussions.comment` (R-7) | gains `anchor` | `Comment` | `invalid_value` (anchor outside the target) |
| Validation on commit | `few_shot_example` edits | — | `definition_invalid` with paths: `quote_not_found`, `triple_not_in_graph`, `triple_unexplained`, `premise_unknown`, `premise_cycle`, `basis_requirement_missing` |

The web app computes the view model in TypeScript (`aboxViewModel.ts`, pure, tested) from
the item and term cards; the server's `view_model` is for MCP (`read_process_item` can
return it so an agent reads the same statements a person sees).

## Invariants

1. Every triple of an example's output graph belongs to at least one assertion.
2. Every `text` assertion has at least one quote found in its input; offsets are the
   server's, never the LLM's.
3. Every `inference` names its premises, without cycles; every `domain_knowledge` says
   what it adds.
4. Marks and remarks never change the example; only commits do.
5. The output graph, not the explanation, is what checks, the conflict check and exports
   read.

## States and lifecycle

```mermaid
stateDiagram-v2
  [*] --> open: asked
  open --> answered: an option or an answer is committed
  open --> dropped: no longer relevant, with a reason
  answered --> open: reopened by a later commit
```

Assertions have no stored state; in review their marks follow CU-5.

## Configuration

`[content]`: `maximum_example_inputs` (20), `maximum_example_assertions` (500),
`maximum_example_questions` (50), `maximum_anchor_context_characters` (32). The view
profile is project content, not configuration.

## Quality

- **NFR-1:** statements first, Turtle on request; one component in Thread, review and
  item page.
- **NFR-3, NFR-4:** coverage and quote rules on every commit; the explanation layer is part
  of the item version.
- **Accessibility:** basis is shown by text and icon, never by colour alone; the source
  highlights are reachable by keyboard (each highlight is a link to its statements).

## Testing

Offline: `/2` validation (every error kind, all at once); `/1` read as `/2`; offset
resolution for quotes with abbreviation dots and repeated phrases (`occurrence`); anchor
re-finding after a text change; `aboxViewModel` sections for the RG seed profile on a
fictional vita; selector `few_shot_examples@2` rendering with `include_basis` and
`open_questions`. End to end (fictional): an agent proposes an example with one quote
that is not in the text, is refused, fixes it in the turn; a reviewer rejects one
statement; the agent removes it; the change set merges.

## Build order

1. `/2` format, validation, `/1` reading; anchors on comments. Half a day.
2. The view: overview from the seed profile, source with highlights, reasoning, technical
   details; remarks tray; in Thread and in review. One day.
3. Selector `few_shot_examples@2`. Two hours.
4. Graph tab (Q-87). Later.

## Open points

New: Q-86 (open questions in merged examples), Q-87 (the graph view in the MVP). Q-69
gets `few_shot_examples@2` next to its answer.

## Carry-over

None. Daniel's viewer and quote chips (issue #115) are design evidence; no code is
carried. The core ontology's interpretation criteria are referenced, not copied.

## As built (2026-10-21)

One instance-data extraction has an overview grouped by individual, class badges,
statement and individual counts, and a source tab. Selecting a statement opens its
evidence in the pinned document. All evidence is highlighted; uncovered text stays
unhighlighted. Technical details show the complete N-Triples and offer N-Quads from
the existing extraction IRI resolver. No view-profile artifact is used yet.
Per-vita review comes with W-15 E-6.

**As built:** Each batch vita links to a combined ABox view with manifest membership, part-result links, document evidence and a missing-units banner for partial assemblies.

**As built (2026-11-04), AB-5's first part, the evidence layer:** a profile is an artifact of schema
`dmw-abox-view/1`, `{"evidence": {"classes": [IRI…], "properties": [IRI…]}}`, checked on commit
(`content/process/abox_view.py`), which the project binds to the role `abox_view`. The web app reads
it at the project's latest content version (`GET /projects/{project}/content/roles/{role}`, the item
a role binds, PG-5) and lays each statement out by one rule, `layOutStatement` (`aboxViewModel`): an
individual of an evidence class, or of a class under one by the data model's parents, is evidence
with all its rows; so is a row of an evidence property, or one whose every value is evidence. What
the statement says shows; its evidence follows under a closed "Evidence", with the note of a
statement that only names things. A name-only statement is absorbed only by a value shown open, so
the two never disagree. A project without the role sees every row, as before; the web app names no
project's classes. RG's profile (`seed/rg/items/artifacts/abox-view.json`): FCO's `Mention`,
`EntityAttestation` and `EntityEvidenceSet`, RGO's `RGStructuralElement` (the entry, its head and
regests), FCX's `ExtractionRun` and `fcx:hasStatus`. The sections of the table above are not built.

**As built (2026-11-04), the statement card:** Johannes, 4 Nov 09:44: the regest viewer "exactly like
daniel intended it"; the bar is Daniel's newest viewer, the `regest_viewer.py` that "Render the
regests" pins (render_statement), not the issue's older tabs. A profile may add `"statements":
{"content": [IRI…], "participation": {"property", "actor", "role"}}`: a statement that names an
event or state by a `content` property reads as his card, "#n", a kind badge from that event's or
state's most specific class, its participants one per line as "actor as role", then its other rows
(`statementCard.ts`). The first words of each numbered statement in the text carry "#n" (only the number: several statements often start at the same words, and the kind is on the card beside them). RG's
profile names `fco:assertsEvent`, `fco:assertsState` and `fco:hasParticipation` with
`fco:participatingActor` and `fco:inRole`. Not yet built from his viewer: the header (texts,
statements, years dated, review status), each text's date and archive, conclusions with their
premises, the cards of persons, places and benefices, and the three detail levels.
