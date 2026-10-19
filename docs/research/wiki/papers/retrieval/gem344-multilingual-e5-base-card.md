---
key: "gem344-multilingual-e5-base-card"
aliases: ["LIT-344"]
lit_ids: ["LIT-344"]
status: "skimmed"
read: "The usage/training sections support 768-dimensional output, query/passage prefixes, normalization, 512-token example truncation and multilingual contrastive training. They warn of weaker low-resource language performance. The document establishes this model's identity, not FastEmbed registration, a 280-chunks/s benchmark or proven ENHG quality. It is a separate model card from the small/report cluster already recorded as LIT-038; E5-large-instruct results must not be copied into its record."
evidence_scope: "The usage/training sections support 768-dimensional output, query/passage prefixes, normalization, 512-token example truncation and multilingual contrastive training. They warn of weaker low-resource language performance. The document establishes this model's identity, not FastEmbed registration, a 280-chunks/s benchmark or proven ENHG quality. It is a separate model card from the small/report cluster already recorded as LIT-038; E5-large-instruct results must not be copied into its record.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["retrieval"]
---
<!-- meta -->
# multilingual-e5-base

**intfloat/Microsoft Research; Liang Wang, Nan Yang, Xiaolong Huang, Linjun Yang, Rangan Majumder and Furu Wei, named technical-report authors** | Official living model card, undated,  | year not recorded

**Full citation:** intfloat/Microsoft Research; Liang Wang, Nan Yang, Xiaolong Huang, Linjun Yang, Rangan Majumder and Furu Wei, named technical-report authors. *multilingual-e5-base*. Official living model card, undated, retrieved 2026-10-19. **Identity verified: yes. Support: partly.** [Working raw card](https://huggingface.co/intfloat/multilingual-e5-base/raw/main/README.md).

No local open-access PDF recorded; this may be a document or software source. | https://huggingface.co/intfloat/multilingual-e5-base/raw/main/README.md

Key: `gem344-multilingual-e5-base-card` | Area: `retrieval` | Type: `document`

LIT IDs: LIT-344

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The usage/training sections support 768-dimensional output, query/passage prefixes, normalization, 512-token example truncation and multilingual contrastive training. They warn of weaker low-resource language performance. The document establishes this model's identity, not FastEmbed registration, a 280-chunks/s benchmark or proven ENHG quality. It is a separate model card from the small/report cluster already recorded as LIT-038; E5-large-instruct results must not be copied into its record.",
  "claims": "| GEM-CL-VEC-28 | The report's encoder dimensions, model names and licences can be treated as a fixed application table. | partly | Several cards support dimensions/licences, but exact IDs and versions matter. Nomic's ID includes -moe and Jina v3 has a non-commercial licence (LIT-342-345). |\n| GEM-CL-VEC-29 | Multilingual E5 asymmetric retrieval requires its documented query/passage prefixes. | yes | LIT-344 usage says to prefix inputs, including non-English. This rule is encoder-specific. |\n| GEM-CL-VEC-40 | Current multilingual models are proven strongest for mixed historical Latin/ENHG. | not verifiable | Corpus use, broad model coverage and modern benchmarks do not establish a DMW ranking (LIT-288/293/304/342-345). |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "The usage/training sections support 768-dimensional output, query/passage prefixes, normalization, 512-token example truncation and multilingual contrastive training. They warn of weaker low-resource language performance. The document establishes this model's identity, not FastEmbed registration, a 280-chunks/s benchmark or proven ENHG quality. It is a separate model card from the small/report cluster already recorded as LIT-038; E5-large-instruct results must not be copied into its record.",
  "evidence_scope": "The usage/training sections support 768-dimensional output, query/passage prefixes, normalization, 512-token example truncation and multilingual contrastive training. They warn of weaker low-resource language performance. The document establishes this model's identity, not FastEmbed registration, a 280-chunks/s benchmark or proven ENHG quality. It is a separate model card from the small/report cluster already recorded as LIT-038; E5-large-instruct results must not be copied into its record.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-344 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** intfloat/Microsoft Research; Liang Wang, Nan Yang, Xiaolong Huang, Linjun Yang, Rangan Majumder and Furu Wei, named technical-report authors. *multilingual-e5-base*. Official living model card, undated, retrieved 2026-10-19. **Identity verified: yes. Support: partly.** [Working raw card](https://huggingface.co/intfloat/multilingual-e5-base/raw/main/README.md).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The usage/training sections support 768-dimensional output, query/passage prefixes, normalization, 512-token example truncation and multilingual contrastive training. They warn of weaker low-resource language performance. The document establishes this model's identity, not FastEmbed registration, a 280-chunks/s benchmark or proven ENHG quality. It is a separate model card from the small/report cluster already recorded as LIT-038; E5-large-instruct results must not be copied into its record.

### Checks, version and read scope

The usage/training sections support 768-dimensional output, query/passage prefixes, normalization, 512-token example truncation and multilingual contrastive training. They warn of weaker low-resource language performance. The document establishes this model's identity, not FastEmbed registration, a 280-chunks/s benchmark or proven ENHG quality. It is a separate model card from the small/report cluster already recorded as LIT-038; E5-large-instruct results must not be copied into its record.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-28 | The report's encoder dimensions, model names and licences can be treated as a fixed application table. | partly | Several cards support dimensions/licences, but exact IDs and versions matter. Nomic's ID includes -moe and Jina v3 has a non-commercial licence (LIT-342-345). |
| GEM-CL-VEC-29 | Multilingual E5 asymmetric retrieval requires its documented query/passage prefixes. | yes | LIT-344 usage says to prefix inputs, including non-English. This rule is encoder-specific. |
| GEM-CL-VEC-40 | Current multilingual models are proven strongest for mixed historical Latin/ENHG. | not verifiable | Corpus use, broad model coverage and modern benchmarks do not establish a DMW ranking (LIT-288/293/304/342-345). |

### Numbers and setup limits

The usage/training sections support 768-dimensional output, query/passage prefixes, normalization, 512-token example truncation and multilingual contrastive training. The document establishes this model's identity, not FastEmbed registration, a 280-chunks/s benchmark or proven ENHG quality. It is a separate model card from the small/report cluster already recorded as LIT-038; E5-large-instruct results must not be copied into its record.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for multilingual-e5-base evidence within [[Embeddings and vector indexes]]. The usage/training sections support 768-dimensional output, query/passage prefixes, normalization, 512-token example truncation and multilingual contrastive training.

### Ours vs theirs

The document establishes this model's identity, not FastEmbed registration, a 280-chunks/s benchmark or proven ENHG quality. It is a separate model card from the small/report cluster already recorded as LIT-038; E5-large-instruct results must not be copied into its record. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The document establishes this model's identity, not FastEmbed registration, a 280-chunks/s benchmark or proven ENHG quality. It is a separate model card from the small/report cluster already recorded as LIT-038; E5-large-instruct results must not be copied into its record.

Related source identities: [[wang2024e5cluster|LIT-038]], [[gem288-decoding-bullinger-letters|LIT-288]], [[gem293-mmteb-primary-paper|LIT-293]], [[gem304-enhg-translation-study|LIT-304]], [[gem342-nomic-multilingual-moe-model-card|LIT-342]], [[gem343-jina-v3-model-card|LIT-343]], [[gem230-bge-m3|LIT-345]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
