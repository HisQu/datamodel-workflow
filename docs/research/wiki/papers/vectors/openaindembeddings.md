---
key: openaindembeddings
aliases: ["LIT-037"]
lit_ids: ["LIT-037"]
status: skimmed
relevance: useful
dmw: ["V-1", "V-3", "V-4", "V-5", "V-7", "V-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation_cluster
tags: ["vectors"]
---
<!-- meta -->
# Vector embeddings / text-embedding-3-small / text-embedding-3-large

**OpenAI** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** OpenAI. “Vector embeddings”; “text-embedding-3-small”; “text-embedding-3-large.” Official API documentation, undated living pages, retrieved 2026-10-19. **Identity/URL:** verified; old platform URLs redirect to the developer documentation. **Checked:** 2026-10-19.

Primary evidence: [source 1](https://developers.openai.com/api/docs/guides/embeddings) · [source 2](https://developers.openai.com/api/docs/models/text-embedding-3-small) · [source 3](https://developers.openai.com/api/docs/models/text-embedding-3-large)

Stable key: `openaindembeddings` · LIT aliases: LIT-037 · Area: `vectors`
<!-- /meta -->

## Claims

Origin: [LIT-037 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-037--openai-embedding-guide-and-model-pages-cluster). Report: [supplied original](../../../2026-10-20-gpt6-pro/vector-search.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** OpenAI. “Vector embeddings”; “text-embedding-3-small”; “text-embedding-3-large.” Official API documentation, undated living pages, retrieved 2026-10-19. **Identity/URL:** verified; old platform URLs redirect to the developer documentation. **Checked:** 2026-10-19.

**C-037 — yes:** The report accurately attributes these API defaults, dimension reduction, prices and vendor description. Its ranking of API candidates for DMW is not established by this documentation.

## Numbers

Documented defaults 1536/3072 dimensions and $0.02/$0.13 per million tokens on the check date; no DMW quality result.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The [guide](https://developers.openai.com/api/docs/guides/embeddings) documents default dimensions of 1536 and 3072 and the dimensions parameter. The [small model page](https://developers.openai.com/api/docs/models/text-embedding-3-small) lists $0.02 per million tokens; the [large page](https://developers.openai.com/api/docs/models/text-embedding-3-large) lists $0.13. Large's English/non-English quality description is attributed to OpenAI. None of these pages measures historical Latin, abbreviation expansion or DMW extraction.

## For DMW

Design references: `V-1`, `V-3`, `V-4`, `V-5`, `V-7`, `V-8`. Topic: [[Embeddings and vector indexes]].

None of these pages measures historical Latin, abbreviation expansion or DMW extraction.

## Ours vs theirs

None of these pages measures historical Latin, abbreviation expansion or DMW extraction.

No source-specific accepted implementation comparison is established here. Read [LIT-037 in the completed audit](../../../literature/embeddings-and-vector-indexes.md#lit-037--openai-embedding-guide-and-model-pages-cluster) and [[Embeddings and vector indexes]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: None of these pages measures historical Latin, abbreviation expansion or DMW extraction.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-037 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** LIT-037, OpenAI, [small model](https://developers.openai.com/api/docs/models/text-embedding-3-small), [large model](https://developers.openai.com/api/docs/models/text-embedding-3-large)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Model prices/defaults support the list-price arithmetic; no historical-quality or universal truncation-loss ranking.

### Checks, version and read scope

Model prices/defaults support the list-price arithmetic; no historical-quality or universal truncation-loss ranking.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-37 | OpenAI small/large list rates are $0.02/$0.13 per million tokens. | yes | Primary model pages, reused LIT-037, support the checked rates. They are observations as of 2026-10-19. |
| GEM-CL-VEC-39 | Matryoshka truncation universally loses only 2-5% quality or no ranking quality. | no | LIT-348/343/037 support trained dimensionality reduction, not a task-independent loss bound. Re-normalization/revision can matter. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Model prices/defaults support the list-price arithmetic; no historical-quality or universal truncation-loss ranking.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Vector embeddings / text-embedding-3-small / text-embedding-3-large evidence within [[Embeddings and vector indexes]]. Model prices/defaults support the list-price arithmetic; no historical-quality or universal truncation-loss ranking.

### Ours vs theirs

Model prices/defaults support the list-price arithmetic; no historical-quality or universal truncation-loss ranking. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Model prices/defaults support the list-price arithmetic; no historical-quality or universal truncation-loss ranking.

Related source identities: [[gem343-jina-v3-model-card|LIT-343]], [[gem348-matryoshka-representation-learning-supplemental-resolution|LIT-348]].
