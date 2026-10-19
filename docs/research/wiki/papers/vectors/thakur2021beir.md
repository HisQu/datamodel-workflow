---
key: thakur2021beir
aliases: ["LIT-053"]
lit_ids: ["LIT-053"]
status: skimmed
relevance: useful
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Primary preprint record only"
evidence_scope: "Primary preprint record only; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["vectors"]
---
<!-- meta -->
# BEIR: A Heterogenous Benchmark for Zero-shot Evaluation of Information Retrieval Models

**Nandan Thakur, Nils Reimers, Andreas Rücklé, Abhishek Srivastava, Iryna Gurevych** · arXiv preprint · 2021

**Full citation:** Nandan Thakur, Nils Reimers, Andreas Rücklé, Abhishek Srivastava and Iryna Gurevych. “BEIR: A Heterogenous Benchmark for Zero-shot Evaluation of Information Retrieval Models.” arXiv:2104.08663, v4 2021-10-21. Citation follows the primary preprint title. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://arxiv.org/abs/2104.08663)

Stable key: `thakur2021beir` · LIT aliases: LIT-053 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-053 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-053--beir-supplemental-evaluation-foundation). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Nandan Thakur, Nils Reimers, Andreas Rücklé, Abhishek Srivastava and Iryna Gurevych. “BEIR: A Heterogenous Benchmark for Zero-shot Evaluation of Information Retrieval Models.” arXiv:2104.08663, v4 2021-10-21. Citation follows the primary preprint title. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-053 — yes:** The report's contextual premise that general embedding performance needs domain evaluation is consistent with this supplemental evidence. BEIR was added by this audit, not presented as an identifiable original report citation.

## Numbers

18 diverse datasets in the primary preprint; no DMW model ranking.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [primary record](https://arxiv.org/abs/2104.08663) compares retrieval methods across 18 diverse datasets. It finds BM25 a robust baseline and identifies domain-generalisation limits in dense retrieval. This adds an evaluation control to the report's dense-model shortlist: preserve a lexical baseline instead of assuming dense similarity is always best. It does not establish which method wins on DMW data.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

It does not establish which method wins on DMW data.

## Ours vs theirs

It does not establish which method wins on DMW data.

No source-specific accepted implementation comparison is established here. Read [LIT-053 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-053--beir-supplemental-evaluation-foundation) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: It does not establish which method wins on DMW data.

Reading status: **skimmed**. Coverage: Primary preprint record only. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
