---
key: voyagendnano
aliases: ["LIT-035"]
lit_ids: ["LIT-035"]
status: skimmed
relevance: useful
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: model_card
tags: ["vectors"]
---
<!-- meta -->
# voyageai/voyage-4-nano

**Voyage AI** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Voyage AI. “voyageai/voyage-4-nano.” Official Hugging Face model card, undated living model card, retrieved 2026-10-19. Model DOI shown: 10.57967/hf/9679. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://huggingface.co/voyageai/voyage-4-nano)

Stable key: `voyagendnano` · LIT aliases: LIT-035 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-035 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-035--voyage-4-nano-model-card). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Voyage AI. “voyageai/voyage-4-nano.” Official Hugging Face model card, undated living model card, retrieved 2026-10-19. Model DOI shown: 10.57967/hf/9679. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-035 — partly:** The report's approximate 0.3B size, licence, dimensions, quantisation and default-dimension discrepancy are supported. Calling nano particularly suitable for a small CPU-only laptop is not demonstrated. Persist explicit settings as data, not a hardcoded 512-dimensional rule.

## Numbers

Model card: 180M + 160M = 340M parameters; examples default to 2048 dimensions versus API table 1024. GPU BF16 examples do not measure CPU RAM or latency.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [model card](https://huggingface.co/voyageai/voyage-4-nano) lists multilingual support, 32k context, Apache-2.0, and 180M non-embedding plus 160M embedding parameters: 340M in total. It documents Matryoshka dimensions, quantised outputs, shared 4-series space, and encode_query/encode_document. Its Sentence Transformers examples specify a 2048-dimensional default; the API table lists 1024 for nano. These are genuinely different documented defaults. Examples use BF16 on GPU and custom model code; they are not CPU latency or peak-RAM measurements.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

These are genuinely different documented defaults. Examples use BF16 on GPU and custom model code; they are not CPU latency or peak-RAM measurements.

## Ours vs theirs

These are genuinely different documented defaults. Examples use BF16 on GPU and custom model code; they are not CPU latency or peak-RAM measurements.

No source-specific accepted implementation comparison is established here. Read [LIT-035 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-035--voyage-4-nano-model-card) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: These are genuinely different documented defaults. Examples use BF16 on GPU and custom model code; they are not CPU latency or peak-RAM measurements.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
