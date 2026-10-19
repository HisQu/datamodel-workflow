---
key: sibndsparqlmcp
aliases: ["LIT-007"]
lit_ids: ["LIT-007"]
status: skimmed
relevance: useful
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_documentation
tags: ["ontology"]
---
<!-- meta -->
# SPARQL MCP server

**SIB Swiss Institute of Bioinformatics / `sib-swiss` contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** SIB Swiss Institute of Bioinformatics / `sib-swiss` contributors. *SPARQL MCP server*. Official repository; undated living documentation, retrieved 2026-10-19. No release was pinned in the report or verified here. [Repository and README](https://github.com/sib-swiss/sparql-mcp). Identity/URL: verified. Claim-support verdict: **yes**.

Primary evidence: [source 1](https://github.com/sib-swiss/sparql-mcp)

Stable key: `sibndsparqlmcp` · LIT aliases: LIT-007 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-007 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-007--sib-sparql-mcp-implementation). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** SIB Swiss Institute of Bioinformatics / `sib-swiss` contributors. *SPARQL MCP server*. Official repository; undated living documentation, retrieved 2026-10-19. No release was pinned in the report or verified here. [Repository and README](https://github.com/sib-swiss/sparql-mcp). Identity/URL: verified. Claim-support verdict: **yes**.

- CL-ONTO-014 — **yes**: `access_sparql_resources`, `get_resources_info` and `execute_sparql` have the roles described in the report, including examples and class-schema assistance.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The README documents resource access, endpoint information and query execution as separate tools. This is implementation evidence that discovery and schema assistance can accompany SPARQL execution. It is not a controlled benchmark of tool granularity, nor evidence of DMW performance or authorization behavior.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

It is not a controlled benchmark of tool granularity, nor evidence of DMW performance or authorization behavior.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-01 — agrees with the design.** Processes P-11 already defines iterative lookup as a versioned skill using search, term cards, bounded slices and usage reads. **Suggestion:** test and refine that skill before adding a separate ontology-agent subsystem (LIT-001–007).

## Open questions

Evidence gap: It is not a controlled benchmark of tool granularity, nor evidence of DMW performance or authorization behavior.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
