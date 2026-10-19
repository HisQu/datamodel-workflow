---
key: "gem294-qdrant-storage-and-binary-sparse-vector-cluster"
aliases: ["LIT-294"]
lit_ids: ["LIT-294"]
status: "skimmed"
read: "Read [binary quantization](https://qdrant.tech/articles/binary-quantization/), [storage](https://qdrant.tech/documentation/manage-data/storage/), [collections](https://qdrant.tech/documentation/manage-data/collections/) and [sparse vectors](https://qdrant.tech/articles/sparse-vectors/). They document configurable in-memory/on-disk modes, named vectors, sparse retrieval and quantized candidate rescoring. Gemini's feature description is mostly supported. \"Always mmap\" and universal RAM/build-time forecasts are not. Binary quantization suitability depends on vector distribution and recall tuning. Engine features must not be assigned automatically to Python local mode or to every Edge API. Existing indexing/quantization-guide identities remain LIT-046."
evidence_scope: "Read [binary quantization](https://qdrant.tech/articles/binary-quantization/), [storage](https://qdrant.tech/documentation/manage-data/storage/), [collections](https://qdrant.tech/documentation/manage-data/collections/) and [sparse vectors](https://qdrant.tech/articles/sparse-vectors/). They document configurable in-memory/on-disk modes, named vectors, sparse retrieval and quantized candidate rescoring. Gemini's feature description is mostly supported. \"Always mmap\" and universal RAM/build-time forecasts are not. Binary quantization suitability depends on vector distribution and recall tuning. Engine features must not be assigned automatically to Python local mode or to every Edge API. Existing indexing/quantization-guide identities remain LIT-046.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "mixed_source_cluster"
tags: ["retrieval"]
---
<!-- meta -->
# Binary Quantization: 40x Faster Vector Search

**Qdrant contributors** | *Storage*, *Collections*, *Understanding SPLADE and Sparse Vectors* | year not recorded

**Full citation:** Qdrant contributors. *Binary Quantization: 40x Faster Vector Search*, *Storage*, *Collections*, *Understanding SPLADE and Sparse Vectors*. Official living pages, publication dates not uniformly stated; retrieved 2026-10-19. **Identity verified: yes. Support: partly.**

No local open-access PDF recorded; this may be a document or software source. | https://qdrant.tech/articles/binary-quantization/ | https://qdrant.tech/documentation/manage-data/storage/ | https://qdrant.tech/documentation/manage-data/collections/ | https://qdrant.tech/articles/sparse-vectors/

Key: `gem294-qdrant-storage-and-binary-sparse-vector-cluster` | Area: `retrieval` | Type: `mixed_source_cluster`

LIT IDs: LIT-294

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "Read [binary quantization](https://qdrant.tech/articles/binary-quantization/), [storage](https://qdrant.tech/documentation/manage-data/storage/), [collections](https://qdrant.tech/documentation/manage-data/collections/) and [sparse vectors](https://qdrant.tech/articles/sparse-vectors/). They document configurable in-memory/on-disk modes, named vectors, sparse retrieval and quantized candidate rescoring. Gemini's feature description is mostly supported. \"Always mmap\" and universal RAM/build-time forecasts are not. Binary quantization suitability depends on vector distribution and recall tuning. Engine features must not be assigned automatically to Python local mode or to every Edge API. Existing indexing/quantization-guide identities remain LIT-046.",
  "claims": "| GEM-CL-VEC-17 | Qdrant always stores vectors in mmap files regardless of configuration. | no | LIT-294 documents configurable in-memory and on-disk modes. Engine settings differ from Python local mode and Edge. |\n| GEM-CL-VEC-18 | Qdrant supports binary quantization, full-vector rescoring and named dense/sparse vectors. | yes | LIT-294/046 verify engine capabilities; the result is not automatically binding/API parity. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Read [binary quantization](https://qdrant.tech/articles/binary-quantization/), [storage](https://qdrant.tech/documentation/manage-data/storage/), [collections](https://qdrant.tech/documentation/manage-data/collections/) and [sparse vectors](https://qdrant.tech/articles/sparse-vectors/). They document configurable in-memory/on-disk modes, named vectors, sparse retrieval and quantized candidate rescoring. Gemini's feature description is mostly supported. \"Always mmap\" and universal RAM/build-time forecasts are not. Binary quantization suitability depends on vector distribution and recall tuning. Engine features must not be assigned automatically to Python local mode or to every Edge API. Existing indexing/quantization-guide identities remain LIT-046.",
  "evidence_scope": "Read [binary quantization](https://qdrant.tech/articles/binary-quantization/), [storage](https://qdrant.tech/documentation/manage-data/storage/), [collections](https://qdrant.tech/documentation/manage-data/collections/) and [sparse vectors](https://qdrant.tech/articles/sparse-vectors/). They document configurable in-memory/on-disk modes, named vectors, sparse retrieval and quantized candidate rescoring. Gemini's feature description is mostly supported. \"Always mmap\" and universal RAM/build-time forecasts are not. Binary quantization suitability depends on vector distribution and recall tuning. Engine features must not be assigned automatically to Python local mode or to every Edge API. Existing indexing/quantization-guide identities remain LIT-046.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-294 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Qdrant contributors. *Binary Quantization: 40x Faster Vector Search*, *Storage*, *Collections*, *Understanding SPLADE and Sparse Vectors*. Official living pages, publication dates not uniformly stated; retrieved 2026-10-19. **Identity verified: yes. Support: partly.**

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Read [binary quantization](https://qdrant.tech/articles/binary-quantization/), [storage](https://qdrant.tech/documentation/manage-data/storage/), [collections](https://qdrant.tech/documentation/manage-data/collections/) and [sparse vectors](https://qdrant.tech/articles/sparse-vectors/). They document configurable in-memory/on-disk modes, named vectors, sparse retrieval and quantized candidate rescoring. Gemini's feature description is mostly supported. "Always mmap" and universal RAM/build-time forecasts are not. Binary quantization suitability depends on vector distribution and recall tuning. Engine features must not be assigned automatically to Python local mode or to every Edge API. Existing indexing/quantization-guide identities remain LIT-046.

### Checks, version and read scope

Read [binary quantization](https://qdrant.tech/articles/binary-quantization/), [storage](https://qdrant.tech/documentation/manage-data/storage/), [collections](https://qdrant.tech/documentation/manage-data/collections/) and [sparse vectors](https://qdrant.tech/articles/sparse-vectors/). They document configurable in-memory/on-disk modes, named vectors, sparse retrieval and quantized candidate rescoring. Gemini's feature description is mostly supported. "Always mmap" and universal RAM/build-time forecasts are not. Binary quantization suitability depends on vector distribution and recall tuning. Engine features must not be assigned automatically to Python local mode or to every Edge API. Existing indexing/quantization-guide identities remain LIT-046.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-17 | Qdrant always stores vectors in mmap files regardless of configuration. | no | LIT-294 documents configurable in-memory and on-disk modes. Engine settings differ from Python local mode and Edge. |
| GEM-CL-VEC-18 | Qdrant supports binary quantization, full-vector rescoring and named dense/sparse vectors. | yes | LIT-294/046 verify engine capabilities; the result is not automatically binding/API parity. |

### Numbers and setup limits

They document configurable in-memory/on-disk modes, named vectors, sparse retrieval and quantized candidate rescoring. Existing indexing/quantization-guide identities remain LIT-046.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Binary Quantization: 40x Faster Vector Search evidence within [[Embeddings and vector indexes]]. Read [binary quantization](https://qdrant.tech/articles/binary-quantization/), [storage](https://qdrant.tech/documentation/manage-data/storage/), [collections](https://qdrant.tech/documentation/manage-data/collections/) and [sparse vectors](https://qdrant.tech/articles/sparse-vectors/).

### Ours vs theirs

Engine features must not be assigned automatically to Python local mode or to every Edge API. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Engine features must not be assigned automatically to Python local mode or to every Edge API.

Related source identities: [[qdrantndindexing|LIT-046]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
