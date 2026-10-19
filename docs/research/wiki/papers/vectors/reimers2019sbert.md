---
key: reimers2019sbert
aliases: ["LIT-030"]
lit_ids: ["LIT-030"]
status: skimmed
relevance: core
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Abstract and method"
evidence_scope: "Abstract and method; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["vectors"]
---
<!-- meta -->
# Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks

**Nils Reimers, Iryna Gurevych** · EMNLP-IJCNLP 2019, ACL · 2019

**Full citation:** Nils Reimers and Iryna Gurevych. “Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks.” EMNLP-IJCNLP 2019, ACL, pp. 3982–3992, November 2019. DOI: 10.18653/v1/D19-1410. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://aclanthology.org/D19-1410/) · [source 2](https://aclanthology.org/D19-1410.pdf)

Stable key: `reimers2019sbert` · LIT aliases: LIT-030 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-030 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-030--sentence-bert). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Nils Reimers and Iryna Gurevych. “Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks.” EMNLP-IJCNLP 2019, ACL, pp. 3982–3992, November 2019. DOI: 10.18653/v1/D19-1410. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-030 — yes:** The report's use of Sentence Embeddings for reusable passage vectors has an established methodological basis. Supplemental foundation for the report's named Sentence Transformers flow; not evidence that its proposed model shortlist beats v1.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Sentence-BERT uses siamese and triplet network training to produce sentence representations that can be compared by cosine similarity. The paper evaluates semantic similarity and transfer tasks. It establishes the architectural basis for independently embedding passages and later comparing their vectors. It does not establish quality for RG abbreviations or medieval Latin. The [publisher record](https://aclanthology.org/D19-1410/) and [paper](https://aclanthology.org/D19-1410.pdf) were opened; the abstract and method support this narrower description.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

It does not establish quality for RG abbreviations or medieval Latin.

## Ours vs theirs

It does not establish quality for RG abbreviations or medieval Latin.

No source-specific accepted implementation comparison is established here. Read [LIT-030 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-030--sentence-bert) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: It does not establish quality for RG abbreviations or medieval Latin.

Reading status: **skimmed**. Coverage: Abstract and method. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
