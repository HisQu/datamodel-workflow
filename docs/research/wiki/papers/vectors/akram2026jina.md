---
key: akram2026jina
aliases: ["LIT-040"]
lit_ids: ["LIT-040"]
status: skimmed
relevance: useful
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "v2 full text: model/benchmark tables"
evidence_scope: "v2 full text: model/benchmark tables; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["vectors"]
---
<!-- meta -->
# jina-embeddings-v5-text: Task-Targeted Embedding Distillation

**Mohammad Kalim Akram, Saba Sturua, Nastia Havriushenko, Quentin Herreros, Michael Günther, Maximilian Werk, Han Xiao** · arXiv preprint · 2026

**Full citation:** Mohammad Kalim Akram, Saba Sturua, Nastia Havriushenko, Quentin Herreros, Michael Günther, Maximilian Werk and Han Xiao. “jina-embeddings-v5-text: Task-Targeted Embedding Distillation.” arXiv:2602.15547, v1 2026-02-17; v2 2026-04-28. Preprint. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://arxiv.org/abs/2602.15547) · [source 2](https://arxiv.org/html/2602.15547v2)

Stable key: `akram2026jina` · LIT aliases: LIT-040 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-040 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-040--jina-nano-comparison-paper). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Mohammad Kalim Akram, Saba Sturua, Nastia Havriushenko, Quentin Herreros, Michael Günther, Maximilian Werk and Han Xiao. “jina-embeddings-v5-text: Task-Targeted Embedding Distillation.” arXiv:2602.15547, v1 2026-02-17; v2 2026-04-28. Preprint. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-040 — partly:** The relative output dimensions and evidence that Voyage nano is competitive are supported. Describing it as a particularly strong sub-500M choice is selective unless the benchmark and competing results are named. No historical-language result is supplied.

## Numbers

Table comparison: Voyage nano 340M/2048 versus Jina nano 239M/768. Benchmarks and externally reported values differ; no universal winner.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [record](https://arxiv.org/abs/2602.15547) and [v2 full text](https://arxiv.org/html/2602.15547v2) compare small multilingual embedding models. Tables show voyage-4-nano at 340M parameters and 2048 dimensions, against Jina nano at 239M and 768. Results differ by benchmark; Jina nano's listed multilingual retrieval score exceeds Voyage nano's, while other aggregates are close. Some values are marked as externally reported. This resolves the report's unnamed Jina comparison. It does not select a universal small-model winner.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

Tables show voyage-4-nano at 340M parameters and 2048 dimensions, against Jina nano at 239M and 768. It does not select a universal small-model winner.

## Ours vs theirs

Tables show voyage-4-nano at 340M parameters and 2048 dimensions, against Jina nano at 239M and 768. It does not select a universal small-model winner.

No source-specific accepted implementation comparison is established here. Read [LIT-040 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-040--jina-nano-comparison-paper) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: Tables show voyage-4-nano at 340M parameters and 2048 dimensions, against Jina nano at 239M and 768. It does not select a universal small-model winner.

Reading status: **skimmed**. Coverage: v2 full text: model/benchmark tables. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
