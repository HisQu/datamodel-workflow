---
key: "gem297-latin-to-german-bullinger-translation"
aliases: ["LIT-297"]
lit_ids: ["LIT-297"]
status: "skimmed"
read: "Section 4.5 and Table 3 report CLTK normalization in a translation system: E7 is 17.15 BLEU and E8 19.50 on Bullinger, a 2.35-point increase; Bible changes 28.74 to 28.63. Gemini instead gives 18.90-19.50 and +0.6 and treats translation as retrieval evidence. The 215,961 training-segment count is real. Neither mandatory embedding normalization nor zero ambiguity is established by this experiment."
evidence_scope: "Section 4.5 and Table 3 report CLTK normalization in a translation system: E7 is 17.15 BLEU and E8 19.50 on Bullinger, a 2.35-point increase; Bible changes 28.74 to 28.63. Gemini instead gives 18.90-19.50 and +0.6 and treats translation as retrieval evidence. The 215,961 training-segment count is real. Neither mandatory embedding normalization nor zero ambiguity is established by this experiment.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["retrieval"]
---
<!-- meta -->
# Machine Translation of 16th Century Letters from Latin to German

**Lukas Fischer, Patricia Scheurer, Raphael Schwitter, Martin Volk** | LT4HALA 2022 | 2022

**Full citation:** Lukas Fischer, Patricia Scheurer, Raphael Schwitter and Martin Volk. *Machine Translation of 16th Century Letters from Latin to German*. LT4HALA 2022 at LREC, ELRA, pp. 43-50, 2022-06-25. **Identity verified: yes. Support: no for the stated numerical/retrieval attribution.** [Working paper](https://aclanthology.org/2022.lt4hala-1.7.pdf).

No local open-access PDF recorded; this may be a document or software source. | https://aclanthology.org/2022.lt4hala-1.7.pdf

Key: `gem297-latin-to-german-bullinger-translation` | Area: `retrieval` | Type: `paper`

LIT IDs: LIT-297

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2022-06-25",
  "identity_verified": true,
  "summary": "Section 4.5 and Table 3 report CLTK normalization in a translation system: E7 is 17.15 BLEU and E8 19.50 on Bullinger, a 2.35-point increase; Bible changes 28.74 to 28.63. Gemini instead gives 18.90-19.50 and +0.6 and treats translation as retrieval evidence. The 215,961 training-segment count is real. Neither mandatory embedding normalization nor zero ambiguity is established by this experiment.",
  "claims": "| GEM-CL-VEC-47 | Bullinger E8 normalization improves 18.90-19.50 BLEU, +0.6. | no | LIT-297 Table 3 instead gives 17.15-19.50; Bible 28.74-28.63. Translation BLEU is not retrieval recall. |\n| GEM-CL-VEC-48 | The Bullinger translation result proves mandatory default normalization for embeddings. | not verifiable | Neither LIT-297 nor the ENHG translation study tests that embedding default. Translation and retrieval objectives differ. |",
  "support": "no",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Section 4.5 and Table 3 report CLTK normalization in a translation system: E7 is 17.15 BLEU and E8 19.50 on Bullinger, a 2.35-point increase; Bible changes 28.74 to 28.63. Gemini instead gives 18.90-19.50 and +0.6 and treats translation as retrieval evidence. The 215,961 training-segment count is real. Neither mandatory embedding normalization nor zero ambiguity is established by this experiment.",
  "evidence_scope": "Section 4.5 and Table 3 report CLTK normalization in a translation system: E7 is 17.15 BLEU and E8 19.50 on Bullinger, a 2.35-point increase; Bible changes 28.74 to 28.63. Gemini instead gives 18.90-19.50 and +0.6 and treats translation as retrieval evidence. The 215,961 training-segment count is real. Neither mandatory embedding normalization nor zero ambiguity is established by this experiment.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-297 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Lukas Fischer, Patricia Scheurer, Raphael Schwitter and Martin Volk. *Machine Translation of 16th Century Letters from Latin to German*. LT4HALA 2022 at LREC, ELRA, pp. 43-50, 2022-06-25. **Identity verified: yes. Support: no for the stated numerical/retrieval attribution.** [Working paper](https://aclanthology.org/2022.lt4hala-1.7.pdf).

**Source identity:** verified. **This report’s source-bundle support:** no.

### English source summary

Section 4.5 and Table 3 report CLTK normalization in a translation system: E7 is 17.15 BLEU and E8 19.50 on Bullinger, a 2.35-point increase; Bible changes 28.74 to 28.63. Gemini instead gives 18.90-19.50 and +0.6 and treats translation as retrieval evidence. The 215,961 training-segment count is real. Neither mandatory embedding normalization nor zero ambiguity is established by this experiment.

### Checks, version and read scope

Section 4.5 and Table 3 report CLTK normalization in a translation system: E7 is 17.15 BLEU and E8 19.50 on Bullinger, a 2.35-point increase; Bible changes 28.74 to 28.63. Gemini instead gives 18.90-19.50 and +0.6 and treats translation as retrieval evidence. The 215,961 training-segment count is real. Neither mandatory embedding normalization nor zero ambiguity is established by this experiment.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-47 | Bullinger E8 normalization improves 18.90-19.50 BLEU, +0.6. | no | LIT-297 Table 3 instead gives 17.15-19.50; Bible 28.74-28.63. Translation BLEU is not retrieval recall. |
| GEM-CL-VEC-48 | The Bullinger translation result proves mandatory default normalization for embeddings. | not verifiable | Neither LIT-297 nor the ENHG translation study tests that embedding default. Translation and retrieval objectives differ. |

### Numbers and setup limits

Section 4.5 and Table 3 report CLTK normalization in a translation system: E7 is 17.15 BLEU and E8 19.50 on Bullinger, a 2.35-point increase; Bible changes 28.74 to 28.63. Gemini instead gives 18.90-19.50 and +0.6 and treats translation as retrieval evidence. The 215,961 training-segment count is real.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Machine Translation of 16th Century Letters from Latin to German evidence within [[Embeddings and vector indexes]]. Section 4.5 and Table 3 report CLTK normalization in a translation system: E7 is 17.15 BLEU and E8 19.50 on Bullinger, a 2.35-point increase; Bible changes 28.74 to 28.63.

### Ours vs theirs

Neither mandatory embedding normalization nor zero ambiguity is established by this experiment. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Neither mandatory embedding normalization nor zero ambiguity is established by this experiment.


[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
