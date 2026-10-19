---
key: "gem284-sqlite-vec-release-and-roadmap-cluster"
aliases: ["LIT-284"]
lit_ids: ["LIT-284"]
status: "skimmed"
read: "Opened [launch](https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html), [issue #25](https://github.com/asg017/sqlite-vec/issues/25), [release](https://github.com/asg017/sqlite-vec/releases/tag/v0.1.9), citation 53's author announcement and [HN discussion](https://news.ycombinator.com/item?id=40244090). Launch benchmarks explain exact scans, SIMD, dimension/quantization trade-offs and a hardware-dependent practical ceiling. Release metadata confirms v0.1.9 as latest non-prerelease when checked. Gemini's exact-versus-ANN distinction is supported for stable vec0. The 2024 benchmarks do not certify v0.1.9 performance, <100 MB RAM, or one universal 250k crossover. Experimental ANN discussion is not a stable feature promise. Existing query/metadata documentation retains LIT-032."
evidence_scope: "Opened [launch](https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html), [issue #25](https://github.com/asg017/sqlite-vec/issues/25), [release](https://github.com/asg017/sqlite-vec/releases/tag/v0.1.9), citation 53's author announcement and [HN discussion](https://news.ycombinator.com/item?id=40244090). Launch benchmarks explain exact scans, SIMD, dimension/quantization trade-offs and a hardware-dependent practical ceiling. Release metadata confirms v0.1.9 as latest non-prerelease when checked. Gemini's exact-versus-ANN distinction is supported for stable vec0. The 2024 benchmarks do not certify v0.1.9 performance, <100 MB RAM, or one universal 250k crossover. Experimental ANN discussion is not a stable feature promise. Existing query/metadata documentation retains LIT-032.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "mixed_source_cluster"
tags: ["retrieval"]
---
<!-- meta -->
# Introducing sqlite-vec v0.1.0: a vector search SQLite extension that runs everywhere

**Alex Garcia and sqlite-vec contributors** | author blog, 2024-08-02 | 2024

**Full citation:** Alex Garcia and sqlite-vec contributors. *Introducing sqlite-vec v0.1.0: a vector search SQLite extension that runs everywhere*, author blog, 2024-08-02; *Tracking issue: ANN Index*, GitHub #25, living discussion; author launch posts on Reddit and Hacker News, 2024; *v0.1.9 Bug fix for DELETE operations*, release 2026-03-31. **Identity verified: yes. Support: partly.**

No local open-access PDF recorded; this may be a document or software source. | https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html | https://github.com/asg017/sqlite-vec/issues/25 | https://github.com/asg017/sqlite-vec/releases/tag/v0.1.9 | https://news.ycombinator.com/item?id=40244090

Key: `gem284-sqlite-vec-release-and-roadmap-cluster` | Area: `retrieval` | Type: `mixed_source_cluster`

LIT IDs: LIT-284

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "url_verification_scope": "The completed audit reports opening all four verified_urls: the launch article, ANN issue, v0.1.9 release and HN discussion. Access covers the recorded launch benchmarks, release metadata and discussions. No new retrieval, open-access PDF or additional full-text reading is asserted.",
  "identity_verified": true,
  "summary": "Opened [launch](https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html), [issue #25](https://github.com/asg017/sqlite-vec/issues/25), [release](https://github.com/asg017/sqlite-vec/releases/tag/v0.1.9), citation 53's author announcement and [HN discussion](https://news.ycombinator.com/item?id=40244090). Launch benchmarks explain exact scans, SIMD, dimension/quantization trade-offs and a hardware-dependent practical ceiling. Release metadata confirms v0.1.9 as latest non-prerelease when checked. Gemini's exact-versus-ANN distinction is supported for stable vec0. The 2024 benchmarks do not certify v0.1.9 performance, <100 MB RAM, or one universal 250k crossover. Experimental ANN discussion is not a stable feature promise. Existing query/metadata documentation retains LIT-032.",
  "claims": "| GEM-CL-VEC-01 | LanceDB/FastEmbed is the optimal DMW stack. | not verifiable | Feature evidence is real, but no shared DMW workload compares this stack with v1 or the earlier report's SQLite/USearch preference (LIT-280-290). |\n| GEM-CL-VEC-04 | sqlite-vec stable v0.1.9 exists and is the latest non-prerelease at check time. | yes | Opened official release and release API: tag v0.1.9, published 2026-03-31 (LIT-284). |\n| GEM-CL-VEC-05 | Stable sqlite-vec vec0 is exhaustive; prerelease ANN work is separate. | yes | LIT-032/284 distinguish stable exact search and experimental roadmap work. |\n| GEM-CL-VEC-06 | Exact scans have a universal 250k/100ms ceiling and are 100-1000 times slower at 1M. | not verifiable | Launch and Go tutorial workloads differ. Dimensionality, quantization, hardware, filters and cache state alter the crossover (LIT-280/284/285). |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Opened [launch](https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html), [issue #25](https://github.com/asg017/sqlite-vec/issues/25), [release](https://github.com/asg017/sqlite-vec/releases/tag/v0.1.9), citation 53's author announcement and [HN discussion](https://news.ycombinator.com/item?id=40244090). Launch benchmarks explain exact scans, SIMD, dimension/quantization trade-offs and a hardware-dependent practical ceiling. Release metadata confirms v0.1.9 as latest non-prerelease when checked. Gemini's exact-versus-ANN distinction is supported for stable vec0. The 2024 benchmarks do not certify v0.1.9 performance, <100 MB RAM, or one universal 250k crossover. Experimental ANN discussion is not a stable feature promise. Existing query/metadata documentation retains LIT-032.",
  "evidence_scope": "Opened [launch](https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html), [issue #25](https://github.com/asg017/sqlite-vec/issues/25), [release](https://github.com/asg017/sqlite-vec/releases/tag/v0.1.9), citation 53's author announcement and [HN discussion](https://news.ycombinator.com/item?id=40244090). Launch benchmarks explain exact scans, SIMD, dimension/quantization trade-offs and a hardware-dependent practical ceiling. Release metadata confirms v0.1.9 as latest non-prerelease when checked. Gemini's exact-versus-ANN distinction is supported for stable vec0. The 2024 benchmarks do not certify v0.1.9 performance, <100 MB RAM, or one universal 250k crossover. Experimental ANN discussion is not a stable feature promise. Existing query/metadata documentation retains LIT-032.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-284 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Alex Garcia and sqlite-vec contributors. *Introducing sqlite-vec v0.1.0: a vector search SQLite extension that runs everywhere*, author blog, 2024-08-02; *Tracking issue: ANN Index*, GitHub #25, living discussion; author launch posts on Reddit and Hacker News, 2024; *v0.1.9 Bug fix for DELETE operations*, release 2026-03-31. **Identity verified: yes. Support: partly.**

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Opened [launch](https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html), [issue #25](https://github.com/asg017/sqlite-vec/issues/25), [release](https://github.com/asg017/sqlite-vec/releases/tag/v0.1.9), citation 53's author announcement and [HN discussion](https://news.ycombinator.com/item?id=40244090). Launch benchmarks explain exact scans, SIMD, dimension/quantization trade-offs and a hardware-dependent practical ceiling. Release metadata confirms v0.1.9 as latest non-prerelease when checked. Gemini's exact-versus-ANN distinction is supported for stable vec0. The 2024 benchmarks do not certify v0.1.9 performance, <100 MB RAM, or one universal 250k crossover. Experimental ANN discussion is not a stable feature promise. Existing query/metadata documentation retains LIT-032.

### Checks, version and read scope

Opened [launch](https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html), [issue #25](https://github.com/asg017/sqlite-vec/issues/25), [release](https://github.com/asg017/sqlite-vec/releases/tag/v0.1.9), citation 53's author announcement and [HN discussion](https://news.ycombinator.com/item?id=40244090). Launch benchmarks explain exact scans, SIMD, dimension/quantization trade-offs and a hardware-dependent practical ceiling. Release metadata confirms v0.1.9 as latest non-prerelease when checked. Gemini's exact-versus-ANN distinction is supported for stable vec0. The 2024 benchmarks do not certify v0.1.9 performance, <100 MB RAM, or one universal 250k crossover. Experimental ANN discussion is not a stable feature promise. Existing query/metadata documentation retains LIT-032.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-01 | LanceDB/FastEmbed is the optimal DMW stack. | not verifiable | Feature evidence is real, but no shared DMW workload compares this stack with v1 or the earlier report's SQLite/USearch preference (LIT-280-290). |
| GEM-CL-VEC-04 | sqlite-vec stable v0.1.9 exists and is the latest non-prerelease at check time. | yes | Opened official release and release API: tag v0.1.9, published 2026-03-31 (LIT-284). |
| GEM-CL-VEC-05 | Stable sqlite-vec vec0 is exhaustive; prerelease ANN work is separate. | yes | LIT-032/284 distinguish stable exact search and experimental roadmap work. |
| GEM-CL-VEC-06 | Exact scans have a universal 250k/100ms ceiling and are 100-1000 times slower at 1M. | not verifiable | Launch and Go tutorial workloads differ. Dimensionality, quantization, hardware, filters and cache state alter the crossover (LIT-280/284/285). |

### Numbers and setup limits

Opened [launch](https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html), [issue #25](https://github.com/asg017/sqlite-vec/issues/25), [release](https://github.com/asg017/sqlite-vec/releases/tag/v0.1.9), citation 53's author announcement and [HN discussion](https://news.ycombinator.com/item?id=40244090). Launch benchmarks explain exact scans, SIMD, dimension/quantization trade-offs and a hardware-dependent practical ceiling. Release metadata confirms v0.1.9 as latest non-prerelease when checked. Gemini's exact-versus-ANN distinction is supported for stable vec0. The 2024 benchmarks do not certify v0.1.9 performance, <100 MB RAM, or one universal 250k crossover. Existing query/metadata documentation retains LIT-032.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Introducing sqlite-vec v0.1.0: a vector search SQLite extension that runs everywhere evidence within [[Embeddings and vector indexes]]. Opened [launch](https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html), [issue #25](https://github.com/asg017/sqlite-vec/issues/25), [release](https://github.com/asg017/sqlite-vec/releases/tag/v0.1.9), citation 53's author announcement and [HN discussion](https://news.ycombinator.com/item?id=40244090).

### Ours vs theirs

The 2024 benchmarks do not certify v0.1.9 performance, <100 MB RAM, or one universal 250k crossover. Experimental ANN discussion is not a stable feature promise. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The 2024 benchmarks do not certify v0.1.9 performance, <100 MB RAM, or one universal 250k crossover. Experimental ANN discussion is not a stable feature promise.

Related source identities: [[garciandsqlitevec|LIT-032]], [[gem280-embedded-vector-databases-for-go|LIT-280]], [[gem281-duckdb-practical-guide|LIT-281]], [[gem282-lancedb-rabitq-feature-and-benchmark|LIT-282]], [[gem283-embedded-database-comparison|LIT-283]], [[gem285-node-sqlite-tutorial|LIT-285]], [[gem286-lancedb-official-operational-documentation-cluster|LIT-286]], [[gem287-local-embedding-comparison|LIT-287]], [[gem288-decoding-bullinger-letters|LIT-288]], [[gem289-fastembed-official-runtime-and-model-cluster|LIT-289]], [[gem290-runtime-memory-comparison|LIT-290]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
