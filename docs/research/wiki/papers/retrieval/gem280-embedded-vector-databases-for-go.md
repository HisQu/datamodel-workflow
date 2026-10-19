---
key: "gem280-embedded-vector-databases-for-go"
aliases: ["LIT-280"]
lit_ids: ["LIT-280"]
status: "skimmed"
read: "The candidate analysis and benchmark table describe a Go workload of 100k vectors on an M2 Pro with 32 GB. They report a slow sqlite-vec scan and a faster LanceDB approximation. The article also incorrectly says sqlite-vec has no quantization; LIT-032/284 document binary vectors. Gemini attributes million-vector memory/latency rankings and inevitable laptop OOMs to this source. The measurement is a different workload, has no reproduced runs here, and does not establish those general predictions. Primary feature checks are LIT-032/041/043/044."
evidence_scope: "The candidate analysis and benchmark table describe a Go workload of 100k vectors on an M2 Pro with 32 GB. They report a slow sqlite-vec scan and a faster LanceDB approximation. The article also incorrectly says sqlite-vec has no quantization; LIT-032/284 document binary vectors. Gemini attributes million-vector memory/latency rankings and inevitable laptop OOMs to this source. The measurement is a different workload, has no reproduced runs here, and does not establish those general predictions. Primary feature checks are LIT-032/041/043/044.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["retrieval"]
---
<!-- meta -->
# Embedded Vector Databases for Go in 2026: chromem-go vs sqlite-vec vs Bleve vs LanceDB

**Shaharia Azam** | Author website, 2026-04-25 | 2026

**Full citation:** Shaharia Azam. *Embedded Vector Databases for Go in 2026: chromem-go vs sqlite-vec vs Bleve vs LanceDB*. Author website, 2026-04-25. **Identity verified: yes. Support: partly.** [Working supplied article](https://shaharia.com/blog/choosing-embeddable-vector-database-go-application/).

No local open-access PDF recorded; this may be a document or software source. | https://shaharia.com/blog/choosing-embeddable-vector-database-go-application/

Key: `gem280-embedded-vector-databases-for-go` | Area: `retrieval` | Type: `document`

LIT IDs: LIT-280

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-04-25",
  "identity_verified": true,
  "summary": "The candidate analysis and benchmark table describe a Go workload of 100k vectors on an M2 Pro with 32 GB. They report a slow sqlite-vec scan and a faster LanceDB approximation. The article also incorrectly says sqlite-vec has no quantization; LIT-032/284 document binary vectors. Gemini attributes million-vector memory/latency rankings and inevitable laptop OOMs to this source. The measurement is a different workload, has no reproduced runs here, and does not establish those general predictions. Primary feature checks are LIT-032/041/043/044.",
  "claims": "| GEM-CL-VEC-01 | LanceDB/FastEmbed is the optimal DMW stack. | not verifiable | Feature evidence is real, but no shared DMW workload compares this stack with v1 or the earlier report's SQLite/USearch preference (LIT-280-290). |\n| GEM-CL-VEC-06 | Exact scans have a universal 250k/100ms ceiling and are 100-1000 times slower at 1M. | not verifiable | Launch and Go tutorial workloads differ. Dimensionality, quantization, hardware, filters and cache state alter the crossover (LIT-280/284/285). |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "The candidate analysis and benchmark table describe a Go workload of 100k vectors on an M2 Pro with 32 GB. They report a slow sqlite-vec scan and a faster LanceDB approximation. The article also incorrectly says sqlite-vec has no quantization; LIT-032/284 document binary vectors. Gemini attributes million-vector memory/latency rankings and inevitable laptop OOMs to this source. The measurement is a different workload, has no reproduced runs here, and does not establish those general predictions. Primary feature checks are LIT-032/041/043/044.",
  "evidence_scope": "The candidate analysis and benchmark table describe a Go workload of 100k vectors on an M2 Pro with 32 GB. They report a slow sqlite-vec scan and a faster LanceDB approximation. The article also incorrectly says sqlite-vec has no quantization; LIT-032/284 document binary vectors. Gemini attributes million-vector memory/latency rankings and inevitable laptop OOMs to this source. The measurement is a different workload, has no reproduced runs here, and does not establish those general predictions. Primary feature checks are LIT-032/041/043/044.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-280 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Shaharia Azam. *Embedded Vector Databases for Go in 2026: chromem-go vs sqlite-vec vs Bleve vs LanceDB*. Author website, 2026-04-25. **Identity verified: yes. Support: partly.** [Working supplied article](https://shaharia.com/blog/choosing-embeddable-vector-database-go-application/).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The candidate analysis and benchmark table describe a Go workload of 100k vectors on an M2 Pro with 32 GB. They report a slow sqlite-vec scan and a faster LanceDB approximation. The article also incorrectly says sqlite-vec has no quantization; LIT-032/284 document binary vectors. Gemini attributes million-vector memory/latency rankings and inevitable laptop OOMs to this source. The measurement is a different workload, has no reproduced runs here, and does not establish those general predictions. Primary feature checks are LIT-032/041/043/044.

### Checks, version and read scope

The candidate analysis and benchmark table describe a Go workload of 100k vectors on an M2 Pro with 32 GB. They report a slow sqlite-vec scan and a faster LanceDB approximation. The article also incorrectly says sqlite-vec has no quantization; LIT-032/284 document binary vectors. Gemini attributes million-vector memory/latency rankings and inevitable laptop OOMs to this source. The measurement is a different workload, has no reproduced runs here, and does not establish those general predictions. Primary feature checks are LIT-032/041/043/044.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-01 | LanceDB/FastEmbed is the optimal DMW stack. | not verifiable | Feature evidence is real, but no shared DMW workload compares this stack with v1 or the earlier report's SQLite/USearch preference (LIT-280-290). |
| GEM-CL-VEC-06 | Exact scans have a universal 250k/100ms ceiling and are 100-1000 times slower at 1M. | not verifiable | Launch and Go tutorial workloads differ. Dimensionality, quantization, hardware, filters and cache state alter the crossover (LIT-280/284/285). |

### Numbers and setup limits

The candidate analysis and benchmark table describe a Go workload of 100k vectors on an M2 Pro with 32 GB. The article also incorrectly says sqlite-vec has no quantization; LIT-032/284 document binary vectors. Gemini attributes million-vector memory/latency rankings and inevitable laptop OOMs to this source. The measurement is a different workload, has no reproduced runs here, and does not establish those general predictions. Primary feature checks are LIT-032/041/043/044.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Embedded Vector Databases for Go in 2026: chromem-go vs sqlite-vec vs Bleve vs LanceDB evidence within [[Embeddings and vector indexes]]. The candidate analysis and benchmark table describe a Go workload of 100k vectors on an M2 Pro with 32 GB.

### Ours vs theirs

The article also incorrectly says sqlite-vec has no quantization; LIT-032/284 document binary vectors. The measurement is a different workload, has no reproduced runs here, and does not establish those general predictions. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The article also incorrectly says sqlite-vec has no quantization; LIT-032/284 document binary vectors. The measurement is a different workload, has no reproduced runs here, and does not establish those general predictions.

Related source identities: [[garciandsqlitevec|LIT-032]], [[lancedbndpython|LIT-041]], [[metandfaiss|LIT-043]], [[duckdbndvss|LIT-044]], [[gem281-duckdb-practical-guide|LIT-281]], [[gem282-lancedb-rabitq-feature-and-benchmark|LIT-282]], [[gem283-embedded-database-comparison|LIT-283]], [[gem284-sqlite-vec-release-and-roadmap-cluster|LIT-284]], [[gem285-node-sqlite-tutorial|LIT-285]], [[gem286-lancedb-official-operational-documentation-cluster|LIT-286]], [[gem287-local-embedding-comparison|LIT-287]], [[gem288-decoding-bullinger-letters|LIT-288]], [[gem289-fastembed-official-runtime-and-model-cluster|LIT-289]], [[gem290-runtime-memory-comparison|LIT-290]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
