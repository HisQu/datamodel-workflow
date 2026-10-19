---
key: liu2024latinchange
aliases: ["LIT-161"]
lit_ids: ["LIT-161"]
status: skimmed
relevance: useful
dmw: ["V-3", "D-2", "D-6"]
read: "v1 full text: method and semantic-change evaluation"
evidence_scope: "v1 full text: method and semantic-change evaluation; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["historical-text"]
---
<!-- meta -->
# Comparative Analysis of Static and Contextual Embeddings for Analyzing Semantic Changes in Medieval Latin Charters

**Yifan Liu, Gelila Tilahun, Xinxiang Gao, Qianfeng Wen, Michael Gervers** · arXiv preprint · 2024

**Full citation:** Yifan Liu, Gelila Tilahun, Xinxiang Gao, Qianfeng Wen and Michael Gervers. “Comparative Analysis of Static and Contextual Embeddings for Analyzing Semantic Changes in Medieval Latin Charters.” arXiv:2410.09283v1, **2024-10-11**. Preprint; no publication venue is inferred. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://arxiv.org/abs/2410.09283) · [source 2](https://arxiv.org/html/2410.09283v1)

Stable key: `liu2024latinchange` · LIT aliases: LIT-161 · Area: `historical-text`
<!-- /meta -->

## Claims

Origin: [LIT-161 in the completed audit](../../../literature/historical-text-normalisation.md#lit-161--embeddings-for-semantic-change-in-medieval-latin-charters). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Yifan Liu, Gelila Tilahun, Xinxiang Gao, Qianfeng Wen and Michael Gervers. “Comparative Analysis of Static and Contextual Embeddings for Analyzing Semantic Changes in Medieval Latin Charters.” arXiv:2410.09283v1, **2024-10-11**. Preprint; no publication venue is inferred. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-161 — yes:** Supplemental evidence narrows the report's claim of weak historical-Latin evidence: relevant empirical work exists, but it does not answer the proposed model/index decision directly.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [record](https://arxiv.org/abs/2410.09283) and [v1 full text](https://arxiv.org/html/2410.09283v1) compare static and contextual embeddings using medieval Latin charters from DEEDS. The task is lexical semantic change across periods, not nearest-passage retrieval. Its methods and results show that historical context matters and that contextual representations can help the tested semantic-change analysis. The labelled-word evaluation is small and task-specific. It does not justify selecting a general sentence encoder, applying a fixed equivalence threshold, or assuming abbreviation expansion improves RG extraction.

## For DMW

Design references: `V-3`, `D-2`, `D-6`. Topic: [[Historical text normalisation]].

The task is lexical semantic change across periods, not nearest-passage retrieval. It does not justify selecting a general sentence encoder, applying a fixed equivalence threshold, or assuming abbreviation expansion improves RG extraction.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


| REC-VEC-NORM-06 | **agrees with the design:** tools/skills and their input workflows are versioned and expandable in the main workflow view. | Keep expansion, table construction and any later OCR/Latin-specific methods as separate pinned tools with visible input provenance; consult LIT-160–162 as evaluation leads without treating them as a current-model ranking. |

## Open questions

Evidence gap: The task is lexical semantic change across periods, not nearest-passage retrieval. It does not justify selecting a general sentence encoder, applying a fixed equivalence threshold, or assuming abbreviation expansion improves RG extraction.

Reading status: **skimmed**. Coverage: v1 full text: method and semantic-change evaluation. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
