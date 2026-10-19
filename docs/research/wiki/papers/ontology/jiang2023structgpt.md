---
key: jiang2023structgpt
aliases: ["LIT-002"]
lit_ids: ["LIT-002"]
status: skimmed
relevance: useful
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "Interfaces and method sections; §4.5 error analysis"
evidence_scope: "Interfaces and method sections; §4.5 error analysis; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["ontology"]
---
<!-- meta -->
# StructGPT: A General Framework for Large Language Model to Reason over Structured Data

**Jinhao Jiang, Kun Zhou, Zican Dong, Keming Ye, Wayne Xin Zhao, Ji-Rong Wen** · EMNLP 2023 · 2023

**Full citation:** Jinhao Jiang, Kun Zhou, Zican Dong, Keming Ye, Wayne Xin Zhao and Ji-Rong Wen. *StructGPT: A General Framework for Large Language Model to Reason over Structured Data*. EMNLP 2023; arXiv v2, 2023-10-23, first submitted 2023-05-16. [Identity](https://arxiv.org/abs/2305.09645); [full text](https://arxiv.org/html/2305.09645v2). Identity/URLs: verified. Claim-support verdict: **yes**.

Primary evidence: [source 1](https://arxiv.org/abs/2305.09645) · [source 2](https://arxiv.org/html/2305.09645v2)

Stable key: `jiang2023structgpt` · LIT aliases: LIT-002 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-002 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-002--structgpt). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Jinhao Jiang, Kun Zhou, Zican Dong, Keming Ye, Wayne Xin Zhao and Ji-Rong Wen. *StructGPT: A General Framework for Large Language Model to Reason over Structured Data*. EMNLP 2023; arXiv v2, 2023-10-23, first submitted 2023-05-16. [Identity](https://arxiv.org/abs/2305.09645); [full text](https://arxiv.org/html/2305.09645v2). Identity/URLs: verified. Claim-support verdict: **yes**.

- CL-ONTO-005 — **yes**: the report attributes improved structured-data reasoning and iterative interfaces to StructGPT.
- CL-ONTO-006 — **yes**: 74% of the analyzed WebQSP errors are selection errors. This is an error-analysis proportion, not the failure rate of all WebQSP questions or a DMW estimate.

## Numbers

CL-ONTO-006: 74% of analysed WebQSP errors were selection errors. This is an error-analysis share, not overall question failure.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

StructGPT separates specialized data-reading interfaces from language-model reasoning. Its iterative reading-then-reasoning procedure covers KGs, tables and databases. The KG procedure reads candidate relations before collecting relevant triples. The study supports task-specific interfaces and better selection, but does not establish the exact tool count or API names DMW should use. Relevant evidence: interfaces/method sections and §4.5 error analysis.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

The study supports task-specific interfaces and better selection, but does not establish the exact tool count or API names DMW should use.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-01 — agrees with the design.** Processes P-11 already defines iterative lookup as a versioned skill using search, term cards, bounded slices and usage reads. **Suggestion:** test and refine that skill before adding a separate ontology-agent subsystem (LIT-001–007).

## Open questions

Evidence gap: The study supports task-specific interfaces and better selection, but does not establish the exact tool count or API names DMW should use.

Reading status: **skimmed**. Coverage: Interfaces and method sections; §4.5 error analysis. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-002 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Reuse LIT-002: Jinhao Jiang, Kun Zhou, Zican Dong, Keming Ye, Wayne Xin Zhao and Ji-Rong Wen. StructGPT: A General Framework for Large Language Model to Reason over Structured Data. EMNLP 2023; arXiv v2, 2023-10-23.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

StructGPT already uses iterative reading and reasoning through specialized interfaces. It is not simply a static ontology-subgraph preload. Its fixed interaction design is a narrower distinction than the report’s historical dichotomy.

### Checks, version and read scope

Primary abstract reopened; original audit’s full-text method/results read.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-001"></a>GEM-CL-ONTO-001 | **not verifiable** | §1’s three-generation, field-wide shift is not established by selected examples. No representative trend study was supplied. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf), [LIT-199](https://proceedings.neurips.cc/paper_files/paper/2025/file/b33ad9d46ab2a23b6783d954121d26e3-Paper-Conference.pdf), [LIT-249](https://jshun.csail.mit.edu/Reknos.pdf), [LIT-002](https://arxiv.org/abs/2305.09645), [LIT-003](https://arxiv.org/abs/2310.01061), [LIT-024](https://arxiv.org/abs/2410.05779), [LIT-025](https://arxiv.org/abs/2404.16130) |
| <a id="gem-cl-onto-049"></a>GEM-CL-ONTO-049 | **no** | Citation 4 is ReKnoS, not StructGPT; citation 38 is Deliberation on Priors, not the original ToG paper. The supplied identities must not be swapped. | [LIT-249](https://jshun.csail.mit.edu/Reknos.pdf), [LIT-199](https://proceedings.neurips.cc/paper_files/paper/2025/file/b33ad9d46ab2a23b6783d954121d26e3-Paper-Conference.pdf) |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Primary abstract reopened; original audit’s full-text method/results read.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for StructGPT: A General Framework for Large Language Model to Reason over Structured Data evidence within [[Ontology lookup]]. Its fixed interaction design is a narrower distinction than the report’s historical dichotomy.

### Ours vs theirs

It is not simply a static ontology-subgraph preload. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It is not simply a static ontology-subgraph preload.

Related source identities: [[luo2024reasoninggraphs|LIT-003]], [[guo2024lightrag|LIT-024]], [[edge2024graphrag|LIT-025]], [[gem180-agentic-tool-knowledge-graphs|LIT-180]], [[gem181-kg-agent|LIT-181]], [[gem199-deliberation-on-priors|LIT-199]], [[gem249-reknos-misidentified-as-a-different-framework|LIT-249]].
