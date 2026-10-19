---
key: wang2024e5cluster
aliases: ["LIT-038"]
lit_ids: ["LIT-038"]
status: skimmed
relevance: useful
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Technical-report record; official raw model-card README"
evidence_scope: "Technical-report record; official raw model-card README; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: mixed_source_cluster
tags: ["vectors"]
---
<!-- meta -->
# Multilingual E5 Text Embeddings: A Technical Report / multilingual-e5-small model card

**Liang Wang, Nan Yang, Xiaolong Huang, Linjun Yang, Rangan Majumder, Furu Wei** · arXiv preprint; Hugging Face model card · 2024

**Full citation:** Liang Wang, Nan Yang, Xiaolong Huang, Linjun Yang, Rangan Majumder and Furu Wei. “Multilingual E5 Text Embeddings: A Technical Report.” arXiv:2402.05672, 2024. Official intfloat “multilingual-e5-small” model card, undated living card, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://arxiv.org/abs/2402.05672) · [source 2](https://huggingface.co/intfloat/multilingual-e5-small/raw/main/README.md)

Stable key: `wang2024e5cluster` · LIT aliases: LIT-038 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-038 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-038--multilingual-e5-model-card-and-technical-report-cluster). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Liang Wang, Nan Yang, Xiaolong Huang, Linjun Yang, Rangan Majumder and Furu Wei. “Multilingual E5 Text Embeddings: A Technical Report.” arXiv:2402.05672, 2024. Official intfloat “multilingual-e5-small” model card, undated living card, retrieved 2026-10-19. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-038 — yes:** The report's 384-dimensional local baseline is real. Preserve its prefix and truncation settings when comparing it; “good minimal-RAM baseline” is a proposed test role.

## Numbers

Model card: 12 layers and 384 dimensions for small; not a measured minimum-RAM winner.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [technical-report record](https://arxiv.org/abs/2402.05672) identifies the multilingual E5 family. The [official card](https://huggingface.co/intfloat/multilingual-e5-small/raw/main/README.md) specifies 12 layers and 384-dimensional embeddings for small. Its examples use query/passage prefixes, including for non-English text. The normal model-page URL failed in the retrieval tool; the official raw README worked. This is a plausible small local comparison model, not evidence of equal historical-language quality or a measured minimum-RAM winner.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

This is a plausible small local comparison model, not evidence of equal historical-language quality or a measured minimum-RAM winner.

## Ours vs theirs

This is a plausible small local comparison model, not evidence of equal historical-language quality or a measured minimum-RAM winner.

No source-specific accepted implementation comparison is established here. Read [LIT-038 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-038--multilingual-e5-model-card-and-technical-report-cluster) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: This is a plausible small local comparison model, not evidence of equal historical-language quality or a measured minimum-RAM winner.

Reading status: **skimmed**. Coverage: Technical-report record; official raw model-card README. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-038 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** LIT-038, Wang and coauthors, [Multilingual E5 report](https://arxiv.org/abs/2402.05672), [small card](https://huggingface.co/intfloat/multilingual-e5-small/raw/main/README.md)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Earlier verified family identity and small dimensions; do not replace base, large or instruct card identities.

### Checks, version and read scope

Earlier verified family identity and small dimensions; do not replace base, large or instruct card identities.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

The source register attributes the following bounded claims; the linked report audit holds the complete independent claim ledger.

| LIT-038, Wang and coauthors, [Multilingual E5 report](https://arxiv.org/abs/2402.05672), [small card](https://huggingface.co/intfloat/multilingual-e5-small/raw/main/README.md) | Earlier verified family identity and small dimensions; do not replace base, large or instruct card identities. | yes |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Earlier verified family identity and small dimensions; do not replace base, large or instruct card identities.

No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Multilingual E5 Text Embeddings: A Technical Report / multilingual-e5-small model card evidence within [[Embeddings and vector indexes]]. Earlier verified family identity and small dimensions; do not replace base, large or instruct card identities.

### Ours vs theirs

Earlier verified family identity and small dimensions; do not replace base, large or instruct card identities. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Earlier verified family identity and small dimensions; do not replace base, large or instruct card identities.

