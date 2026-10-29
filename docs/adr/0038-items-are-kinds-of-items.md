# ADR-0038: An item can be a more specific kind of another item: `rdfs:subClassOf` between items

- Status: Accepted by Johannes, 28 Oct (night): "1. accept"
  ([his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
  `:1305`). Built in process ontology 1.1.0.
- Date: 2026-10-28
- Decider: Johannes
- Contract: his words of 28 Oct, evening ([verbatim](../sources/johannes-intent-2026-10-26.md)):
  "We shoulkd have that also covered in v1.1 and find the appropriate design based on the
  ontologies out there for these kinds, not only for workflows but for any type of item, we have
  kind of properties right, its like instatiation but not all the way, like a more specific kind
  of like a subclass, maybe we don'T need to invent the wheel here, just the impolications for
  our own software should be encoded, if subclass of is enough here then its fine".
- Requirements: FR-WF-1, FR-WF-2, FR-WF-5 ([requirements](../requirements.md)).
- Amends: [processes.md](../components/processes.md) (P-19, new),
  [process-governance.md](../components/process-governance.md) (PS-14, PCQ-10). Builds on
  [ADR-0032](0032-typed-inputs-and-outputs.md) D1 and D10 (kinds are classes; item versions are
  data typed by them) and [ADR-0033](0033-readable-versions-and-lineage.md) D4 (derivation).

## Context

The process ontology has versions (`dmwp:versionOf`, `pav:previousVersion`), composition
(`dmwp:usesDefinition`) and derivation (`prov:wasDerivedFrom`), but no way to say that one item
is a more specific kind of another: "annotate place names in charters" as a kind of "annotate
entities in documents". ADR-0032's P-18 `types` lets an item claim a class of the project's
model, but the general kind is then a class someone writes by hand, never the general item itself.

How the field says "a more specific kind of" (survey, evidence record IS-S):

- PROV-DM §5.5.1: `prov:specializationOf` is "more specific aspects of the same thing". DMW
  uses it already, for a version and its item. It does not mean a different, narrower kind.
- WINGS and OPMW (Gil et al. 2011; Garijo and Gil 2011): abstract templates name abstract
  component **classes**, and specialising a template picks a subclass.
- EDAM and bio.tools, OBO (OBI protocol ⊑ IAO plan specification): kinds are classes, and a
  more specific kind is `rdfs:subClassOf`.
- Wikidata: items serve as classes (P31, P279), so any item can be the kind of others.
- OWL 2 New Features §2.4.1 (punning): one IRI may name an individual and a class and stay in
  OWL 2 DL. The OWL 2 RL rules run on triples, so cax-sco and scm-sco apply to it.
- SHACL §1.1: a "SHACL instance" follows `rdf:type/rdfs:subClassOf*` in the data, with no
  reasoner.
- SKOS `broader` has no inheritance; schema.org and Bioschemas have no kind-of between works.

## Options

1. **A · Kind classes in ontology modules only** (today's P-18). A general library Workflow
   would need a second, hand-kept class beside it: two things for one job.
2. **B · The item is the class of its versions; `rdfs:subClassOf` between items
   (recommended).** No new term. The closure types each version with every general item above
   it, which is the same query form DMW's classes and P-18 `types` use.
3. **C · A property between items** (`dmwp:specializes`, or `skos:broader`). A DMW-only path
   that neither `sh:class` nor the fit rule reads, or a borrowed term without inheritance.

## Decision

Option B, with A unchanged beside it.

- **D1 · Each item is the class of its versions.** Every version is `rdf:type` its item, and
  the item is `owl:Class` as well as `dmwp:Item`.
- **D2 · `kind_of`** on every process item names the exact version of the general item, as
  every cross-item reference does. The graph states `<item> rdfs:subClassOf <general item>`,
  so it holds at the item level and across versions. It resolves through pinned libraries,
  so projects can specialise library items. The general item is of the same kind (a step of
  the same step kind) and not the item itself (a definition rule).
- **D3 · A kind keeps the general item's contract** (PS-14): each required input and each
  output, by key. An input may become optional. No two items are kinds of each other: the
  graph's hierarchy of current versions is checked, not the pinned versions' chain, which
  two separate edits can close into a cycle. A general item is in use through its kinds
  (PS-6).
- **D4 · Workflow purposes are classes** under `dmwp:Workflow`, one per `purpose`, and a
  Workflow of one is typed with its class.
- **D5 · Not derivation, not composition.** `derived_from` is version → version history.
  `usesDefinition` places a definition. `kind_of` is item → item meaning; one item may carry
  both `kind_of` and `derived_from`.

## Consequences

- PCQ-10 and `?v a <G>` on the closure find every kind of G. The Workflow chooser groups by
  general item and by purpose class (F97).
- The fit rule (ADR-0032 D7) does not yet read a version's general items; an input typed by an
  item is a follow-up.
- Process ontology 1.1.0 (minor): six new classes and the punning note on `dmwp:Item`.
