---
key: w3c2014turtle
aliases: ["LIT-014"]
lit_ids: ["LIT-014"]
status: skimmed
relevance: core
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "Turtle syntax specification"
evidence_scope: "Turtle syntax specification; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard
tags: ["ontology"]
---
<!-- meta -->
# RDF 1.1 Turtle: Terse RDF Triple Language

**David Beckett, Tim Berners-Lee, Eric Prud'hommeaux, Gavin Carothers** · W3C; exact Recommendation/Note/draft status retained in fullcitation · 2014

**Full citation:** David Beckett, Tim Berners-Lee, Eric Prud'hommeaux and Gavin Carothers, authors; Eric Prud'hommeaux and Gavin Carothers, editors. *RDF 1.1 Turtle: Terse RDF Triple Language*. W3C Recommendation, 2014-02-25. [Official text](https://www.w3.org/TR/turtle/); [dated version](https://www.w3.org/TR/2014/REC-turtle-20140225/). Identity/URLs: verified. Claim-support verdict: **yes**.

Primary evidence: [source 1](https://www.w3.org/TR/turtle/) · [source 2](https://www.w3.org/TR/2014/REC-turtle-20140225/)

Stable key: `w3c2014turtle` · LIT aliases: LIT-014 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-014 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-014--rdf-turtle). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** David Beckett, Tim Berners-Lee, Eric Prud'hommeaux and Gavin Carothers, authors; Eric Prud'hommeaux and Gavin Carothers, editors. *RDF 1.1 Turtle: Terse RDF Triple Language*. W3C Recommendation, 2014-02-25. [Official text](https://www.w3.org/TR/turtle/); [dated version](https://www.w3.org/TR/2014/REC-turtle-20140225/). Identity/URLs: verified. Claim-support verdict: **yes**.

- CL-ONTO-023 — **yes**: the report's description of Turtle as a compact serialization capable of expressing a complete RDF graph matches the specification.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Turtle is a compact textual RDF graph syntax. It preserves triples, IRIs, literals, blank nodes and lists when parsed correctly. It is appropriate for exact RDF exchange and auditing. Its standard does not prescribe a model-facing format or compare token counts. The report's choice to request Turtle only when needed is a design preference, compatible with retaining it as DMW's canonical stored representation.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

Its standard does not prescribe a model-facing format or compare token counts. The report's choice to request Turtle only when needed is a design preference, compatible with retaining it as DMW's canonical stored representation.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-07 — agrees with the design.** Typed JSON envelopes fit the MCP endpoint, and Turtle remains canonical storage in D-9. **Suggestion:** compare equivalent card/triple/Turtle renderings locally; offer Manchester as an optional supported rendering, retaining the source axioms (LIT-008, LIT-014–015, LIT-021).

## Open questions

Evidence gap: Its standard does not prescribe a model-facing format or compare token counts. The report's choice to request Turtle only when needed is a design preference, compatible with retaining it as DMW's canonical stored representation.

Reading status: **skimmed**. Coverage: Turtle syntax specification. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
