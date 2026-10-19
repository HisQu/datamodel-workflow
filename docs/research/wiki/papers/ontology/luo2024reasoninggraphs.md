---
key: luo2024reasoninggraphs
aliases: ["LIT-003"]
lit_ids: ["LIT-003"]
status: skimmed
relevance: useful
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "Method description; no complete section inventory supplied"
evidence_scope: "Method description; no complete section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["ontology"]
---
<!-- meta -->
# Reasoning on Graphs: Faithful and Interpretable Large Language Model Reasoning

**Linhao Luo, Yuan-Fang Li, Gholamreza Haffari, Shirui Pan** · ICLR 2024 · 2024

**Full citation:** Linhao Luo, Yuan-Fang Li, Gholamreza Haffari and Shirui Pan. *Reasoning on Graphs: Faithful and Interpretable Large Language Model Reasoning*. ICLR 2024; arXiv v2, 2024-02-24, first submitted 2023-10-02. [Identity](https://arxiv.org/abs/2310.01061); [full text](https://arxiv.org/html/2310.01061v2). Identity/URLs: verified. Claim-support verdict: **yes**.

Primary evidence: [source 1](https://arxiv.org/abs/2310.01061) · [source 2](https://arxiv.org/html/2310.01061v2)

Stable key: `luo2024reasoninggraphs` · LIT aliases: LIT-003 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-003 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-003--reasoning-on-graphs). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Linhao Luo, Yuan-Fang Li, Gholamreza Haffari and Shirui Pan. *Reasoning on Graphs: Faithful and Interpretable Large Language Model Reasoning*. ICLR 2024; arXiv v2, 2024-02-24, first submitted 2023-10-02. [Identity](https://arxiv.org/abs/2310.01061); [full text](https://arxiv.org/html/2310.01061v2). Identity/URLs: verified. Claim-support verdict: **yes**.

- CL-ONTO-007 — **yes**: the report's planning–retrieval–reasoning description and KG-grounded relation-path attribution match the paper.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

RoG generates relation-path plans, retrieves valid graph paths and uses those paths for answer generation. Its approach includes training with KG-derived information. It supports separating planning, retrieval and reasoning. It is not evidence that a training-free DMW ontology skill will reproduce RoG's results, or that graph grounding makes every final interpretation correct.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

It is not evidence that a training-free DMW ontology skill will reproduce RoG's results, or that graph grounding makes every final interpretation correct.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-01 — agrees with the design.** Processes P-11 already defines iterative lookup as a versioned skill using search, term cards, bounded slices and usage reads. **Suggestion:** test and refine that skill before adding a separate ontology-agent subsystem (LIT-001–007).

## Open questions

Evidence gap: It is not evidence that a training-free DMW ontology skill will reproduce RoG's results, or that graph grounding makes every final interpretation correct.

Reading status: **skimmed**. Coverage: Method description; no complete section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-003 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Reuse LIT-003: Linhao Luo, Yuan-Fang Li, Gholamreza Haffari and Shirui Pan. Reasoning on Graphs: Faithful and Interpretable Large Language Model Reasoning. ICLR 2024; arXiv v2, 2024-02-24.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

RoG plans paths, retrieves valid graph paths and reasons over them. It includes training. The report’s fixed-workflow comparison is plausible but does not establish a universal generational replacement or training-free DMW benefit.

### Checks, version and read scope

Primary abstract reopened; original audit’s full method read.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-001"></a>GEM-CL-ONTO-001 | **not verifiable** | §1’s three-generation, field-wide shift is not established by selected examples. No representative trend study was supplied. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-181](https://aclanthology.org/2025.acl-long.468.pdf), [LIT-199](https://proceedings.neurips.cc/paper_files/paper/2025/file/b33ad9d46ab2a23b6783d954121d26e3-Paper-Conference.pdf), [LIT-249](https://jshun.csail.mit.edu/Reknos.pdf), [LIT-002](https://arxiv.org/abs/2305.09645), [LIT-003](https://arxiv.org/abs/2310.01061), [LIT-024](https://arxiv.org/abs/2410.05779), [LIT-025](https://arxiv.org/abs/2404.16130) |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Primary abstract reopened; original audit’s full method read.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Reasoning on Graphs: Faithful and Interpretable Large Language Model Reasoning evidence within [[Ontology lookup]]. The report’s fixed-workflow comparison is plausible but does not establish a universal generational replacement or training-free DMW benefit.

### Ours vs theirs

The report’s fixed-workflow comparison is plausible but does not establish a universal generational replacement or training-free DMW benefit. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The report’s fixed-workflow comparison is plausible but does not establish a universal generational replacement or training-free DMW benefit.

Related source identities: [[jiang2023structgpt|LIT-002]], [[guo2024lightrag|LIT-024]], [[edge2024graphrag|LIT-025]], [[gem180-agentic-tool-knowledge-graphs|LIT-180]], [[gem181-kg-agent|LIT-181]], [[gem199-deliberation-on-priors|LIT-199]], [[gem249-reknos-misidentified-as-a-different-framework|LIT-249]].
