---
key: "gem281-duckdb-practical-guide"
aliases: ["LIT-281"]
lit_ids: ["LIT-281"]
status: "skimmed"
read: "The setup and limitations sections explain HNSW, RAM residency, experimental persistence, lazy deletes and brute-force utility macros. These largely match the primary DuckDB documentation, LIT-044. Gemini additionally turns them into fixed 4.2-6 GB and 60-150-second budgets. The tutorial does not benchmark DMW or prove those values. A warning about a selected index implementation is not a ban on every embedded SQL/vector configuration."
evidence_scope: "The setup and limitations sections explain HNSW, RAM residency, experimental persistence, lazy deletes and brute-force utility macros. These largely match the primary DuckDB documentation, LIT-044. Gemini additionally turns them into fixed 4.2-6 GB and 60-150-second budgets. The tutorial does not benchmark DMW or prove those values. A warning about a selected index implementation is not a ban on every embedded SQL/vector configuration.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["retrieval"]
---
<!-- meta -->
# Vector Similarity Search with DuckDB: A Practical Guide to the VSS Extension

**Muhammad Ikhwan Fathulloh** | DEV Community, displayed August 15 | year not recorded

**Full citation:** Muhammad Ikhwan Fathulloh. *Vector Similarity Search with DuckDB: A Practical Guide to the VSS Extension*. DEV Community, displayed August 15; year not independently fixed by the rendered date. **Identity verified: yes. Support: partly.** [Working article](https://dev.to/muhammadikhwanfathulloh/vector-similarity-search-with-duckdb-a-practical-guide-to-the-vss-extension-p5c).

No local open-access PDF recorded; this may be a document or software source. | https://dev.to/muhammadikhwanfathulloh/vector-similarity-search-with-duckdb-a-practical-guide-to-the-vss-extension-p5c

Key: `gem281-duckdb-practical-guide` | Area: `retrieval` | Type: `document`

LIT IDs: LIT-281

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The setup and limitations sections explain HNSW, RAM residency, experimental persistence, lazy deletes and brute-force utility macros. These largely match the primary DuckDB documentation, LIT-044. Gemini additionally turns them into fixed 4.2-6 GB and 60-150-second budgets. The tutorial does not benchmark DMW or prove those values. A warning about a selected index implementation is not a ban on every embedded SQL/vector configuration.",
  "claims": "| GEM-CL-VEC-01 | LanceDB/FastEmbed is the optimal DMW stack. | not verifiable | Feature evidence is real, but no shared DMW workload compares this stack with v1 or the earlier report's SQLite/USearch preference (LIT-280-290). |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "The setup and limitations sections explain HNSW, RAM residency, experimental persistence, lazy deletes and brute-force utility macros. These largely match the primary DuckDB documentation, LIT-044. Gemini additionally turns them into fixed 4.2-6 GB and 60-150-second budgets. The tutorial does not benchmark DMW or prove those values. A warning about a selected index implementation is not a ban on every embedded SQL/vector configuration.",
  "evidence_scope": "The setup and limitations sections explain HNSW, RAM residency, experimental persistence, lazy deletes and brute-force utility macros. These largely match the primary DuckDB documentation, LIT-044. Gemini additionally turns them into fixed 4.2-6 GB and 60-150-second budgets. The tutorial does not benchmark DMW or prove those values. A warning about a selected index implementation is not a ban on every embedded SQL/vector configuration.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-281 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Muhammad Ikhwan Fathulloh. *Vector Similarity Search with DuckDB: A Practical Guide to the VSS Extension*. DEV Community, displayed August 15; year not independently fixed by the rendered date. **Identity verified: yes. Support: partly.** [Working article](https://dev.to/muhammadikhwanfathulloh/vector-similarity-search-with-duckdb-a-practical-guide-to-the-vss-extension-p5c).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The setup and limitations sections explain HNSW, RAM residency, experimental persistence, lazy deletes and brute-force utility macros. These largely match the primary DuckDB documentation, LIT-044. Gemini additionally turns them into fixed 4.2-6 GB and 60-150-second budgets. The tutorial does not benchmark DMW or prove those values. A warning about a selected index implementation is not a ban on every embedded SQL/vector configuration.

### Checks, version and read scope

The setup and limitations sections explain HNSW, RAM residency, experimental persistence, lazy deletes and brute-force utility macros. These largely match the primary DuckDB documentation, LIT-044. Gemini additionally turns them into fixed 4.2-6 GB and 60-150-second budgets. The tutorial does not benchmark DMW or prove those values. A warning about a selected index implementation is not a ban on every embedded SQL/vector configuration.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-01 | LanceDB/FastEmbed is the optimal DMW stack. | not verifiable | Feature evidence is real, but no shared DMW workload compares this stack with v1 or the earlier report's SQLite/USearch preference (LIT-280-290). |

### Numbers and setup limits

These largely match the primary DuckDB documentation, LIT-044. Gemini additionally turns them into fixed 4.2-6 GB and 60-150-second budgets. The tutorial does not benchmark DMW or prove those values.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Vector Similarity Search with DuckDB: A Practical Guide to the VSS Extension evidence within [[Embeddings and vector indexes]]. The tutorial does not benchmark DMW or prove those values. A warning about a selected index implementation is not a ban on every embedded SQL/vector configuration.

### Ours vs theirs

The setup and limitations sections explain HNSW, RAM residency, experimental persistence, lazy deletes and brute-force utility macros. The tutorial does not benchmark DMW or prove those values. A warning about a selected index implementation is not a ban on every embedded SQL/vector configuration. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The setup and limitations sections explain HNSW, RAM residency, experimental persistence, lazy deletes and brute-force utility macros. The tutorial does not benchmark DMW or prove those values. A warning about a selected index implementation is not a ban on every embedded SQL/vector configuration.

Related source identities: [[duckdbndvss|LIT-044]], [[gem280-embedded-vector-databases-for-go|LIT-280]], [[gem282-lancedb-rabitq-feature-and-benchmark|LIT-282]], [[gem283-embedded-database-comparison|LIT-283]], [[gem284-sqlite-vec-release-and-roadmap-cluster|LIT-284]], [[gem285-node-sqlite-tutorial|LIT-285]], [[gem286-lancedb-official-operational-documentation-cluster|LIT-286]], [[gem287-local-embedding-comparison|LIT-287]], [[gem288-decoding-bullinger-letters|LIT-288]], [[gem289-fastembed-official-runtime-and-model-cluster|LIT-289]], [[gem290-runtime-memory-comparison|LIT-290]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
