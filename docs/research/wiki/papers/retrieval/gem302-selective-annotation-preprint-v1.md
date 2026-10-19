---
key: "gem302-selective-annotation-preprint-v1"
aliases: ["LIT-302"]
lit_ids: ["LIT-302"]
status: "skimmed"
read: "The primary abstract states ten datasets, a two-stage annotation/retrieval framework, and relative gains of 12.9%/11.4% at annotation budgets 18/100 against random selection. These numbers are attributable to the study. They are not percentage-point gains, historical-corpus results or evidence that every downstream component should use vote-k. Full conference text was inaccessible; this preprint edition has its own ID to avoid silently substituting revisions."
evidence_scope: "The primary abstract states ten datasets, a two-stage annotation/retrieval framework, and relative gains of 12.9%/11.4% at annotation budgets 18/100 against random selection. These numbers are attributable to the study. They are not percentage-point gains, historical-corpus results or evidence that every downstream component should use vote-k. Full conference text was inaccessible; this preprint edition has its own ID to avoid silently substituting revisions.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "paper"
tags: ["retrieval"]
---
<!-- meta -->
# Selective Annotation Makes Language Models Better Few-Shot Learners

**Hongjin Su, Jungo Kasai, Chen Henry Wu, Weijia Shi, Tianlu Wang, Jiayi Xin, Rui Zhang, Mari Ostendorf, Luke Zettlemoyer, Noah A. Smith, Tao Yu** | arXiv preprint | 2022

**Full citation:** Hongjin Su, Jungo Kasai, Chen Henry Wu, Weijia Shi, Tianlu Wang, Jiayi Xin, Rui Zhang, Mari Ostendorf, Luke Zettlemoyer, Noah A. Smith and Tao Yu. *Selective Annotation Makes Language Models Better Few-Shot Learners*. arXiv:2209.01975v1, 2022-09-05. **Identity verified: yes. Support: yes for the reported experiment.** [Working record](https://arxiv.org/abs/2209.01975).

No local open-access PDF recorded; this may be a document or software source. | https://arxiv.org/abs/2209.01975

Key: `gem302-selective-annotation-preprint-v1` | Area: `retrieval` | Type: `paper`

LIT IDs: LIT-302

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2022-09-05",
  "identity_verified": true,
  "summary": "The primary abstract states ten datasets, a two-stage annotation/retrieval framework, and relative gains of 12.9%/11.4% at annotation budgets 18/100 against random selection. These numbers are attributable to the study. They are not percentage-point gains, historical-corpus results or evidence that every downstream component should use vote-k. Full conference text was inaccessible; this preprint edition has its own ID to avoid silently substituting revisions.",
  "claims": "| GEM-CL-VEC-58 | vote-k gives 12.9%/11.4% relative gains at annotation budgets 18/100 in the reported study. | yes | LIT-302 abstract supports these averages over ten datasets. Relative gain is not percentage points or shot count. |\n| GEM-CL-VEC-59 | Those vote-k gains measure the proposed vote-k plus coverage-MMR historical pipeline. | no | The measured method and datasets differ. No combined DMW experiment exists (LIT-301/302/340). |",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "The primary abstract states ten datasets, a two-stage annotation/retrieval framework, and relative gains of 12.9%/11.4% at annotation budgets 18/100 against random selection. These numbers are attributable to the study. They are not percentage-point gains, historical-corpus results or evidence that every downstream component should use vote-k. Full conference text was inaccessible; this preprint edition has its own ID to avoid silently substituting revisions.",
  "evidence_scope": "The primary abstract states ten datasets, a two-stage annotation/retrieval framework, and relative gains of 12.9%/11.4% at annotation budgets 18/100 against random selection. These numbers are attributable to the study. They are not percentage-point gains, historical-corpus results or evidence that every downstream component should use vote-k. Full conference text was inaccessible; this preprint edition has its own ID to avoid silently substituting revisions.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-302 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Hongjin Su, Jungo Kasai, Chen Henry Wu, Weijia Shi, Tianlu Wang, Jiayi Xin, Rui Zhang, Mari Ostendorf, Luke Zettlemoyer, Noah A. Smith and Tao Yu. *Selective Annotation Makes Language Models Better Few-Shot Learners*. arXiv:2209.01975v1, 2022-09-05. **Identity verified: yes. Support: yes for the reported experiment.** [Working record](https://arxiv.org/abs/2209.01975).

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The primary abstract states ten datasets, a two-stage annotation/retrieval framework, and relative gains of 12.9%/11.4% at annotation budgets 18/100 against random selection. These numbers are attributable to the study. They are not percentage-point gains, historical-corpus results or evidence that every downstream component should use vote-k. Full conference text was inaccessible; this preprint edition has its own ID to avoid silently substituting revisions.

### Checks, version and read scope

The primary abstract states ten datasets, a two-stage annotation/retrieval framework, and relative gains of 12.9%/11.4% at annotation budgets 18/100 against random selection. These numbers are attributable to the study. They are not percentage-point gains, historical-corpus results or evidence that every downstream component should use vote-k. Full conference text was inaccessible; this preprint edition has its own ID to avoid silently substituting revisions.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-58 | vote-k gives 12.9%/11.4% relative gains at annotation budgets 18/100 in the reported study. | yes | LIT-302 abstract supports these averages over ten datasets. Relative gain is not percentage points or shot count. |
| GEM-CL-VEC-59 | Those vote-k gains measure the proposed vote-k plus coverage-MMR historical pipeline. | no | The measured method and datasets differ. No combined DMW experiment exists (LIT-301/302/340). |

### Numbers and setup limits

The primary abstract states ten datasets, a two-stage annotation/retrieval framework, and relative gains of 12.9%/11.4% at annotation budgets 18/100 against random selection. They are not percentage-point gains, historical-corpus results or evidence that every downstream component should use vote-k.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Selective Annotation Makes Language Models Better Few-Shot Learners evidence within [[Embeddings and vector indexes]]. They are not percentage-point gains, historical-corpus results or evidence that every downstream component should use vote-k.

### Ours vs theirs

They are not percentage-point gains, historical-corpus results or evidence that every downstream component should use vote-k. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? They are not percentage-point gains, historical-corpus results or evidence that every downstream component should use vote-k.

Related source identities: [[gem301-selective-annotation-conference-repository-edition|LIT-301]], [[gem340-dicl|LIT-340]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
