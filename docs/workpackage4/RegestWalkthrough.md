# A fictional regest: from intent to a reviewable draft design

This is a paper exercise for Johannes, 2026-09-23. It illustrates the planned Mode A
workflow; it is not an executed DMW run, an implemented new interface, historical
evidence or an approved evaluation fixture. All people, local place/institution
names and events in HYP-001 below are invented for this exercise. Merseburg is used
as a familiar diocese label without asserting this fictional institution existed.

## Catalogue provenance

Found in Downloads: `kompetenzfragen_RG_gesamtkatalog_1.md`, self-labelled Version
1.0 / 13 August 2026, SHA-256
`a8077f0cf86dcb0f2376d3760433140b4fb5f881339dd1366310e46499982931`.
The `(1).md` copy has SHA-256
`447ebd7b46d7a464571df8722884abe55cddd85c3de1fce9ed1f6b0301e6f76a`.
Their substantive text, question IDs and UUIDs match; review checkbox layout
differs. Neither filename establishes which copy is canonical. This exercise
reuses five question identities; it does not import the complete catalogue or
approve its questions, cited literature, example answers or ontology commitments.

The source catalogue's introductory suggestion that an empty query answer signals
failure is too broad for testing. A reviewed expectation may legitimately be empty.
The [intent-led workflow](../IntentCQWorkflow.md) governs this distinction.

## 1. Your starting request and one source

Possible initial user message:

> Help me model who seeks which benefice, where it is, and what the source says
> about the previous holder. Keep every claim linked to its wording. Do not turn
> an application into evidence of actual possession.

Starting ontology: Daniel's selected six-module Core at
`ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4`, with development continuing from Core.
Its remaining [import integration](CoreReleaseInputs.md) is separate from this
domain discussion.

**HYP-001 — simplified fictional regest, English rendering:**

- **Citation date:** 12 March 1453, anno Domini.
- **Passage A:** “Nikolaus Velde petitions for the parish benefice of St Martin
  at Beispielrode, in the diocese of Merseburg.”
- **Passage B:** “The petition describes the benefice as vacant following the
  death of its previous holder, Heinrich Arndt.”

There is no further text in this exercise. The citation date does not independently
establish when the petition was made, Heinrich died, or someone took possession.
The AD year notation is explicit; a Julian/Gregorian calendar conversion is not.

## 2. DMW translates your intent into proposed questions

The catalogue helps find reusable questions. Your request chooses the scope; you
do not have to prepare SPARQL or approve all 170 catalogue questions first.

| Catalogue identity | Question adapted to HYP-001 | Proposed expected answer for this document |
|---|---|---|
| 3.08 / `285d5d7f` | Who applies for a benefice whose previous holder is reported dead? | Nikolaus Velde; the source names Heinrich Arndt as the deceased previous holder. This records what the petition says. |
| 3.01 / `fe719283` | Which benefice in this document is located in Merseburg diocese? | The parish benefice of St Martin at Beispielrode, according to passage A. The catalogue's full diocese-wide question needs a corpus, not one regest. |
| 9.04 / `bd24d644` | What dating convention does the supplied date state? | Anno Domini. Calendar conversion remains unspecified. |
| S04 / `61188e08` | Which wording supports each claim? | Petition, benefice and diocese: passage A; reported vacancy, previous holder and death: passage B. Real implementation also records exact spans in a fixed text revision. |
| S06 / `53a04717` | What is the citation date, and which event dates are independently stated? | Citation: 12 March 1453. Petition, death and possession dates: not separately stated. |

One extra intent-derived regression is useful even though it is not a verbatim
catalogue entry: **“Which actual possession by Nikolaus is explicitly evidenced
in HYP-001?”** Proposed answer: **no matching claim**. This means the document does
not establish possession; it does not mean he never possessed the benefice.

All answers remain proposed until Johannes reviews this exercise's meaning. They
must not become approved fixtures simply because the generator produced them.

## 3. What the draft design needs to express

- A petition connects a person and a requested benefice.
- Source-backed claims preserve the reported previous holder and reported vacancy.
- Each claim points to its evidence in the source, rather than becoming an
  unattributed assertion of historical truth.
- Citation dates remain separate from dates of the events described.
- Petition, grant/provision and possession remain distinguishable.

Reuse the Core claim/source, actor, role and event patterns. A provision event
already exists in Daniel's
[rgo_events.ttl](https://github.com/HisQu/Ontology-Development/blob/ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4/src/ontology/rgo_events.ttl).
Do not create another grant class simply for this example, or use that existing
grant class to represent a request. Exact petition/possession mappings must be
checked against the complete resolved ontology when implementation reaches WP11.
This exercise does not claim those mappings or queries are already implemented.

## 4. What shapes check, and what they cannot decide

Candidate SHACL requirements for the agreed extraction output might require a
petition claim to carry a source link, an applicant link and a requested-benefice
link. Supplied date values must follow their declared representation. These are
scoped proposals, not universal assumptions that every historical petition names
one person or gives a date. Partial evidence needs an explicit incomplete/warning
outcome rather than an invented value.

| Trial change | What should happen |
|---|---|
| Remove a required source link from the extracted claim | Shape validation reports a missing field under that agreed rule. |
| Keep all required fields, but record “Nikolaus possessed St Martin” | Structure may still pass. The proposed possession CQ expectation disagrees with the result, and source review exposes the unsupported interpretation. |
| Leave Heinrich's death date unknown | This is acceptable for this source; no shape should force the generator to invent it. |
| Supply a passage that does not support the claim | A structurally valid source link is insufficient. Evidence/expected-answer review must catch it; SHACL alone does not understand the passage. |

The generator may repair missing structure or propose a design correction. It
cannot silently change a reviewed expected answer to make a mistaken result pass.
If the expectation itself is wrong, changing it is an explicit reviewed revision.

## 5. One follow-up in the same thread

Try saying:

> Also show whether this source records a grant, separately from the request.

DMW should propose an additional CQ and reuse the existing provision concept.
The source remains HYP-001: **no grant is stated**, and possession remains unknown.
The new question becomes part of a new design attempt; the original request and
previous proposal remain traceable. No new information is invented to fill it.

An optional second trial, only after the first makes sense: supply a second
clearly fictional passage saying a provision was granted on 20 April 1453. The
grant answer can then change, with that passage and date as evidence; actual
possession still is not established automatically. This deliberately expands
from one document to two and needs a correspondingly expanded query scope.

## 6. What you would approve

Review the meaning of the complete small bundle: the question wording, proposed
model distinctions, evidence links, expected answers and mandatory/warning rules.
Your review can use the catalogue's familiar choices: keep, drop, reword or unclear.
One owner can do this. No assignment board, second approver or collaborative editor
is needed. Acceptance saves a reviewed revision; publication remains a separate
action. An accepted exercise may later become a deliberately reviewed regression
fixture; this document is still unreviewed and outside the held-out benchmark.

Useful feedback in plain English: does the request/possession distinction match
your intent, should reported death remain visibly attributed, and which missing
facts should cause a warning rather than prevent further work?
