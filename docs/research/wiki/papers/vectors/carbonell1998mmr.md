---
key: carbonell1998mmr
aliases: ["LIT-052"]
lit_ids: ["LIT-052"]
status: skimmed
relevance: useful
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Author publication page; author-hosted paper and MMR definition"
evidence_scope: "Author publication page; author-hosted paper and MMR definition; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: paper
tags: ["vectors"]
---
<!-- meta -->
# The Use of MMR, Diversity-Based Reranking for Reordering Documents and Producing Summaries

**Jaime Carbonell, Jade Goldstein** · SIGIR 1998, ACM · 1998

**Full citation:** Jaime Carbonell and Jade Goldstein. “The Use of MMR, Diversity-Based Reranking for Reordering Documents and Producing Summaries.” SIGIR 1998, ACM, pp. 335–336. DOI: 10.1145/290941.291025. **Identity/URL:** verified through the authors' publication page and full paper; publisher DOI access failed. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://www.cs.cmu.edu/~jade/) · [source 2](https://www.cs.cmu.edu/~jgc/publication/The_Use_MMR_Diversity_Based_LTMIR_1998.pdf)

Stable key: `carbonell1998mmr` · LIT aliases: LIT-052 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-052 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-052--maximal-marginal-relevance). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Jaime Carbonell and Jade Goldstein. “The Use of MMR, Diversity-Based Reranking for Reordering Documents and Producing Summaries.” SIGIR 1998, ACM, pp. 335–336. DOI: 10.1145/290941.291025. **Identity/URL:** verified through the authors' publication page and full paper; publisher DOI access failed. **Checked:** 2026-10-19.

**C-052 — yes:** The report's MMR relevance-minus-redundancy form is supported. Its chosen weight and demonstration counts are expressly proposed starting settings, assessed in C-VEC-15.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [author publication page](https://www.cs.cmu.edu/~jade/) identifies the work. The [author-hosted full paper](https://www.cs.cmu.edu/~jgc/publication/The_Use_MMR_Diversity_Based_LTMIR_1998.pdf) defines a tunable balance of query relevance and redundancy against already selected material. This is the foundation for the report's greedy MMR equation. The original setting is document reranking and summarisation. It neither specifies 0.7 as a universal weight nor tests DMW few-shot extraction.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

It neither specifies 0.7 as a universal weight nor tests DMW few-shot extraction.

## Ours vs theirs

It neither specifies 0.7 as a universal weight nor tests DMW few-shot extraction.

No source-specific accepted implementation comparison is established here. Read [LIT-052 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-052--maximal-marginal-relevance) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: It neither specifies 0.7 as a universal weight nor tests DMW few-shot extraction.

Reading status: **skimmed**. Coverage: Author publication page; author-hosted paper and MMR definition. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-052 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** LIT-052, Jaime Carbonell and Jade Goldstein, [author-hosted SIGIR 1998 paper](https://www.cs.cmu.edu/~jgc/publication/The_Use_MMR_Diversity_Based_LTMIR_1998.pdf)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

MMR equation supports tunable relevance versus redundancy, not a universal lambda or full coverage guarantee.

### Checks, version and read scope

MMR equation supports tunable relevance versus redundancy, not a universal lambda or full coverage guarantee.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-60 | Skill-Based Few-Shot Selection is Ye et al. 2022 and introduces MMR. | no | LIT-299 is An and coauthors, 2023, and proposes Skill-KNN. Carbonell/Goldstein introduced MMR, LIT-052. |
| GEM-CL-VEC-63 | lambda=0.65, coverage_weight=0.15, top50 and k5 are optimal for DMW. | not verifiable | These are proposed parameters. No cited historical ablation validates them; lambda conventions differ (LIT-052/340/341). |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is MMR equation supports tunable relevance versus redundancy, not a universal lambda or full coverage guarantee.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for The Use of MMR, Diversity-Based Reranking for Reordering Documents and Producing Summaries evidence within [[Embeddings and vector indexes]]. MMR equation supports tunable relevance versus redundancy, not a universal lambda or full coverage guarantee.

### Ours vs theirs

MMR equation supports tunable relevance versus redundancy, not a universal lambda or full coverage guarantee. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? MMR equation supports tunable relevance versus redundancy, not a universal lambda or full coverage guarantee.

Related source identities: [[gem299-skill-knn|LIT-299]], [[gem340-dicl|LIT-340]], [[gem341-in-context-learning-handbook|LIT-341]].
