---
key: w3c2013sparqlcluster
aliases: ["LIT-017"]
lit_ids: ["LIT-017"]
status: skimmed
relevance: useful
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "Query language and result forms; 1.2 draft status"
evidence_scope: "Query language and result forms; 1.2 draft status; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard_cluster
tags: ["ontology"]
---
<!-- meta -->
# SPARQL 1.1 Query Language / SPARQL 1.2 Query Language

**Steve Harris, Andy Seaborne, Eric Prud'hommeaux** · W3C; exact Recommendation/Note/draft status retained in fullcitation · 2013

**Full citation:** Steve Harris and Andy Seaborne, editors; Eric Prud'hommeaux, previous editor. *SPARQL 1.1 Query Language*. W3C Recommendation, 2013-03-21. [Official text](https://www.w3.org/TR/sparql11-query/). Current-development comparison: Olaf Hartig, Andy Seaborne, Ruben Taelman, Gregory Williams and Thomas Pellissier Tanon, editors. *SPARQL 1.2 Query Language*. W3C Working Draft, 2026-10-11. [Draft](https://www.w3.org/TR/sparql12-query/). Identity/URLs: verified. Claim-support verdict: **yes**.

Primary evidence: [source 1](https://www.w3.org/TR/sparql11-query/) · [source 2](https://www.w3.org/TR/sparql12-query/)

Stable key: `w3c2013sparqlcluster` · LIT aliases: LIT-017 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-017 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-017--sparql-source-cluster). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Steve Harris and Andy Seaborne, editors; Eric Prud'hommeaux, previous editor. *SPARQL 1.1 Query Language*. W3C Recommendation, 2013-03-21. [Official text](https://www.w3.org/TR/sparql11-query/). Current-development comparison: Olaf Hartig, Andy Seaborne, Ruben Taelman, Gregory Williams and Thomas Pellissier Tanon, editors. *SPARQL 1.2 Query Language*. W3C Working Draft, 2026-10-11. [Draft](https://www.w3.org/TR/sparql12-query/). Identity/URLs: verified. Claim-support verdict: **yes**.

- CL-ONTO-027 — **yes**: SPARQL can serve as an internal query mechanism while the LLM uses narrower tools. Nothing in its standard requires exposing arbitrary queries to annotation agents.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

SPARQL defines querying RDF through graph patterns and result forms such as SELECT and ASK. It can implement bounded ontology reads. A syntactically valid query does not ensure the intended entity, relation or completeness of evidence. LIMIT restricts returned solutions; it alone does not guarantee bounded query execution work. The opened 1.2 text remains a draft and identifies 1.1 as the latest Recommendation.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

A syntactically valid query does not ensure the intended entity, relation or completeness of evidence. LIMIT restricts returned solutions; it alone does not guarantee bounded query execution work.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-08 — agrees with the design.** The report's bounded expert/debug SPARQL channel is compatible with the normal MCP surface omitting arbitrary execution. **Suggestion:** retain narrow annotation reads and internal checks; any broader read-only query channel needs a separate reviewed scope and resource bounds (LIT-005, LIT-017).

## Open questions

Evidence gap: A syntactically valid query does not ensure the intended entity, relation or completeness of evidence. LIMIT restricts returned solutions; it alone does not guarantee bounded query execution work.

Reading status: **skimmed**. Coverage: Query language and result forms; 1.2 draft status. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
