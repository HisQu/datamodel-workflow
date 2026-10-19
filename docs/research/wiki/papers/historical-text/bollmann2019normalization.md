---
key: bollmann2019normalization
aliases: ["LIT-055"]
lit_ids: ["LIT-055"]
status: skimmed
relevance: useful
dmw: ["V-3", "D-2", "D-6"]
read: "Paper comparison, Table 1 and evaluation discussion"
evidence_scope: "Paper comparison, Table 1 and evaluation discussion; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["historical-text"]
---
<!-- meta -->
# A Large-Scale Comparison of Historical Text Normalization Systems

**Marcel Bollmann** · NAACL-HLT 2019, ACL · 2019

**Full citation:** Marcel Bollmann. “A Large-Scale Comparison of Historical Text Normalization Systems.” NAACL-HLT 2019, Volume 1: Long and Short Papers, ACL, pp. 3885–3898, June 2019. DOI: 10.18653/v1/N19-1389. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://aclanthology.org/N19-1389/) · [source 2](https://aclanthology.org/N19-1389.pdf)

Stable key: `bollmann2019normalization` · LIT aliases: LIT-055 · Area: `historical-text`
<!-- /meta -->

## Claims

Origin: [LIT-055 in the completed audit](../../../literature/historical-text-normalisation.md#lit-055--large-scale-historical-normalisation-comparison). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Marcel Bollmann. “A Large-Scale Comparison of Historical Text Normalization Systems.” NAACL-HLT 2019, Volume 1: Long and Short Papers, ACL, pp. 3885–3898, June 2019. DOI: 10.18653/v1/N19-1389. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-055 — yes:** The report's claims that the study compares methods across eight languages and that normalisation has no simple universal winner are supported. It does not demonstrate that DMW's expansion stage improves retrieval, or that dictionary-first is always the most accurate method.

## Numbers

Table 1: eight languages, without Latin. Cross-dataset normalisation results are not sentence-retrieval effects.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [publisher record](https://aclanthology.org/N19-1389/) and [full paper](https://aclanthology.org/N19-1389.pdf) compare rule-based, distance-based, statistical translation and neural approaches, including effects of training-data size and evaluation method. Table 1 covers English, German, Hungarian, Icelandic, Spanish, Portuguese, Slovene and Swedish. Latin is absent. The study cautions against simple universal rankings drawn across different datasets. Its task is mapping historical word forms to normalised forms, not comparing sentence encoders on abbreviated Latin passages. This distinction limits transfer to DMW retrieval.

## For DMW

Design references: `V-3`, `D-2`, `D-6`. Topic: [[Historical text normalisation]].

The study cautions against simple universal rankings drawn across different datasets. Its task is mapping historical word forms to normalised forms, not comparing sentence encoders on abbreviated Latin passages. This distinction limits transfer to DMW retrieval.

## Ours vs theirs

The study cautions against simple universal rankings drawn across different datasets. Its task is mapping historical word forms to normalised forms, not comparing sentence encoders on abbreviated Latin passages. This distinction limits transfer to DMW retrieval.

No source-specific accepted implementation comparison is established here. Read [LIT-055 in the completed audit](../../../literature/historical-text-normalisation.md#lit-055--large-scale-historical-normalisation-comparison) and [[Historical text normalisation]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: The study cautions against simple universal rankings drawn across different datasets. Its task is mapping historical word forms to normalised forms, not comparing sentence encoders on abbreviated Latin passages. This distinction limits transfer to DMW retrieval.

Reading status: **skimmed**. Coverage: Paper comparison, Table 1 and evaluation discussion. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
