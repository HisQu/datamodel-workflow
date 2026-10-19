---
key: w3c2014rdfconceptscluster
aliases: ["LIT-020"]
lit_ids: ["LIT-020"]
status: skimmed
relevance: core
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "RDF term/graph model and 1.2 snapshot status"
evidence_scope: "RDF term/graph model and 1.2 snapshot status; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard_cluster
tags: ["ontology"]
---
<!-- meta -->
# RDF 1.1 Concepts and Abstract Syntax / RDF 1.2 Concepts and Abstract Data Model

**Richard Cyganiak, David Wood, Markus Lanthaler** · W3C; exact Recommendation/Note/draft status retained in fullcitation · 2014

**Full citation:** Richard Cyganiak, David Wood and Markus Lanthaler, editors. *RDF 1.1 Concepts and Abstract Syntax*. W3C Recommendation, 2014-02-25. [Official text](https://www.w3.org/TR/rdf11-concepts/). Current-development comparison: Olaf Hartig, Pierre-Antoine Champin and Andy Seaborne, editors; Gregg Kellogg, editor until 2025-09-06. *RDF 1.2 Concepts and Abstract Data Model*. W3C Candidate Recommendation Snapshot, 2026-04-07. [Snapshot](https://www.w3.org/TR/rdf12-concepts/). Identity/URLs: verified. Claim-support verdict: **yes**.

Primary evidence: [source 1](https://www.w3.org/TR/rdf11-concepts/) · [source 2](https://www.w3.org/TR/rdf12-concepts/)

Stable key: `w3c2014rdfconceptscluster` · LIT aliases: LIT-020 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-020 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-020--rdf-concepts-source-cluster). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Richard Cyganiak, David Wood and Markus Lanthaler, editors. *RDF 1.1 Concepts and Abstract Syntax*. W3C Recommendation, 2014-02-25. [Official text](https://www.w3.org/TR/rdf11-concepts/). Current-development comparison: Olaf Hartig, Pierre-Antoine Champin and Andy Seaborne, editors; Gregg Kellogg, editor until 2025-09-06. *RDF 1.2 Concepts and Abstract Data Model*. W3C Candidate Recommendation Snapshot, 2026-04-07. [Snapshot](https://www.w3.org/TR/rdf12-concepts/). Identity/URLs: verified. Claim-support verdict: **yes**.

- CL-ONTO-030 — **yes**: the report's canonical RDF graph and directed triple-array distinction is sound if application cards preserve term types and references. Versioning and authority are DMW policies, not consequences of RDF syntax alone.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

RDF defines graphs as triples whose terms include IRIs, literals and blank nodes. Serialization choices do not replace that abstract data model. The opened RDF 1.2 snapshot remains a Candidate Recommendation and lists RDF 1.1 as the latest Recommendation. This supports retaining explicit version support rather than silently interpreting new RDF features in an existing parser.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

Serialization choices do not replace that abstract data model. This supports retaining explicit version support rather than silently interpreting new RDF features in an existing parser.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-05 — new idea not yet covered.** Relation and direction filters are more precise than the existing depth-based slice. **Suggestion:** evaluate optional filters while preserving complete restriction/list structures and explicit truncation (content D-15; LIT-001, LIT-020).

## Open questions

Evidence gap: Serialization choices do not replace that abstract data model. This supports retaining explicit version support rather than silently interpreting new RDF features in an existing parser.

Reading status: **skimmed**. Coverage: RDF term/graph model and 1.2 snapshot status. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
