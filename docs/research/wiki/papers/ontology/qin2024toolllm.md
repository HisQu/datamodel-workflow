---
key: qin2024toolllm
aliases: ["LIT-011"]
lit_ids: ["LIT-011"]
status: skimmed
relevance: useful
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "Data-collection and retrieval sections"
evidence_scope: "Data-collection and retrieval sections; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["ontology"]
---
<!-- meta -->
# ToolLLM: Facilitating Large Language Models to Master 16000+ Real-world APIs

**Yujia Qin, Shihao Liang, Yining Ye, Kunlun Zhu, Lan Yan, Yaxi Lu, Yankai Lin, Xin Cong, Xiangru Tang, Bill Qian, Sihan Zhao, Lauren Hong, Runchu Tian, Ruobing Xie, Jie Zhou, Mark Gerstein, Dahai Li, Zhiyuan Liu, Maosong Sun** · ICLR 2024 · 2024

**Full citation:** Yujia Qin, Shihao Liang, Yining Ye, Kunlun Zhu, Lan Yan, Yaxi Lu, Yankai Lin, Xin Cong, Xiangru Tang, Bill Qian, Sihan Zhao, Lauren Hong, Runchu Tian, Ruobing Xie, Jie Zhou, Mark Gerstein, Dahai Li, Zhiyuan Liu and Maosong Sun. *ToolLLM: Facilitating Large Language Models to Master 16000+ Real-world APIs*. ICLR 2024; arXiv v2 dated 2023-10-03, first submitted 2023-07-31. [Identity](https://arxiv.org/abs/2307.16789); [conference paper](https://openreview.net/notes/edits/attachment?id=vBiFw5SoQe&name=pdf). Identity/URLs: verified. Claim-support verdict: **yes**.

Primary evidence: [source 1](https://arxiv.org/abs/2307.16789) · [source 2](https://openreview.net/notes/edits/attachment?id=vBiFw5SoQe&name=pdf)

Stable key: `qin2024toolllm` · LIT aliases: LIT-011 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-011 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-011--toolllm). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Yujia Qin, Shihao Liang, Yining Ye, Kunlun Zhu, Lan Yan, Yaxi Lu, Yankai Lin, Xin Cong, Xiangru Tang, Bill Qian, Sihan Zhao, Lauren Hong, Runchu Tian, Ruobing Xie, Jie Zhou, Mark Gerstein, Dahai Li, Zhiyuan Liu and Maosong Sun. *ToolLLM: Facilitating Large Language Models to Master 16000+ Real-world APIs*. ICLR 2024; arXiv v2 dated 2023-10-03, first submitted 2023-07-31. [Identity](https://arxiv.org/abs/2307.16789); [conference paper](https://openreview.net/notes/edits/attachment?id=vBiFw5SoQe&name=pdf). Identity/URLs: verified. Claim-support verdict: **yes**.

- CL-ONTO-019 — **yes**: the report's API count and retrieval/selection attribution are supported by the data-collection and retrieval sections.

## Numbers

16,464 REST APIs in the study collection; not a required DMW tool-library size.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

ToolLLM constructs tool-use data, trains a model and includes retrieval to select APIs. The API collection contains 16,464 REST APIs. This supports considering retrieval when the tool catalogue is large. It does not show that a small ontology skill requires a tool retriever or that its API-selection results transfer to term selection.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

It does not show that a small ontology skill requires a tool retriever or that its API-selection results transfer to term selection.

## Ours vs theirs

It does not show that a small ontology skill requires a tool retriever or that its API-selection results transfer to term selection.

No source-specific accepted implementation comparison is established here. Read [LIT-011 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-011--toolllm) and [[Ontology lookup]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: It does not show that a small ontology skill requires a tool retriever or that its API-selection results transfer to term selection.

Reading status: **skimmed**. Coverage: Data-collection and retrieval sections. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
