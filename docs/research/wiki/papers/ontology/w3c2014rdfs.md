---
key: w3c2014rdfs
aliases: ["LIT-018"]
lit_ids: ["LIT-018"]
status: skimmed
relevance: core
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "RDFS vocabulary and domain/range semantics"
evidence_scope: "RDFS vocabulary and domain/range semantics; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard
tags: ["ontology"]
---
<!-- meta -->
# RDF Schema 1.1

**Dan Brickley, R. V. Guha** · W3C; exact Recommendation/Note/draft status retained in fullcitation · 2014

**Full citation:** Dan Brickley and R. V. Guha, editors. *RDF Schema 1.1*. W3C Recommendation, 2014-02-25; document-status correction 2023-12-01. [Official text](https://www.w3.org/TR/rdf-schema/); [dated version](https://www.w3.org/TR/2014/REC-rdf-schema-20140225/). Identity/URLs: verified. Claim-support verdict: **yes**.

Primary evidence: [source 1](https://www.w3.org/TR/rdf-schema/) · [source 2](https://www.w3.org/TR/2014/REC-rdf-schema-20140225/)

Stable key: `w3c2014rdfs` · LIT aliases: LIT-018 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-018 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-018--rdf-schema). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Dan Brickley and R. V. Guha, editors. *RDF Schema 1.1*. W3C Recommendation, 2014-02-25; document-status correction 2023-12-01. [Official text](https://www.w3.org/TR/rdf-schema/); [dated version](https://www.w3.org/TR/2014/REC-rdf-schema-20140225/). Identity/URLs: verified. Claim-support verdict: **yes**.

- CL-ONTO-028 — **yes**: the report's use of `rdfs:label`, subclass links, domain and range is grounded in this vocabulary. A list of relevant properties must not be presented as an exhaustive permission list.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

RDFS defines class, property, subclass, subproperty, domain, range, label and comment vocabulary. Domain and range statements have inferential meaning. Multiple domains do not create a union of alternatives. RDFS labels provide human-readable strings rather than globally unique term identity. These details matter when an ontology card lists several domains or when lexical matching selects a candidate.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

Multiple domains do not create a union of alternatives. RDFS labels provide human-readable strings rather than globally unique term identity.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-03 — new idea not yet covered.** Search should expose language, matched text/field, term kind and match type, with configurable annotation properties. D-15 currently names labels/IRIs and a smaller set of fields. **Suggestion:** assess alt-label, language and definition coverage while keeping scores explicitly retrieval scores (LIT-018–019).

- **REC-ONTO-06 — new idea not yet covered.** Property cards can explain relevance through explicit domain, inherited axioms, restrictions and shape paths. **Suggestion:** report the basis and asserted/inferred provenance; never describe the list as a closed list of allowed properties (LIT-013, LIT-016, LIT-018).

## Open questions

Evidence gap: Multiple domains do not create a union of alternatives. RDFS labels provide human-readable strings rather than globally unique term identity.

Reading status: **skimmed**. Coverage: RDFS vocabulary and domain/range semantics. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
