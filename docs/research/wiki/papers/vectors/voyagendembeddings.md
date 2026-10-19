---
key: voyagendembeddings
aliases: ["LIT-034"]
lit_ids: ["LIT-034"]
status: skimmed
relevance: useful
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation
tags: ["vectors"]
---
<!-- meta -->
# Text Embeddings

**Voyage AI** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Voyage AI. “Text Embeddings.” Official API documentation, undated living documentation, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://docs.voyageai.com/docs/embeddings)

Stable key: `voyagendembeddings` · LIT aliases: LIT-034 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-034 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-034--voyage-embedding-api-documentation). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Voyage AI. “Text Embeddings.” Official API documentation, undated living documentation, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-034 — partly:** The report's dimensions, role-specific prompts and vendor-declared space compatibility are supported. Its quality preference is vendor positioning plus inference. Matching dimensions, representation and encoding settings still matter; DMW recall across mixed models remains untested.

## Numbers

Documented 32,000-token contexts and 256/512/1024/2048 dimensions; vendor model configuration, not measured historical-language quality.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [official model table and parameters](https://docs.voyageai.com/docs/embeddings) list voyage-4-large, voyage-4 and voyage-4-lite with 32,000-token contexts and 256/512/1024/2048 output dimensions. It states that the 4-series embedding spaces are compatible, including the open nano model. Query/document input types prepend different prompts. “Best general-purpose and multilingual retrieval quality” is the vendor's own description of large. It is not a historical-language evaluation.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

It states that the 4-series embedding spaces are compatible, including the open nano model. Query/document input types prepend different prompts. It is not a historical-language evaluation.

## Ours vs theirs

It states that the 4-series embedding spaces are compatible, including the open nano model. Query/document input types prepend different prompts. It is not a historical-language evaluation.

No source-specific accepted implementation comparison is established here. Read [LIT-034 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-034--voyage-embedding-api-documentation) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: It states that the 4-series embedding spaces are compatible, including the open nano model. Query/document input types prepend different prompts. It is not a historical-language evaluation.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
