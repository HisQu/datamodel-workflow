---
key: liu2022examples
aliases: ["LIT-049"]
lit_ids: ["LIT-049"]
status: skimmed
relevance: useful
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Paper method and reported task comparisons"
evidence_scope: "Paper method and reported task comparisons; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["vectors"]
---
<!-- meta -->
# What Makes Good In-Context Examples for GPT-3?

**Jiachang Liu, Dinghan Shen, Yizhe Zhang, Bill Dolan, Lawrence Carin, Weizhu Chen** · DeeLIO 2022, ACL · 2022

**Full citation:** Jiachang Liu, Dinghan Shen, Yizhe Zhang, Bill Dolan, Lawrence Carin and Weizhu Chen. “What Makes Good In-Context Examples for GPT-3?” DeeLIO 2022, ACL, pp. 100–114, May 2022. DOI: 10.18653/v1/2022.deelio-1.10. Earlier preprint: arXiv:2101.06804, 2021. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://aclanthology.org/2022.deelio-1.10/) · [source 2](https://aclanthology.org/2022.deelio-1.10.pdf)

Stable key: `liu2022examples` · LIT aliases: LIT-049 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-049 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-049--similarity-based-in-context-example-selection). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Jiachang Liu, Dinghan Shen, Yizhe Zhang, Bill Dolan, Lawrence Carin and Weizhu Chen. “What Makes Good In-Context Examples for GPT-3?” DeeLIO 2022, ACL, pp. 100–114, May 2022. DOI: 10.18653/v1/2022.deelio-1.10. Earlier preprint: arXiv:2101.06804, 2021. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-049 — yes:** The report's attribution that similarity retrieval beat random selection in these experiments is supported. A universal “similarity always beats random” claim would exceed the evidence.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [publisher record](https://aclanthology.org/2022.deelio-1.10/) and [paper](https://aclanthology.org/2022.deelio-1.10.pdf) compare semantically retrieved demonstrations with random examples across several understanding and generation tasks. Retrieval improves the tested GPT-3 results; task-related encoder fine-tuning can help further. The algorithm selects nearest examples before constructing the prompt. Results depend on tasks, encoders and example pools. They do not prove a fixed improvement for modern models extracting historical regests.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

They do not prove a fixed improvement for modern models extracting historical regests.

## Ours vs theirs

They do not prove a fixed improvement for modern models extracting historical regests.

No source-specific accepted implementation comparison is established here. Read [LIT-049 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-049--similarity-based-in-context-example-selection) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: They do not prove a fixed improvement for modern models extracting historical regests.

Reading status: **skimmed**. Coverage: Paper method and reported task comparisons. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
