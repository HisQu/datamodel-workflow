---
key: ma2025thinkgraph2
aliases: ["LIT-004"]
lit_ids: ["LIT-004"]
status: skimmed
relevance: useful
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "Method; §3.2 joint relation pruning; reported results"
evidence_scope: "Method; §3.2 joint relation pruning; reported results; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["ontology"]
---
<!-- meta -->
# Think-on-Graph 2.0: Deep and Faithful Large Language Model Reasoning with Knowledge-guided Retrieval Augmented Generation

**Shengjie Ma, Chengjin Xu, Xuhui Jiang, Muzhi Li, Huaren Qu, Cehao Yang, Jiaxin Mao, Jian Guo** · ICLR 2025 · 2025

**Full citation:** Shengjie Ma, Chengjin Xu, Xuhui Jiang, Muzhi Li, Huaren Qu, Cehao Yang, Jiaxin Mao and Jian Guo. *Think-on-Graph 2.0: Deep and Faithful Large Language Model Reasoning with Knowledge-guided Retrieval Augmented Generation*. ICLR 2025; arXiv first submitted 2024-07-15, v7 dated 2025-02-10. [Identity](https://arxiv.org/abs/2407.10805); [full text](https://arxiv.org/html/2407.10805v7); [conference paper](https://proceedings.iclr.cc/paper_files/paper/2025/file/830b1abc6d2da85f23d41169fa44d185-Paper-Conference.pdf). Identity/URLs: verified. Claim-support verdict: **yes**.

Primary evidence: [source 1](https://arxiv.org/abs/2407.10805) · [source 2](https://arxiv.org/html/2407.10805v7) · [source 3](https://proceedings.iclr.cc/paper_files/paper/2025/file/830b1abc6d2da85f23d41169fa44d185-Paper-Conference.pdf)

Stable key: `ma2025thinkgraph2` · LIT aliases: LIT-004 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-004 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-004--think-on-graph-20). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Shengjie Ma, Chengjin Xu, Xuhui Jiang, Muzhi Li, Huaren Qu, Cehao Yang, Jiaxin Mao and Jian Guo. *Think-on-Graph 2.0: Deep and Faithful Large Language Model Reasoning with Knowledge-guided Retrieval Augmented Generation*. ICLR 2025; arXiv first submitted 2024-07-15, v7 dated 2025-02-10. [Identity](https://arxiv.org/abs/2407.10805); [full text](https://arxiv.org/html/2407.10805v7); [conference paper](https://proceedings.iclr.cc/paper_files/paper/2025/file/830b1abc6d2da85f23d41169fa44d185-Paper-Conference.pdf). Identity/URLs: verified. Claim-support verdict: **yes**.

- CL-ONTO-008 — **yes**: the report correctly attributes coupled retrieval, sufficiency checking and six-of-seven reported best results with GPT-3.5 to ToG-2.
- CL-ONTO-009 — **yes**: §3.2's joint relation pruning reduces API calls; batching can also enlarge the prompt. The report's claim that batching is DMW's most important optimization remains an inference.

## Numbers

CL-ONTO-008: six of seven reported best results with GPT-3.5 in the paper comparison; no DMW estimate.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

ToG-2 alternates graph and document retrieval. Retrieved documents help select graph entities, while graph entities guide document retrieval. It also batches relation selection across topic entities to reduce API calls. This supports testing a hybrid when text contains needed evidence beyond the graph. Its coupled retrieval is more elaborate than the report's proposed small term-metadata index.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

ToG-2 alternates graph and document retrieval. Retrieved documents help select graph entities, while graph entities guide document retrieval. It also batches relation selection across topic entities to reduce API calls. This supports testing a hybrid when text contains needed evidence beyond the graph. Its coupled retrieval is more elaborate than the report's proposed small term-metadata index.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-ONTO-01 — agrees with the design.** Processes P-11 already defines iterative lookup as a versioned skill using search, term cards, bounded slices and usage reads. **Suggestion:** test and refine that skill before adding a separate ontology-agent subsystem (LIT-001–007).

- **REC-ONTO-04 — agrees with the design.** Batched `read_term_cards` already fits P-11 and the report's candidate comparison. **Suggestion:** expose selective detail and configurable batch/result limits; measure end-to-end savings rather than freeze the report's eight-card and token estimates (LIT-004, CL-ONTO-041).

## Open questions

Evidence gap: ToG-2 alternates graph and document retrieval. Retrieved documents help select graph entities, while graph entities guide document retrieval. It also batches relation selection across topic entities to reduce API calls. This supports testing a hybrid when text contains needed evidence beyond the graph. Its coupled retrieval is more elaborate than the report's proposed small term-metadata index.

Reading status: **skimmed**. Coverage: Method; §3.2 joint relation pruning; reported results. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-004 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Reuse LIT-004: Shengjie Ma, Chengjin Xu, Xuhui Jiang, Muzhi Li, Huaren Qu, Cehao Yang, Jiaxin Mao and Jian Guo. Think-on-Graph 2.0. ICLR 2025; arXiv:2407.10805. Report cites v1 (2024-07-15), with an earlier title, as well as the latest abstract; original audit pins v7 (2025-02-10).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

This is the same evolving work, not a new source identity. It couples graph and text retrieval. That hybrid is materially different from rejecting retrieval or proving all graph constraints should be handled through seven fixed tools.

### Checks, version and read scope

Exact cited v1 HTML and abstract opened; alphaXiv failed in web tool but direct route returned its summary.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-090"></a>GEM-CL-ONTO-090 | **partly** | ToG reports six-of-nine best results; both ToG-2 revisions couple graph/text retrieval. None proves all vector retrieval fails on formal constraints. | [LIT-001](https://arxiv.org/abs/2307.07697), [LIT-004](https://arxiv.org/abs/2407.10805), [LIT-253](https://arxiv.org/html/2407.10805v1) |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Exact cited v1 HTML and abstract opened; alphaXiv failed in web tool but direct route returned its summary.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Think-on-Graph 2.0: Deep and Faithful Large Language Model Reasoning with Knowledge-guided Retrieval Augmented Generation evidence within [[Ontology lookup]]. This is the same evolving work, not a new source identity.

### Ours vs theirs

This is the same evolving work, not a new source identity. That hybrid is materially different from rejecting retrieval or proving all graph constraints should be handled through seven fixed tools. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? This is the same evolving work, not a new source identity. That hybrid is materially different from rejecting retrieval or proving all graph constraints should be handled through seven fixed tools.

Related source identities: [[sun2024thinkgraph|LIT-001]], [[gem253-think-on-graph-2-0-original-revision|LIT-253]].
