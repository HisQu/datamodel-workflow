---
key: "gem286-lancedb-official-operational-documentation-cluster"
aliases: ["LIT-286"]
lit_ids: ["LIT-286"]
status: "skimmed"
read: "Read [overview](https://docs.lancedb.com/), [FAQ](https://docs.lancedb.com/faq/faq-oss), [performance](https://docs.lancedb.com/performance) and [reindexing](https://docs.lancedb.com/indexing/reindexing). They support embedded local storage, scalar indexes, `IVF_RQ`, prefiltering, exhaustive search of unindexed rows, and manual OSS `optimize()`. Cleanup defaults to seven days; compaction can temporarily increase disk use. Gemini's incremental-maintenance description is supported. Arbitrary exact-k completeness, <350 MB memory, constant filtered latency, live directory copying and few-second server optimization are not guarantees. The repository and Python API are reused LIT-041, not new identities."
evidence_scope: "Read [overview](https://docs.lancedb.com/), [FAQ](https://docs.lancedb.com/faq/faq-oss), [performance](https://docs.lancedb.com/performance) and [reindexing](https://docs.lancedb.com/indexing/reindexing). They support embedded local storage, scalar indexes, `IVF_RQ`, prefiltering, exhaustive search of unindexed rows, and manual OSS `optimize()`. Cleanup defaults to seven days; compaction can temporarily increase disk use. Gemini's incremental-maintenance description is supported. Arbitrary exact-k completeness, <350 MB memory, constant filtered latency, live directory copying and few-second server optimization are not guarantees. The repository and Python API are reused LIT-041, not new identities.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "mixed_source_cluster"
tags: ["retrieval"]
---
<!-- meta -->
# LanceDB

**LanceDB contributors** | *LanceDB OSS FAQ*, *Performance Tips and Best Practices*, *Keeping Indexes Up-to-Date with Reindexing* | year not recorded

**Full citation:** LanceDB contributors. *LanceDB*, *LanceDB OSS FAQ*, *Performance Tips and Best Practices*, *Keeping Indexes Up-to-Date with Reindexing*. Official undated living documentation, retrieved 2026-10-19. **Identity verified: yes. Support: partly.**

No local open-access PDF recorded; this may be a document or software source. | https://docs.lancedb.com/ | https://docs.lancedb.com/faq/faq-oss | https://docs.lancedb.com/performance | https://docs.lancedb.com/indexing/reindexing

Key: `gem286-lancedb-official-operational-documentation-cluster` | Area: `retrieval` | Type: `mixed_source_cluster`

LIT IDs: LIT-286

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "Read [overview](https://docs.lancedb.com/), [FAQ](https://docs.lancedb.com/faq/faq-oss), [performance](https://docs.lancedb.com/performance) and [reindexing](https://docs.lancedb.com/indexing/reindexing). They support embedded local storage, scalar indexes, `IVF_RQ`, prefiltering, exhaustive search of unindexed rows, and manual OSS `optimize()`. Cleanup defaults to seven days; compaction can temporarily increase disk use. Gemini's incremental-maintenance description is supported. Arbitrary exact-k completeness, <350 MB memory, constant filtered latency, live directory copying and few-second server optimization are not guarantees. The repository and Python API are reused LIT-041, not new identities.",
  "claims": "| GEM-CL-VEC-01 | LanceDB/FastEmbed is the optimal DMW stack. | not verifiable | Feature evidence is real, but no shared DMW workload compares this stack with v1 or the earlier report's SQLite/USearch preference (LIT-280-290). |\n| GEM-CL-VEC-07 | LanceDB is embedded, disk-oriented and Apache-2.0. | yes | Official overview, FAQ, repository and API support this feature bundle (LIT-041/286). |\n| GEM-CL-VEC-12 | LanceDB prefiltering ensures each returned row satisfies the predicate. | yes | This narrower guarantee is explicitly documented in LIT-286; exact recall is separate. |\n| GEM-CL-VEC-14 | IVF/HNSW and scalar-index choices affect selective-filter behaviour. | partly | LIT-286 gives tuning guidance and HNSW latency-variance warnings. It does not establish constant performance for every RQ/PQ scope. |\n| GEM-CL-VEC-15 | LanceDB searches unindexed deltas and optimize updates indexes/compacts/prunes. | yes | LIT-286 directly documents these operations; fast_search can deliberately omit unindexed rows. |\n| GEM-CL-VEC-92 | IVF_RaBitQ is the verified Python API index_type string. | no | The opened API lists IVF_RQ. The report mixes conceptual names, literals and a code sample using the correct IVF_RQ spelling (LIT-041/286). |\n| GEM-CL-VEC-101 | LanceDB FAQ reports 100k pairs of 1000d vectors computed in under 20ms. | yes | LIT-286's FAQ states this vendor benchmark. It does not identify the complete DMW filtered query or establish the report's 160k/1M scan forecasts. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Read [overview](https://docs.lancedb.com/), [FAQ](https://docs.lancedb.com/faq/faq-oss), [performance](https://docs.lancedb.com/performance) and [reindexing](https://docs.lancedb.com/indexing/reindexing). They support embedded local storage, scalar indexes, `IVF_RQ`, prefiltering, exhaustive search of unindexed rows, and manual OSS `optimize()`. Cleanup defaults to seven days; compaction can temporarily increase disk use. Gemini's incremental-maintenance description is supported. Arbitrary exact-k completeness, <350 MB memory, constant filtered latency, live directory copying and few-second server optimization are not guarantees. The repository and Python API are reused LIT-041, not new identities.",
  "evidence_scope": "Read [overview](https://docs.lancedb.com/), [FAQ](https://docs.lancedb.com/faq/faq-oss), [performance](https://docs.lancedb.com/performance) and [reindexing](https://docs.lancedb.com/indexing/reindexing). They support embedded local storage, scalar indexes, `IVF_RQ`, prefiltering, exhaustive search of unindexed rows, and manual OSS `optimize()`. Cleanup defaults to seven days; compaction can temporarily increase disk use. Gemini's incremental-maintenance description is supported. Arbitrary exact-k completeness, <350 MB memory, constant filtered latency, live directory copying and few-second server optimization are not guarantees. The repository and Python API are reused LIT-041, not new identities.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-286 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** LanceDB contributors. *LanceDB*, *LanceDB OSS FAQ*, *Performance Tips and Best Practices*, *Keeping Indexes Up-to-Date with Reindexing*. Official undated living documentation, retrieved 2026-10-19. **Identity verified: yes. Support: partly.**

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Read [overview](https://docs.lancedb.com/), [FAQ](https://docs.lancedb.com/faq/faq-oss), [performance](https://docs.lancedb.com/performance) and [reindexing](https://docs.lancedb.com/indexing/reindexing). They support embedded local storage, scalar indexes, `IVF_RQ`, prefiltering, exhaustive search of unindexed rows, and manual OSS `optimize()`. Cleanup defaults to seven days; compaction can temporarily increase disk use. Gemini's incremental-maintenance description is supported. Arbitrary exact-k completeness, <350 MB memory, constant filtered latency, live directory copying and few-second server optimization are not guarantees. The repository and Python API are reused LIT-041, not new identities.

### Checks, version and read scope

Read [overview](https://docs.lancedb.com/), [FAQ](https://docs.lancedb.com/faq/faq-oss), [performance](https://docs.lancedb.com/performance) and [reindexing](https://docs.lancedb.com/indexing/reindexing). They support embedded local storage, scalar indexes, `IVF_RQ`, prefiltering, exhaustive search of unindexed rows, and manual OSS `optimize()`. Cleanup defaults to seven days; compaction can temporarily increase disk use. Gemini's incremental-maintenance description is supported. Arbitrary exact-k completeness, <350 MB memory, constant filtered latency, live directory copying and few-second server optimization are not guarantees. The repository and Python API are reused LIT-041, not new identities.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-01 | LanceDB/FastEmbed is the optimal DMW stack. | not verifiable | Feature evidence is real, but no shared DMW workload compares this stack with v1 or the earlier report's SQLite/USearch preference (LIT-280-290). |
| GEM-CL-VEC-07 | LanceDB is embedded, disk-oriented and Apache-2.0. | yes | Official overview, FAQ, repository and API support this feature bundle (LIT-041/286). |
| GEM-CL-VEC-12 | LanceDB prefiltering ensures each returned row satisfies the predicate. | yes | This narrower guarantee is explicitly documented in LIT-286; exact recall is separate. |
| GEM-CL-VEC-14 | IVF/HNSW and scalar-index choices affect selective-filter behaviour. | partly | LIT-286 gives tuning guidance and HNSW latency-variance warnings. It does not establish constant performance for every RQ/PQ scope. |
| GEM-CL-VEC-15 | LanceDB searches unindexed deltas and optimize updates indexes/compacts/prunes. | yes | LIT-286 directly documents these operations; fast_search can deliberately omit unindexed rows. |
| GEM-CL-VEC-92 | IVF_RaBitQ is the verified Python API index_type string. | no | The opened API lists IVF_RQ. The report mixes conceptual names, literals and a code sample using the correct IVF_RQ spelling (LIT-041/286). |
| GEM-CL-VEC-101 | LanceDB FAQ reports 100k pairs of 1000d vectors computed in under 20ms. | yes | LIT-286's FAQ states this vendor benchmark. It does not identify the complete DMW filtered query or establish the report's 160k/1M scan forecasts. |

### Numbers and setup limits

Arbitrary exact-k completeness, <350 MB memory, constant filtered latency, live directory copying and few-second server optimization are not guarantees. The repository and Python API are reused LIT-041, not new identities.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for LanceDB evidence within [[Embeddings and vector indexes]]. Read [overview](https://docs.lancedb.com/), [FAQ](https://docs.lancedb.com/faq/faq-oss), [performance](https://docs.lancedb.com/performance) and [reindexing](https://docs.lancedb.com/indexing/reindexing).

### Ours vs theirs

Arbitrary exact-k completeness, <350 MB memory, constant filtered latency, live directory copying and few-second server optimization are not guarantees. The repository and Python API are reused LIT-041, not new identities. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Arbitrary exact-k completeness, <350 MB memory, constant filtered latency, live directory copying and few-second server optimization are not guarantees. The repository and Python API are reused LIT-041, not new identities.

Related source identities: [[lancedbndpython|LIT-041]], [[gem280-embedded-vector-databases-for-go|LIT-280]], [[gem281-duckdb-practical-guide|LIT-281]], [[gem282-lancedb-rabitq-feature-and-benchmark|LIT-282]], [[gem283-embedded-database-comparison|LIT-283]], [[gem284-sqlite-vec-release-and-roadmap-cluster|LIT-284]], [[gem285-node-sqlite-tutorial|LIT-285]], [[gem287-local-embedding-comparison|LIT-287]], [[gem288-decoding-bullinger-letters|LIT-288]], [[gem289-fastembed-official-runtime-and-model-cluster|LIT-289]], [[gem290-runtime-memory-comparison|LIT-290]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
