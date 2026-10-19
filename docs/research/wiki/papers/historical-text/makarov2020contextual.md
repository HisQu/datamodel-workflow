---
key: makarov2020contextual
aliases: ["LIT-056"]
lit_ids: ["LIT-056"]
status: skimmed
relevance: useful
dmw: ["V-3", "D-2", "D-6"]
read: "Paper method and §5 evaluation"
evidence_scope: "Paper method and §5 evaluation; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["historical-text"]
---
<!-- meta -->
# Semi-supervised Contextual Historical Text Normalization

**Peter Makarov, Simon Clematide** · ACL 2020 · 2020

**Full citation:** Peter Makarov and Simon Clematide. “Semi-supervised Contextual Historical Text Normalization.” Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics, ACL, pp. 7284–7295, July 2020. DOI: 10.18653/v1/2020.acl-main.650. **Identity/URL:** verified. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://aclanthology.org/2020.acl-main.650/) · [source 2](https://aclanthology.org/2020.acl-main.650.pdf)

Stable key: `makarov2020contextual` · LIT aliases: LIT-056 · Area: `historical-text`
<!-- /meta -->

## Claims

Origin: [LIT-056 in the completed audit](../../../literature/historical-text-normalisation.md#lit-056--contextual-historical-normalisation). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Peter Makarov and Simon Clematide. “Semi-supervised Contextual Historical Text Normalization.” Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics, ACL, pp. 7284–7295, July 2020. DOI: 10.18653/v1/2020.acl-main.650. **Identity/URL:** verified. **Checked:** 2026-10-19.

**C-056 — yes:** The report correctly attributes context sensitivity and limitations of word-isolated normalisation to this work. Its suggested deterministic-rules-then-LLM production pipeline is an inference, not the method evaluated here.

## Numbers

§5 evaluates eight historical datasets; not an LLM abbreviation-expansion benchmark.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [publisher record](https://aclanthology.org/2020.acl-main.650/) and [full paper](https://aclanthology.org/2020.acl-main.650.pdf) describe a generative normalisation model using a target-side language model for context and unlabeled historical text. Section 5 evaluates eight historical datasets. The paper addresses the limits of word-isolated, fully supervised normalisation and can reduce manual normalisation requirements at comparable accuracy. It is evidence for considering contextual ambiguity. It is not a validation of LLM expansion, a confidence score for Latin abbreviations, or a historical sentence-retrieval benchmark. “Recent” in the report should be replaced with the actual 2020 date.

## For DMW

Design references: `V-3`, `D-2`, `D-6`. Topic: [[Historical text normalisation]].

It is not a validation of LLM expansion, a confidence score for Latin abbreviations, or a historical sentence-retrieval benchmark.

## Ours vs theirs

It is not a validation of LLM expansion, a confidence score for Latin abbreviations, or a historical sentence-retrieval benchmark.

No source-specific accepted implementation comparison is established here. Read [LIT-056 in the completed audit](../../../literature/historical-text-normalisation.md#lit-056--contextual-historical-normalisation) and [[Historical text normalisation]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: It is not a validation of LLM expansion, a confidence score for Latin abbreviations, or a historical sentence-retrieval benchmark.

Reading status: **skimmed**. Coverage: Paper method and §5 evaluation. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
