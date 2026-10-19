---
key: khorshidi2025odke
aliases: ["LIT-009"]
lit_ids: ["LIT-009"]
status: skimmed
relevance: useful
dmw: ["P-11", "D-9", "D-15", "V-8"]
read: "Abstract; deployment evaluation"
evidence_scope: "Abstract; deployment evaluation; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["ontology"]
---
<!-- meta -->
# ODKE+: Ontology-Guided Open-Domain Knowledge Extraction with LLMs

**Samira Khorshidi, Azadeh Nikfarjam, Suprita Shankar, Yisi Sang, Yash Govind, Hyun Jang, Ali Kasgari, Alexis McClimans, Mohamed Soliman, Vishnu Konda, Ahmed Fakhry, Xiaoguang Qi** · arXiv preprint · 2025

**Full citation:** Samira Khorshidi, Azadeh Nikfarjam, Suprita Shankar, Yisi Sang, Yash Govind, Hyun Jang, Ali Kasgari, Alexis McClimans, Mohamed Soliman, Vishnu Konda, Ahmed Fakhry and Xiaoguang Qi. *ODKE+: Ontology-Guided Open-Domain Knowledge Extraction with LLMs*. arXiv:2509.04696, v1 dated 2025-09-04. No later venue verified. [Identity](https://arxiv.org/abs/2509.04696); [full text](https://arxiv.org/html/2509.04696v1). Identity/URLs: verified. Claim-support verdict: **partly**.

Primary evidence: [source 1](https://arxiv.org/abs/2509.04696) · [source 2](https://arxiv.org/html/2509.04696v1)

Stable key: `khorshidi2025odke` · LIT aliases: LIT-009 · Area: `ontology`
<!-- /meta -->

## Claims

Origin: [LIT-009 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-009--odke). Report: [supplied original](../../../2026-10-20-gpt6-pro/ontology-lookup.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Samira Khorshidi, Azadeh Nikfarjam, Suprita Shankar, Yisi Sang, Yash Govind, Hyun Jang, Ali Kasgari, Alexis McClimans, Mohamed Soliman, Vishnu Konda, Ahmed Fakhry and Xiaoguang Qi. *ODKE+: Ontology-Guided Open-Domain Knowledge Extraction with LLMs*. arXiv:2509.04696, v1 dated 2025-09-04. No later venue verified. [Identity](https://arxiv.org/abs/2509.04696); [full text](https://arxiv.org/html/2509.04696v1). Identity/URLs: verified. Claim-support verdict: **partly**.

- CL-ONTO-016 — **yes**: the report accurately reproduces the dynamic-snippet method and the stated scale and precision.
- CL-ONTO-017 — **partly**: these results motivate selective schema context, but do not prove snippets outperform full-schema prompts in DMW. Grounding and post-processing also contribute.

## Numbers

More than nine million Wikipedia pages, 19 million high-confidence facts and 98.8% precision are reported system-level results, not isolated snippet effects.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

ODKE+ generates entity-type-specific ontology snippets and combines extraction with grounding, corroboration and ranking. The paper reports deployment over more than nine million Wikipedia pages and 19 million high-confidence facts at 98.8% precision. These are system-level reported results. They do not isolate the causal effect of snippets or establish precision on historical Latin/German documents. Relevant evidence: abstract and deployment evaluation.

## For DMW

Design references: `P-11`, `D-9`, `D-15`, `V-8`. Topic: [[Ontology lookup]].

They do not isolate the causal effect of snippets or establish precision on historical Latin/German documents.

## Ours vs theirs

They do not isolate the causal effect of snippets or establish precision on historical Latin/German documents.

No source-specific accepted implementation comparison is established here. Read [LIT-009 in the completed audit](../../../literature/kg-agents-and-ontology-retrieval.md#lit-009--odke) and [[Ontology lookup]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: They do not isolate the causal effect of snippets or establish precision on historical Latin/German documents.

Reading status: **skimmed**. Coverage: Abstract; deployment evaluation. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
