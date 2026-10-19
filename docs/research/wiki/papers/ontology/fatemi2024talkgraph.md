---
key: fatemi2024talkgraph
aliases: ["LIT-008"]
lit_ids: ["LIT-008"]
status: skimmed
relevance: useful
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "Abstract; conclusion; graph-task results"
evidence_scope: "Abstract; conclusion; graph-task results; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["ontology"]
---
<!-- meta -->
# Talk like a Graph: Encoding Graphs for Large Language Models

**Bahare Fatemi, Jonathan Halcrow, Bryan Perozzi** · ICLR 2024 · 2024

**Full citation:** Bahare Fatemi, Jonathan Halcrow and Bryan Perozzi. *Talk like a Graph: Encoding Graphs for Large Language Models*. ICLR 2024; arXiv v1 dated 2023-10-06. [Identity](https://arxiv.org/abs/2310.04560); [full text](https://arxiv.org/html/2310.04560v1); [conference record](https://proceedings.iclr.cc/paper_files/paper/2024/hash/bf72f65f30eedf5d48da6980ee02b589-Abstract-Conference.html). Identity/URLs: verified. Claim-support verdict: **yes**.

Primary evidence: [source 1](https://arxiv.org/abs/2310.04560) · [source 2](https://arxiv.org/html/2310.04560v1) · [source 3](https://proceedings.iclr.cc/paper_files/paper/2024/hash/bf72f65f30eedf5d48da6980ee02b589-Abstract-Conference.html)

Stable key: `fatemi2024talkgraph` · LIT aliases: LIT-008 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-008 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-008--talk-like-a-graph). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Bahare Fatemi, Jonathan Halcrow and Bryan Perozzi. *Talk like a Graph: Encoding Graphs for Large Language Models*. ICLR 2024; arXiv v1 dated 2023-10-06. [Identity](https://arxiv.org/abs/2310.04560); [full text](https://arxiv.org/html/2310.04560v1); [conference record](https://proceedings.iclr.cc/paper_files/paper/2024/hash/bf72f65f30eedf5d48da6980ee02b589-Abstract-Conference.html). Identity/URLs: verified. Claim-support verdict: **yes**.

- CL-ONTO-015 — **yes**: the report's 4.8%–61.8% range appears in the abstract and conclusion. Preserve the authors' percentage wording; do not relabel the whole range as percentage points or as an OWL result.

## Numbers

CL-ONTO-015: authors report 4.8%–61.8% in tested graph tasks. Preserve percentage wording; do not convert the entire range to percentage points.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The authors vary graph-to-text encodings, graph tasks and graph structures. Results show that representation affects graph reasoning and interacts with the task. These experiments concern GraphQA graph tasks. They do not compare JSON ontology cards, Turtle and Manchester representations of equivalent OWL axioms.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

They do not compare JSON ontology cards, Turtle and Manchester representations of equivalent OWL axioms.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-07 — agrees with the design.** Typed JSON envelopes fit the MCP endpoint, and Turtle remains canonical storage in D-9. **Suggestion:** compare equivalent card/triple/Turtle renderings locally; offer Manchester as an optional supported rendering, retaining the source axioms (LIT-008, LIT-014–015, LIT-021).

## Open questions

Evidence gap: They do not compare JSON ontology cards, Turtle and Manchester representations of equivalent OWL axioms.

Reading status: **skimmed**. Coverage: Abstract; conclusion; graph-task results. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
