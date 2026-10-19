---
key: "gem287-local-embedding-comparison"
aliases: ["LIT-287"]
lit_ids: ["LIT-287"]
status: "skimmed"
read: "The method and tables report 100 graded queries, four modern document domains and Apple M3 Pro throughput. They do not test historical Latin/ENHG. Reported Nomic speed is 580 chunks/s, but no released runs were reproduced. The article lists Jina at 220 chunks/s, while Gemini gives about 120. Other table/caption scores differ within the article. E5-base's 280 chunks/s is not one of its tested rows. Original model cards LIT-342-345 verify configurations, not these speeds or DMW quality."
evidence_scope: "The method and tables report 100 graded queries, four modern document domains and Apple M3 Pro throughput. They do not test historical Latin/ENHG. Reported Nomic speed is 580 chunks/s, but no released runs were reproduced. The article lists Jina at 220 chunks/s, while Gemini gives about 120. Other table/caption scores differ within the article. E5-base's 280 chunks/s is not one of its tested rows. Original model cards LIT-342-345 verify configurations, not these speeds or DMW quality.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["retrieval"]
---
<!-- meta -->
# Best Local Embedding Models for RAG 2026: 6 Models Tested

**Hans Kuepper** | PromptQuorum, published 2026-05-07, modified 2026-09-01 in page metadata | 2026

**Full citation:** Hans Kuepper. *Best Local Embedding Models for RAG 2026: 6 Models Tested*. PromptQuorum, published 2026-05-07, modified 2026-09-01 in page metadata. **Identity verified: yes. Support: partly.** [Working supplied article](https://www.promptquorum.com/power-local-llm/best-embedding-models-local-rag-2026).

No local open-access PDF recorded; this may be a document or software source. | https://www.promptquorum.com/power-local-llm/best-embedding-models-local-rag-2026

Key: `gem287-local-embedding-comparison` | Area: `retrieval` | Type: `document`

LIT IDs: LIT-287

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The method and tables report 100 graded queries, four modern document domains and Apple M3 Pro throughput. They do not test historical Latin/ENHG. Reported Nomic speed is 580 chunks/s, but no released runs were reproduced. The article lists Jina at 220 chunks/s, while Gemini gives about 120. Other table/caption scores differ within the article. E5-base's 280 chunks/s is not one of its tested rows. Original model cards LIT-342-345 verify configurations, not these speeds or DMW quality.",
  "claims": "| GEM-CL-VEC-01 | LanceDB/FastEmbed is the optimal DMW stack. | not verifiable | Feature evidence is real, but no shared DMW workload compares this stack with v1 or the earlier report's SQLite/USearch preference (LIT-280-290). |\n| GEM-CL-VEC-32 | 580 chunks/s and 93% EN-to-DE/FR establish historical Latin/ENHG retrieval quality. | not verifiable | LIT-287 reports modern-domain results with no DMW validation or reproduced runs. The percentages are not historical-language evidence. |\n| GEM-CL-VEC-103 | The report accurately copies the local comparison's complete CPU-rate table. | no | LIT-287 lists Jina at 220 chunks/s where the report gives about 120; E5 rates are not tested rows. Other page tables/captions also vary. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "The method and tables report 100 graded queries, four modern document domains and Apple M3 Pro throughput. They do not test historical Latin/ENHG. Reported Nomic speed is 580 chunks/s, but no released runs were reproduced. The article lists Jina at 220 chunks/s, while Gemini gives about 120. Other table/caption scores differ within the article. E5-base's 280 chunks/s is not one of its tested rows. Original model cards LIT-342-345 verify configurations, not these speeds or DMW quality.",
  "evidence_scope": "The method and tables report 100 graded queries, four modern document domains and Apple M3 Pro throughput. They do not test historical Latin/ENHG. Reported Nomic speed is 580 chunks/s, but no released runs were reproduced. The article lists Jina at 220 chunks/s, while Gemini gives about 120. Other table/caption scores differ within the article. E5-base's 280 chunks/s is not one of its tested rows. Original model cards LIT-342-345 verify configurations, not these speeds or DMW quality.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-287 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Hans Kuepper. *Best Local Embedding Models for RAG 2026: 6 Models Tested*. PromptQuorum, published 2026-05-07, modified 2026-09-01 in page metadata. **Identity verified: yes. Support: partly.** [Working supplied article](https://www.promptquorum.com/power-local-llm/best-embedding-models-local-rag-2026).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The method and tables report 100 graded queries, four modern document domains and Apple M3 Pro throughput. They do not test historical Latin/ENHG. Reported Nomic speed is 580 chunks/s, but no released runs were reproduced. The article lists Jina at 220 chunks/s, while Gemini gives about 120. Other table/caption scores differ within the article. E5-base's 280 chunks/s is not one of its tested rows. Original model cards LIT-342-345 verify configurations, not these speeds or DMW quality.

### Checks, version and read scope

The method and tables report 100 graded queries, four modern document domains and Apple M3 Pro throughput. They do not test historical Latin/ENHG. Reported Nomic speed is 580 chunks/s, but no released runs were reproduced. The article lists Jina at 220 chunks/s, while Gemini gives about 120. Other table/caption scores differ within the article. E5-base's 280 chunks/s is not one of its tested rows. Original model cards LIT-342-345 verify configurations, not these speeds or DMW quality.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-01 | LanceDB/FastEmbed is the optimal DMW stack. | not verifiable | Feature evidence is real, but no shared DMW workload compares this stack with v1 or the earlier report's SQLite/USearch preference (LIT-280-290). |
| GEM-CL-VEC-32 | 580 chunks/s and 93% EN-to-DE/FR establish historical Latin/ENHG retrieval quality. | not verifiable | LIT-287 reports modern-domain results with no DMW validation or reproduced runs. The percentages are not historical-language evidence. |
| GEM-CL-VEC-103 | The report accurately copies the local comparison's complete CPU-rate table. | no | LIT-287 lists Jina at 220 chunks/s where the report gives about 120; E5 rates are not tested rows. Other page tables/captions also vary. |

### Numbers and setup limits

The method and tables report 100 graded queries, four modern document domains and Apple M3 Pro throughput. Reported Nomic speed is 580 chunks/s, but no released runs were reproduced. The article lists Jina at 220 chunks/s, while Gemini gives about 120. E5-base's 280 chunks/s is not one of its tested rows. Original model cards LIT-342-345 verify configurations, not these speeds or DMW quality.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Best Local Embedding Models for RAG 2026: 6 Models Tested evidence within [[Embeddings and vector indexes]]. They do not test historical Latin/ENHG. Original model cards LIT-342-345 verify configurations, not these speeds or DMW quality.

### Ours vs theirs

They do not test historical Latin/ENHG. Reported Nomic speed is 580 chunks/s, but no released runs were reproduced. E5-base's 280 chunks/s is not one of its tested rows. Original model cards LIT-342-345 verify configurations, not these speeds or DMW quality. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? They do not test historical Latin/ENHG. Reported Nomic speed is 580 chunks/s, but no released runs were reproduced. E5-base's 280 chunks/s is not one of its tested rows. Original model cards LIT-342-345 verify configurations, not these speeds or DMW quality.

Related source identities: [[gem280-embedded-vector-databases-for-go|LIT-280]], [[gem281-duckdb-practical-guide|LIT-281]], [[gem282-lancedb-rabitq-feature-and-benchmark|LIT-282]], [[gem283-embedded-database-comparison|LIT-283]], [[gem284-sqlite-vec-release-and-roadmap-cluster|LIT-284]], [[gem285-node-sqlite-tutorial|LIT-285]], [[gem286-lancedb-official-operational-documentation-cluster|LIT-286]], [[gem288-decoding-bullinger-letters|LIT-288]], [[gem289-fastembed-official-runtime-and-model-cluster|LIT-289]], [[gem290-runtime-memory-comparison|LIT-290]], [[gem342-nomic-multilingual-moe-model-card|LIT-342]], [[gem343-jina-v3-model-card|LIT-343]], [[gem344-multilingual-e5-base-card|LIT-344]], [[gem230-bge-m3|LIT-345]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
