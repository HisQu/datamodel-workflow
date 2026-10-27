---
key: w3c2009skos
aliases: ["LIT-019"]
lit_ids: ["LIT-019"]
status: skimmed
relevance: core
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "SKOS labels, definitions and semantic relations"
evidence_scope: "SKOS labels, definitions and semantic relations; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard
tags: ["ontology"]
---
<!-- meta -->
# SKOS Simple Knowledge Organization System Reference

**Alistair Miles, Sean Bechhofer** · W3C; exact Recommendation/Note/draft status retained in fullcitation · 2009

**Full citation:** Alistair Miles and Sean Bechhofer, editors. *SKOS Simple Knowledge Organization System Reference*. W3C Recommendation, 2009-08-18. [Official text](https://www.w3.org/TR/skos-reference/); [dated version](https://www.w3.org/TR/2009/REC-skos-reference-20090818/). Identity/URLs: verified. Claim-support verdict: **yes**.

Primary evidence: [source 1](https://www.w3.org/TR/skos-reference/) · [source 2](https://www.w3.org/TR/2009/REC-skos-reference-20090818/)

Stable key: `w3c2009skos` · LIT aliases: LIT-019 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-019 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-019--skos). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Alistair Miles and Sean Bechhofer, editors. *SKOS Simple Knowledge Organization System Reference*. W3C Recommendation, 2009-08-18. [Official text](https://www.w3.org/TR/skos-reference/); [dated version](https://www.w3.org/TR/2009/REC-skos-reference-20090818/). Identity/URLs: verified. Claim-support verdict: **yes**.

- CL-ONTO-029 — **yes**: `skos:prefLabel`, `skos:altLabel` and definitions are appropriate fields for the report's lexical search. Search behavior and ranking still require an application contract.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

SKOS specifies preferred, alternative and hidden labels, documentation properties including definitions, and semantic relations. Language tags allow multilingual lexical labels. These fields can support candidate discovery, but sharing a label does not establish that two IRIs are equivalent. SKOS broader/narrower relations must not silently become OWL subclass axioms.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

These fields can support candidate discovery, but sharing a label does not establish that two IRIs are equivalent. SKOS broader/narrower relations must not silently become OWL subclass axioms.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-03 — new idea not yet covered.** Search should expose language, matched text/field, term kind and match type, with configurable annotation properties. D-15 currently names labels/IRIs and a smaller set of fields. **Suggestion:** assess alt-label, language and definition coverage while keeping scores explicitly retrieval scores (LIT-018–019).

## Open questions

Evidence gap: These fields can support candidate discovery, but sharing a label does not establish that two IRIs are equivalent. SKOS broader/narrower relations must not silently become OWL subclass axioms.

Reading status: **skimmed**. Coverage: SKOS labels, definitions and semantic relations. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]


## R7/R8 process-vocabulary intake (2026-10-27)

Existing identity and reading fields above are preserved. See [the new audit](../../../literature/r7-r8-process-vocabulary-citation-audit-2026-10-27.md) and the separate R7/R8 report attributions in metadata.
