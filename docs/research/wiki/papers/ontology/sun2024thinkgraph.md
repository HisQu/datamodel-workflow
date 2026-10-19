---
key: sun2024thinkgraph
aliases: ["LIT-001"]
lit_ids: ["LIT-001"]
status: skimmed
relevance: useful
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "§2.1.3; §3.2.3; Tables 4–5; Appendix B.2.1"
evidence_scope: "§2.1.3; §3.2.3; Tables 4–5; Appendix B.2.1; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["ontology"]
---
<!-- meta -->
# Think-on-Graph: Deep and Responsible Reasoning of Large Language Model on Knowledge Graph

**Jiashuo Sun, Chengjin Xu, Lumingyuan Tang, Saizhuo Wang, Chen Lin, Yeyun Gong, Lionel M. Ni, Heung-Yeung Shum, Jian Guo** · ICLR 2024 · 2024

**Full citation:** Jiashuo Sun, Chengjin Xu, Lumingyuan Tang, Saizhuo Wang, Chen Lin, Yeyun Gong, Lionel M. Ni, Heung-Yeung Shum and Jian Guo. *Think-on-Graph: Deep and Responsible Reasoning of Large Language Model on Knowledge Graph*. ICLR 2024; arXiv first submitted 2023-07-15, v6 dated 2024-03-24. [Identity](https://arxiv.org/abs/2307.07697); [full text](https://arxiv.org/html/2307.07697v6). Identity/URLs: verified. Claim-support verdict: **yes**.

Primary evidence: [source 1](https://arxiv.org/abs/2307.07697) · [source 2](https://arxiv.org/html/2307.07697v6)

Stable key: `sun2024thinkgraph` · LIT aliases: LIT-001 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-001 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-001--think-on-graph). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Jiashuo Sun, Chengjin Xu, Lumingyuan Tang, Saizhuo Wang, Chen Lin, Yeyun Gong, Lionel M. Ni, Heung-Yeung Shum and Jian Guo. *Think-on-Graph: Deep and Responsible Reasoning of Large Language Model on Knowledge Graph*. ICLR 2024; arXiv first submitted 2023-07-15, v6 dated 2024-03-24. [Identity](https://arxiv.org/abs/2307.07697); [full text](https://arxiv.org/html/2307.07697v6). Identity/URLs: verified. Claim-support verdict: **yes**.

- CL-ONTO-001 — **yes**: the report attributes iterative exploration and an evidence-sufficiency stop to ToG.
- CL-ONTO-002 — **yes**: Table 4 gives WebQSP triples/sequences/sentences 76.2/73.2/73.0 and CWQ 58.8/57.2/58.6.
- CL-ONTO-003 — **yes**: maximum calls are `2ND+D+1`; width/depth three gives 22; reported means span 7.6–14.3.
- CL-ONTO-004 — **yes**: gains diminish beyond depth three in these datasets; BM25/SentenceBERT pruning reduces calls and accuracy. Neither finding sets a universal ontology depth.

## Numbers

CL-ONTO-002–004 retain the checked Table 4 scores, call bound and reported means. Scope: WebQSP/CWQ, beam width/depth three; no DMW benchmark.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The paper treats an LLM as an agent that searches relations and entities through a bounded beam search. It checks whether retrieved paths suffice after each round. Its KG question-answering experiments support iterative access and show a cost–accuracy tradeoff. These are experiments over factual KGs, not OWL TBox annotation tests. Relevant evidence: §2.1.3, §3.2.3, Tables 4–5 and Appendix B.2.1.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

These are experiments over factual KGs, not OWL TBox annotation tests.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-01 — agrees with the design.** Processes P-11 already defines iterative lookup as a versioned skill using search, term cards, bounded slices and usage reads. **Suggestion:** test and refine that skill before adding a separate ontology-agent subsystem (LIT-001–007).

- **REC-ONTO-05 — new idea not yet covered.** Relation and direction filters are more precise than the existing depth-based slice. **Suggestion:** evaluate optional filters while preserving complete restriction/list structures and explicit truncation (content D-15; LIT-001, LIT-020).

## Open questions

Evidence gap: These are experiments over factual KGs, not OWL TBox annotation tests.

Reading status: **skimmed**. Coverage: §2.1.3; §3.2.3; Tables 4–5; Appendix B.2.1. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-001 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Reuse LIT-001 in ../kg-agents-and-ontology-retrieval.md: Jiashuo Sun, Chengjin Xu, Lumingyuan Tang, Saizhuo Wang, Chen Lin, Yeyun Gong, Lionel M. Ni, Heung-Yeung Shum and Jian Guo. Think-on-Graph. ICLR 2024; arXiv:2307.07697, v6 2024-03-24.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The identity is unchanged. Gemini’s new field-wide claims exceed a study of iterative KGQA. Reported best results on six of nine benchmarks do not demonstrate that all vector retrieval fails on formal constraints.

### Checks, version and read scope

Primary identity reopened; original audit’s full method/results already read.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-090"></a>GEM-CL-ONTO-090 | **partly** | ToG reports six-of-nine best results; both ToG-2 revisions couple graph/text retrieval. None proves all vector retrieval fails on formal constraints. | [LIT-001](https://arxiv.org/abs/2307.07697), [LIT-004](https://arxiv.org/abs/2407.10805), [LIT-253](https://arxiv.org/html/2407.10805v1) |

### Numbers and setup limits

Reported best results on six of nine benchmarks do not demonstrate that all vector retrieval fails on formal constraints.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Think-on-Graph: Deep and Responsible Reasoning of Large Language Model on Knowledge Graph evidence within [[Ontology lookup]]. The identity is unchanged.

### Ours vs theirs

Reported best results on six of nine benchmarks do not demonstrate that all vector retrieval fails on formal constraints. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Reported best results on six of nine benchmarks do not demonstrate that all vector retrieval fails on formal constraints.

Related source identities: [[ma2025thinkgraph2|LIT-004]], [[gem253-think-on-graph-2-0-original-revision|LIT-253]].
