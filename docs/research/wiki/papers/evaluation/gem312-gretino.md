---
key: "gem312-gretino"
aliases: ["LIT-312"]
lit_ids: ["LIT-312"]
status: "skimmed"
read: "Methods and Tables 1-3 compare 240 queries in synthetic Silver and authentic Gold subsets. SPhilBERTa's cross-lingual advantage is supported. Gemini overgeneralizes a LaBERTa monolingual ranking and confuses a small target-versus-target-plus-random gap with minimal synthetic-to-authentic degradation. The table shows Silver-to-Gold differences. It evaluates Greek/Latin, not historical German or every current general embedding model. This source narrows the previous audit's evidence-gap language without establishing a DMW winner."
evidence_scope: "Methods and Tables 1-3 compare 240 queries in synthetic Silver and authentic Gold subsets. SPhilBERTa's cross-lingual advantage is supported. Gemini overgeneralizes a LaBERTa monolingual ranking and confuses a small target-versus-target-plus-random gap with minimal synthetic-to-authentic degradation. The table shows Silver-to-Gold differences. It evaluates Greek/Latin, not historical German or every current general embedding model. This source narrows the previous audit's evidence-gap language without establishing a DMW winner.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["evaluation"]
---
<!-- meta -->
# Gretino: A Greek and Latin Dataset to Benchmark Retrieval Systems in Classical Languages

**Hawau Olamide Toyin, Federico Iezzi, Elia Scapini, Giulio Federico, Giovanni Puccetti** | LREC 2026 | 2026

**Full citation:** Hawau Olamide Toyin, Federico Iezzi, Elia Scapini, Giulio Federico and Giovanni Puccetti. *Gretino: A Greek and Latin Dataset to Benchmark Retrieval Systems in Classical Languages*. LREC 2026, ELRA, pp. 919-928, 11-16 May 2026. **Identity verified: yes. Support: partly.** [Working record](https://aclanthology.org/2026.lrec-1.70/), [full paper](https://aclanthology.org/2026.lrec-1.70.pdf).

No local open-access PDF recorded; this may be a document or software source. | https://aclanthology.org/2026.lrec-1.70/ | https://aclanthology.org/2026.lrec-1.70.pdf

Key: `gem312-gretino` | Area: `evaluation` | Type: `paper`

LIT IDs: LIT-312

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-05-16",
  "identity_verified": true,
  "summary": "Methods and Tables 1-3 compare 240 queries in synthetic Silver and authentic Gold subsets. SPhilBERTa's cross-lingual advantage is supported. Gemini overgeneralizes a LaBERTa monolingual ranking and confuses a small target-versus-target-plus-random gap with minimal synthetic-to-authentic degradation. The table shows Silver-to-Gold differences. It evaluates Greek/Latin, not historical German or every current general embedding model. This source narrows the previous audit's evidence-gap language without establishing a DMW winner.",
  "claims": "| GEM-CL-VEC-44 | Gretino establishes LaBERTa as the general monolingual Latin MAP winner. | partly | LIT-312 prose and table require the split/setting to be stated; some Silver rows favour other models. No universal model ranking follows. |\n| GEM-CL-VEC-45 | Gretino shows minimal degradation from synthetic Silver to authentic Gold. | no | LIT-312 reports Gold as more challenging. The cited small gap concerns target versus target-plus-random, not equivalence of Silver and Gold. |\n| GEM-CL-VEC-66 | A 300-pair retrieval set and 50 held-out extraction cases suffice to decide the policy. | not verifiable | LIT-305/312 motivate domain evaluation; LIT-337 is Arabic NER. Adequacy depends on rare forms, splits, uncertainty and intended loss. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Methods and Tables 1-3 compare 240 queries in synthetic Silver and authentic Gold subsets. SPhilBERTa's cross-lingual advantage is supported. Gemini overgeneralizes a LaBERTa monolingual ranking and confuses a small target-versus-target-plus-random gap with minimal synthetic-to-authentic degradation. The table shows Silver-to-Gold differences. It evaluates Greek/Latin, not historical German or every current general embedding model. This source narrows the previous audit's evidence-gap language without establishing a DMW winner.",
  "evidence_scope": "Methods and Tables 1-3 compare 240 queries in synthetic Silver and authentic Gold subsets. SPhilBERTa's cross-lingual advantage is supported. Gemini overgeneralizes a LaBERTa monolingual ranking and confuses a small target-versus-target-plus-random gap with minimal synthetic-to-authentic degradation. The table shows Silver-to-Gold differences. It evaluates Greek/Latin, not historical German or every current general embedding model. This source narrows the previous audit's evidence-gap language without establishing a DMW winner.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-312 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Hawau Olamide Toyin, Federico Iezzi, Elia Scapini, Giulio Federico and Giovanni Puccetti. *Gretino: A Greek and Latin Dataset to Benchmark Retrieval Systems in Classical Languages*. LREC 2026, ELRA, pp. 919-928, 11-16 May 2026. **Identity verified: yes. Support: partly.** [Working record](https://aclanthology.org/2026.lrec-1.70/), [full paper](https://aclanthology.org/2026.lrec-1.70.pdf).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Methods and Tables 1-3 compare 240 queries in synthetic Silver and authentic Gold subsets. SPhilBERTa's cross-lingual advantage is supported. Gemini overgeneralizes a LaBERTa monolingual ranking and confuses a small target-versus-target-plus-random gap with minimal synthetic-to-authentic degradation. The table shows Silver-to-Gold differences. It evaluates Greek/Latin, not historical German or every current general embedding model. This source narrows the previous audit's evidence-gap language without establishing a DMW winner.

### Checks, version and read scope

Methods and Tables 1-3 compare 240 queries in synthetic Silver and authentic Gold subsets. SPhilBERTa's cross-lingual advantage is supported. Gemini overgeneralizes a LaBERTa monolingual ranking and confuses a small target-versus-target-plus-random gap with minimal synthetic-to-authentic degradation. The table shows Silver-to-Gold differences. It evaluates Greek/Latin, not historical German or every current general embedding model. This source narrows the previous audit's evidence-gap language without establishing a DMW winner.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-44 | Gretino establishes LaBERTa as the general monolingual Latin MAP winner. | partly | LIT-312 prose and table require the split/setting to be stated; some Silver rows favour other models. No universal model ranking follows. |
| GEM-CL-VEC-45 | Gretino shows minimal degradation from synthetic Silver to authentic Gold. | no | LIT-312 reports Gold as more challenging. The cited small gap concerns target versus target-plus-random, not equivalence of Silver and Gold. |
| GEM-CL-VEC-66 | A 300-pair retrieval set and 50 held-out extraction cases suffice to decide the policy. | not verifiable | LIT-305/312 motivate domain evaluation; LIT-337 is Arabic NER. Adequacy depends on rare forms, splits, uncertainty and intended loss. |

### Numbers and setup limits

Methods and Tables 1-3 compare 240 queries in synthetic Silver and authentic Gold subsets.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Gretino: A Greek and Latin Dataset to Benchmark Retrieval Systems in Classical Languages evidence within [[Embeddings and vector indexes]]. It evaluates Greek/Latin, not historical German or every current general embedding model. This source narrows the previous audit's evidence-gap language without establishing a DMW winner.

### Ours vs theirs

It evaluates Greek/Latin, not historical German or every current general embedding model. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It evaluates Greek/Latin, not historical German or every current general embedding model.

Related source identities: [[gem305-etp-eval26-dataset|LIT-305]], [[gem337-arabic-ner-benchmark|LIT-337]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
