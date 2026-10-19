---
key: mcp2025structuredtools
aliases: ["LIT-021"]
lit_ids: ["LIT-021"]
status: skimmed
relevance: useful
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "Versioned tools specification: structured results"
evidence_scope: "Versioned tools specification: structured results; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard
tags: ["ontology"]
---
<!-- meta -->
# Model Context Protocol specification: Tools

**Model Context Protocol maintainers** · Model Context Protocol; exact revision retained in fullcitation · 2025

**Full citation:** Model Context Protocol maintainers. *Model Context Protocol specification: Tools*, protocol version 2025-11-25. Official versioned specification; no individual author list stated. [Tools specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools). Identity/URL: verified. Claim-support verdict: **partly**.

Primary evidence: [source 1](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)

Stable key: `mcp2025structuredtools` · LIT aliases: LIT-021 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-021 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-021--mcp-structured-tools). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Model Context Protocol maintainers. *Model Context Protocol specification: Tools*, protocol version 2025-11-25. Official versioned specification; no individual author list stated. [Tools specification](https://modelcontextprotocol.io/specification/2025-11-25/server/tools). Identity/URL: verified. Claim-support verdict: **partly**.

- CL-ONTO-031 — **yes**: compact typed JSON responses fit MCP's structured-result mechanism and DMW's existing endpoint contract.
- CL-ONTO-032 — **partly**: the report's framing of JSON as the best default is implementation advice, not an empirical consequence of MCP or a demonstrated ranking of formats.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

MCP tools have declared input schemas and may declare output schemas. Structured results use `structuredContent`; for compatibility, a serialized text copy is recommended. Server-produced structured data is distinct from model-generated structured output. The protocol enables typed JSON cards, but does not determine ontology semantics or prove their superiority. This is the protocol reference to use over simplified descriptions in research papers.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

The protocol enables typed JSON cards, but does not determine ontology semantics or prove their superiority.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-07 — agrees with the design.** Typed JSON envelopes fit the MCP endpoint, and Turtle remains canonical storage in D-9. **Suggestion:** compare equivalent card/triple/Turtle renderings locally; offer Manchester as an optional supported rendering, retaining the source axioms (LIT-008, LIT-014–015, LIT-021).

## Open questions

Evidence gap: The protocol enables typed JSON cards, but does not determine ontology semantics or prove their superiority.

Reading status: **skimmed**. Coverage: Versioned tools specification: structured results. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
