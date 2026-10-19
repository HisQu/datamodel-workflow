---
key: "gem328-usearch-package-and-rust-api"
aliases: ["LIT-328"]
lit_ids: ["LIT-328"]
status: "skimmed"
read: "The package and methods describe low-precision vector formats, restore/view, custom filtered search and compaction. Compaction is an expensive mutating operation and has concurrency restrictions. These support feasibility, not Gemini's 200-600 MB or 45-120-second DMW predictions. Exact supported dtypes should be captured from a pinned binding/version; the report's separate bf16/i8/b1 claims are not a licence to assume identical support everywhere. The official repository already retains LIT-033."
evidence_scope: "The package and methods describe low-precision vector formats, restore/view, custom filtered search and compaction. Compaction is an expensive mutating operation and has concurrency restrictions. These support feasibility, not Gemini's 200-600 MB or 45-120-second DMW predictions. Exact supported dtypes should be captured from a pinned binding/version; the report's separate bf16/i8/b1 claims are not a licence to assume identical support everywhere. The official repository already retains LIT-033.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "mixed_source_cluster"
tags: ["retrieval"]
---
<!-- meta -->
# usearch

**Ash Vardanian and USearch contributors** | PyPI package description | year not recorded

**Full citation:** Ash Vardanian and USearch contributors. *usearch*, PyPI package description; *Index in usearch*, Rust API reference. Undated living documentation, `/latest/` unpinned, retrieved 2026-10-19. **Identity verified: yes. Support: partly.** [Package](https://pypi.org/project/usearch/), [Rust Index](https://docs.rs/usearch/latest/usearch/struct.Index.html).

No local open-access PDF recorded; this may be a document or software source. | https://pypi.org/project/usearch/ | https://docs.rs/usearch/latest/usearch/struct.Index.html

Key: `gem328-usearch-package-and-rust-api` | Area: `retrieval` | Type: `mixed_source_cluster`

LIT IDs: LIT-328

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The package and methods describe low-precision vector formats, restore/view, custom filtered search and compaction. Compaction is an expensive mutating operation and has concurrency restrictions. These support feasibility, not Gemini's 200-600 MB or 45-120-second DMW predictions. Exact supported dtypes should be captured from a pinned binding/version; the report's separate bf16/i8/b1 claims are not a licence to assume identical support everywhere. The official repository already retains LIT-033.",
  "claims": "| GEM-CL-VEC-02 | All one-million-vector HNSW configurations inevitably OOM small laptops. | not verifiable | Raw float32 storage is large; connectivity, precision, available RAM and paging differ. Inevitability is not measured (LIT-042/043/044/328). |\n| GEM-CL-VEC-24 | USearch supports views, low precision, predicate filtering and compaction. | yes | LIT-033/328 primary API sections support this bounded feature statement; format/binding version still matters. |\n| GEM-CL-VEC-105 | USearch's 200-600MB/45-120s and FAISS's 300MB/60-180s budgets are established for DMW. | not verifiable | LIT-328/355 establish mechanisms, not these metadata/hardware/precision-specific forecasts. No shared benchmark validates the report's alternative-engine resource rows. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "The package and methods describe low-precision vector formats, restore/view, custom filtered search and compaction. Compaction is an expensive mutating operation and has concurrency restrictions. These support feasibility, not Gemini's 200-600 MB or 45-120-second DMW predictions. Exact supported dtypes should be captured from a pinned binding/version; the report's separate bf16/i8/b1 claims are not a licence to assume identical support everywhere. The official repository already retains LIT-033.",
  "evidence_scope": "The package and methods describe low-precision vector formats, restore/view, custom filtered search and compaction. Compaction is an expensive mutating operation and has concurrency restrictions. These support feasibility, not Gemini's 200-600 MB or 45-120-second DMW predictions. Exact supported dtypes should be captured from a pinned binding/version; the report's separate bf16/i8/b1 claims are not a licence to assume identical support everywhere. The official repository already retains LIT-033.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-328 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Ash Vardanian and USearch contributors. *usearch*, PyPI package description; *Index in usearch*, Rust API reference. Undated living documentation, `/latest/` unpinned, retrieved 2026-10-19. **Identity verified: yes. Support: partly.** [Package](https://pypi.org/project/usearch/), [Rust Index](https://docs.rs/usearch/latest/usearch/struct.Index.html).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The package and methods describe low-precision vector formats, restore/view, custom filtered search and compaction. Compaction is an expensive mutating operation and has concurrency restrictions. These support feasibility, not Gemini's 200-600 MB or 45-120-second DMW predictions. Exact supported dtypes should be captured from a pinned binding/version; the report's separate bf16/i8/b1 claims are not a licence to assume identical support everywhere. The official repository already retains LIT-033.

### Checks, version and read scope

The package and methods describe low-precision vector formats, restore/view, custom filtered search and compaction. Compaction is an expensive mutating operation and has concurrency restrictions. These support feasibility, not Gemini's 200-600 MB or 45-120-second DMW predictions. Exact supported dtypes should be captured from a pinned binding/version; the report's separate bf16/i8/b1 claims are not a licence to assume identical support everywhere. The official repository already retains LIT-033.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-02 | All one-million-vector HNSW configurations inevitably OOM small laptops. | not verifiable | Raw float32 storage is large; connectivity, precision, available RAM and paging differ. Inevitability is not measured (LIT-042/043/044/328). |
| GEM-CL-VEC-24 | USearch supports views, low precision, predicate filtering and compaction. | yes | LIT-033/328 primary API sections support this bounded feature statement; format/binding version still matters. |
| GEM-CL-VEC-105 | USearch's 200-600MB/45-120s and FAISS's 300MB/60-180s budgets are established for DMW. | not verifiable | LIT-328/355 establish mechanisms, not these metadata/hardware/precision-specific forecasts. No shared benchmark validates the report's alternative-engine resource rows. |

### Numbers and setup limits

These support feasibility, not Gemini's 200-600 MB or 45-120-second DMW predictions. Exact supported dtypes should be captured from a pinned binding/version; the report's separate bf16/i8/b1 claims are not a licence to assume identical support everywhere. The official repository already retains LIT-033.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for usearch evidence within [[Embeddings and vector indexes]]. These support feasibility, not Gemini's 200-600 MB or 45-120-second DMW predictions. Exact supported dtypes should be captured from a pinned binding/version; the report's separate bf16/i8/b1 claims are not a licence to assume identical support everywhere.

### Ours vs theirs

These support feasibility, not Gemini's 200-600 MB or 45-120-second DMW predictions. Exact supported dtypes should be captured from a pinned binding/version; the report's separate bf16/i8/b1 claims are not a licence to assume identical support everywhere. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? These support feasibility, not Gemini's 200-600 MB or 45-120-second DMW predictions. Exact supported dtypes should be captured from a pinned binding/version; the report's separate bf16/i8/b1 claims are not a licence to assume identical support everywhere.

Related source identities: [[usearchndproject|LIT-033]], [[hnswlibndproject|LIT-042]], [[metandfaiss|LIT-043]], [[duckdbndvss|LIT-044]], [[gem355-faiss-on-disk-inverted-lists|LIT-355]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
