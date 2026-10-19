---
key: malkov2016hnsw
aliases: ["LIT-047"]
lit_ids: ["LIT-047"]
status: skimmed
relevance: useful
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Primary preprint record and abstract only"
evidence_scope: "Primary preprint record and abstract only; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["vectors"]
---
<!-- meta -->
# Efficient and robust approximate nearest neighbor search using Hierarchical Navigable Small World graphs

**Yu. A. Malkov, D. A. Yashunin** · arXiv preprint · 2016

**Full citation:** Yu. A. Malkov and D. A. Yashunin. “Efficient and robust approximate nearest neighbor search using Hierarchical Navigable Small World graphs.” arXiv:1603.09320, 2016 preprint. Author initials follow the primary record; no expanded names or later journal metadata are guessed here. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://arxiv.org/abs/1603.09320)

Stable key: `malkov2016hnsw` · LIT aliases: LIT-047 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-047 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-047--original-hnsw-method). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Yu. A. Malkov and D. A. Yashunin. “Efficient and robust approximate nearest neighbor search using Hierarchical Navigable Small World graphs.” arXiv:1603.09320, 2016 preprint. Author initials follow the primary record; no expanded names or later journal metadata are guessed here. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-047 — yes:** HNSW is an approximate graph-search method, as the report assumes. Supplemental method identity; the report's exact/ANN crossover and filtered-recall predictions remain unverified.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [primary preprint record](https://arxiv.org/abs/1603.09320) describes a multilayer proximity graph for approximate nearest-neighbour search. This establishes the meaning of HNSW in the report. It does not establish hierarchical document semantics: graph levels organise search, whereas DMW's parent/child paths organise documents. They are different hierarchies. Nor does the original method guarantee recall under arbitrary metadata filters or specific laptop memory budgets.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

It does not establish hierarchical document semantics: graph levels organise search, whereas DMW's parent/child paths organise documents. They are different hierarchies.

## Ours vs theirs

It does not establish hierarchical document semantics: graph levels organise search, whereas DMW's parent/child paths organise documents. They are different hierarchies.

No source-specific accepted implementation comparison is established here. Read [LIT-047 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-047--original-hnsw-method) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: It does not establish hierarchical document semantics: graph levels organise search, whereas DMW's parent/child paths organise documents. They are different hierarchies.

Reading status: **skimmed**. Coverage: Primary preprint record and abstract only. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
