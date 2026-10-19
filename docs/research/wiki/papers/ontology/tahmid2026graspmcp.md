---
key: tahmid2026graspmcp
aliases: ["LIT-005"]
lit_ids: ["LIT-005"]
status: skimmed
relevance: useful
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "§§3–5; Tables 2–3"
evidence_scope: "§§3–5; Tables 2–3; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["ontology"]
---
<!-- meta -->
# From Transport to Grounding: Designing MCP Connectors for Reliable SPARQL Querying by LLMs

**Talha Tahmid, Humera Sabir, Ashraf Aboulnaga** · VLDB 2026 Workshop: Tabular Data Analysis (TaDA) · 2026

**Full citation:** Talha Tahmid, Humera Sabir and Ashraf Aboulnaga. *From Transport to Grounding: Designing MCP Connectors for Reliable SPARQL Querying by LLMs*. VLDB 2026 Workshop: Tabular Data Analysis (TaDA), nine-page workshop paper. No revision number or exact publication day is stated in the opened PDF. [Paper](https://tabular-data-analysis.github.io/tada2026/papers/TaDA26_10.pdf). Identity/URL: verified. Claim-support verdict: **partly**.

Primary evidence: [source 1](https://tabular-data-analysis.github.io/tada2026/papers/TaDA26_10.pdf)

Stable key: `tahmid2026graspmcp` · LIT aliases: LIT-005 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-005 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-005--grasp-mcp). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Talha Tahmid, Humera Sabir and Ashraf Aboulnaga. *From Transport to Grounding: Designing MCP Connectors for Reliable SPARQL Querying by LLMs*. VLDB 2026 Workshop: Tabular Data Analysis (TaDA), nine-page workshop paper. No revision number or exact publication day is stated in the opened PDF. [Paper](https://tabular-data-analysis.github.io/tada2026/papers/TaDA26_10.pdf). Identity/URL: verified. Claim-support verdict: **partly**.

- CL-ONTO-010 — **yes**: execution-only MCP underperforms no MCP on QAWiki; the designed connector reports a 15-percentage-point exact-match gain for its main model configuration.
- CL-ONTO-011 — **yes**: the GPT-5 experiment reports 94.6% execution success and 37.4% exact match. Technical success is not semantic accuracy.
- CL-ONTO-012 — **partly**: the report uses this to argue against free SPARQL as a normal annotation tool. That is reasonable DMW advice, but the paper tests grounded SPARQL tools, not the report's six ontology tools or an OWL annotator.

## Numbers

CL-ONTO-010–011: 15 percentage points exact-match gain in the main QAWiki setting; GPT-5 execution success 94.6% versus exact match 37.4%. Rhea uses an LLM judge.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

GraSP-MCP decomposes SPARQL work into entity search, property search, schema inspection, validated execution and error repair. It rejects identifiers that were not grounded in the session. Its QAWiki experiments support this connector design; the Rhea comparison uses an LLM judge rather than gold answer sets. It still exposes SPARQL execution. Its results support grounding before execution, rather than a universal ban on query tools. Relevant evidence: §§3–5 and Tables 2–3.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

It rejects identifiers that were not grounded in the session. Its QAWiki experiments support this connector design; the Rhea comparison uses an LLM judge rather than gold answer sets. Its results support grounding before execution, rather than a universal ban on query tools.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-01 — agrees with the design.** Processes P-11 already defines iterative lookup as a versioned skill using search, term cards, bounded slices and usage reads. **Suggestion:** test and refine that skill before adding a separate ontology-agent subsystem (LIT-001–007).

- **REC-ONTO-08 — agrees with the design.** The report's bounded expert/debug SPARQL channel is compatible with the normal MCP surface omitting arbitrary execution. **Suggestion:** retain narrow annotation reads and internal checks; any broader read-only query channel needs a separate reviewed scope and resource bounds (LIT-005, LIT-017).

## Open questions

Evidence gap: It rejects identifiers that were not grounded in the session. Its QAWiki experiments support this connector design; the Rhea comparison uses an LLM judge rather than gold answer sets. Its results support grounding before execution, rather than a universal ban on query tools.

Reading status: **skimmed**. Coverage: §§3–5; Tables 2–3. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
