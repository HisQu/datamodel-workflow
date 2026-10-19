---
key: "gem282-lancedb-rabitq-feature-and-benchmark"
aliases: ["LIT-282"]
lit_ids: ["LIT-282"]
status: "skimmed"
read: "The implementation and benchmark sections describe one bit per dimension, two corrective scalars and candidate refinement. GIST1M is 960d: about 21-second build, 94% recall@10, 540-765 QPS. DBpedia is 768d: about 75 seconds, 96%+, 495 QPS. These are vendor measurements on an Intel 12400F and SSD. Gemini merges the workloads and exports the faster result to DMW. No sub-350 MB process limit or filtered-plus-MMR latency is measured here. The 136-byte 1024d payload omits other index structures."
evidence_scope: "The implementation and benchmark sections describe one bit per dimension, two corrective scalars and candidate refinement. GIST1M is 960d: about 21-second build, 94% recall@10, 540-765 QPS. DBpedia is 768d: about 75 seconds, 96%+, 495 QPS. These are vendor measurements on an Intel 12400F and SSD. Gemini merges the workloads and exports the faster result to DMW. No sub-350 MB process limit or filtered-plus-MMR latency is measured here. The 136-byte 1024d payload omits other index structures.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["retrieval"]
---
<!-- meta -->
# LanceDB's RaBitQ Quantization for Blazing Fast Vector Search

**David Myriel and Yang Cen** | LanceDB Engineering, 2025-09-17 | 2025

**Full citation:** David Myriel and Yang Cen. *LanceDB's RaBitQ Quantization for Blazing Fast Vector Search*. LanceDB Engineering, 2025-09-17. **Identity verified: yes. Support: partly.** [Working primary article](https://www.lancedb.com/blog/feature-rabitq-quantization).

No local open-access PDF recorded; this may be a document or software source. | https://www.lancedb.com/blog/feature-rabitq-quantization

Key: `gem282-lancedb-rabitq-feature-and-benchmark` | Area: `retrieval` | Type: `document`

LIT IDs: LIT-282

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2025-09-17",
  "identity_verified": true,
  "summary": "The implementation and benchmark sections describe one bit per dimension, two corrective scalars and candidate refinement. GIST1M is 960d: about 21-second build, 94% recall@10, 540-765 QPS. DBpedia is 768d: about 75 seconds, 96%+, 495 QPS. These are vendor measurements on an Intel 12400F and SSD. Gemini merges the workloads and exports the faster result to DMW. No sub-350 MB process limit or filtered-plus-MMR latency is measured here. The 136-byte 1024d payload omits other index structures.",
  "claims": "| GEM-CL-VEC-01 | LanceDB/FastEmbed is the optimal DMW stack. | not verifiable | Feature evidence is real, but no shared DMW workload compares this stack with v1 or the earlier report's SQLite/USearch preference (LIT-280-290). |\n| GEM-CL-VEC-08 | RaBitQ represents 1024d with 128 bytes of bits plus eight bytes of corrective scalars. | yes | LIT-282 and independent arithmetic support 136 bytes for this representation, excluding IDs, centroids and other structures. |\n| GEM-CL-VEC-09 | The 21s/94%/540-765QPS bundle applies equally to DBpedia1M and GIST1M. | no | LIT-282 distinguishes GIST1M 960d from DBpedia 768d, whose listed build is about 75 seconds and throughput 495 QPS. |\n| GEM-CL-VEC-10 | DMW query RAM stays below 350 MB and builds finish in 3.5-21 seconds. | not verifiable | No cited primary measurement includes DMW data, metadata, Python objects, filtered queries, model or concurrent users (LIT-282/319/321). |\n| GEM-CL-VEC-104 | LanceDB describes typical PQ payload compression of about 8-16 times. | yes | LIT-282 supports this stated typical range. It is not an exact guarantee for every dimension, code length, retained base vector or total database footprint. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "The implementation and benchmark sections describe one bit per dimension, two corrective scalars and candidate refinement. GIST1M is 960d: about 21-second build, 94% recall@10, 540-765 QPS. DBpedia is 768d: about 75 seconds, 96%+, 495 QPS. These are vendor measurements on an Intel 12400F and SSD. Gemini merges the workloads and exports the faster result to DMW. No sub-350 MB process limit or filtered-plus-MMR latency is measured here. The 136-byte 1024d payload omits other index structures.",
  "evidence_scope": "The implementation and benchmark sections describe one bit per dimension, two corrective scalars and candidate refinement. GIST1M is 960d: about 21-second build, 94% recall@10, 540-765 QPS. DBpedia is 768d: about 75 seconds, 96%+, 495 QPS. These are vendor measurements on an Intel 12400F and SSD. Gemini merges the workloads and exports the faster result to DMW. No sub-350 MB process limit or filtered-plus-MMR latency is measured here. The 136-byte 1024d payload omits other index structures.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-282 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** David Myriel and Yang Cen. *LanceDB's RaBitQ Quantization for Blazing Fast Vector Search*. LanceDB Engineering, 2025-09-17. **Identity verified: yes. Support: partly.** [Working primary article](https://www.lancedb.com/blog/feature-rabitq-quantization).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The implementation and benchmark sections describe one bit per dimension, two corrective scalars and candidate refinement. GIST1M is 960d: about 21-second build, 94% recall@10, 540-765 QPS. DBpedia is 768d: about 75 seconds, 96%+, 495 QPS. These are vendor measurements on an Intel 12400F and SSD. Gemini merges the workloads and exports the faster result to DMW. No sub-350 MB process limit or filtered-plus-MMR latency is measured here. The 136-byte 1024d payload omits other index structures.

### Checks, version and read scope

The implementation and benchmark sections describe one bit per dimension, two corrective scalars and candidate refinement. GIST1M is 960d: about 21-second build, 94% recall@10, 540-765 QPS. DBpedia is 768d: about 75 seconds, 96%+, 495 QPS. These are vendor measurements on an Intel 12400F and SSD. Gemini merges the workloads and exports the faster result to DMW. No sub-350 MB process limit or filtered-plus-MMR latency is measured here. The 136-byte 1024d payload omits other index structures.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-01 | LanceDB/FastEmbed is the optimal DMW stack. | not verifiable | Feature evidence is real, but no shared DMW workload compares this stack with v1 or the earlier report's SQLite/USearch preference (LIT-280-290). |
| GEM-CL-VEC-08 | RaBitQ represents 1024d with 128 bytes of bits plus eight bytes of corrective scalars. | yes | LIT-282 and independent arithmetic support 136 bytes for this representation, excluding IDs, centroids and other structures. |
| GEM-CL-VEC-09 | The 21s/94%/540-765QPS bundle applies equally to DBpedia1M and GIST1M. | no | LIT-282 distinguishes GIST1M 960d from DBpedia 768d, whose listed build is about 75 seconds and throughput 495 QPS. |
| GEM-CL-VEC-10 | DMW query RAM stays below 350 MB and builds finish in 3.5-21 seconds. | not verifiable | No cited primary measurement includes DMW data, metadata, Python objects, filtered queries, model or concurrent users (LIT-282/319/321). |
| GEM-CL-VEC-104 | LanceDB describes typical PQ payload compression of about 8-16 times. | yes | LIT-282 supports this stated typical range. It is not an exact guarantee for every dimension, code length, retained base vector or total database footprint. |

### Numbers and setup limits

The implementation and benchmark sections describe one bit per dimension, two corrective scalars and candidate refinement. GIST1M is 960d: about 21-second build, 94% recall@10, 540-765 QPS. DBpedia is 768d: about 75 seconds, 96%+, 495 QPS. These are vendor measurements on an Intel 12400F and SSD. Gemini merges the workloads and exports the faster result to DMW. No sub-350 MB process limit or filtered-plus-MMR latency is measured here. The 136-byte 1024d payload omits other index structures.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for LanceDB's RaBitQ Quantization for Blazing Fast Vector Search evidence within [[Embeddings and vector indexes]]. Gemini merges the workloads and exports the faster result to DMW.

### Ours vs theirs

No sub-350 MB process limit or filtered-plus-MMR latency is measured here. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? No sub-350 MB process limit or filtered-plus-MMR latency is measured here.

Related source identities: [[gem280-embedded-vector-databases-for-go|LIT-280]], [[gem281-duckdb-practical-guide|LIT-281]], [[gem283-embedded-database-comparison|LIT-283]], [[gem284-sqlite-vec-release-and-roadmap-cluster|LIT-284]], [[gem285-node-sqlite-tutorial|LIT-285]], [[gem286-lancedb-official-operational-documentation-cluster|LIT-286]], [[gem287-local-embedding-comparison|LIT-287]], [[gem288-decoding-bullinger-letters|LIT-288]], [[gem289-fastembed-official-runtime-and-model-cluster|LIT-289]], [[gem290-runtime-memory-comparison|LIT-290]], [[gem319-lance-random-access-benchmark|LIT-319]], [[gem321-continue-case-study|LIT-321]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
