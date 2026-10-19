---
key: "gem319-lance-random-access-benchmark"
aliases: ["LIT-319"]
lit_ids: ["LIT-319"]
status: "skimmed"
read: "The benchmark-assumption section distinguishes warm metadata/index caches from cold reads and explains kernel page-cache effects. This supports disk-oriented random access and careful cache accounting. Gemini uses it as generic evidence for low RAM and fast complete queries. IOPS is not filtered ANN recall, MMR latency or process RSS. The article itself explains why cold searches do not inherit the hot-path IOPS result. This is a useful corrective to the report's conflation of disk residency with negligible resident memory."
evidence_scope: "The benchmark-assumption section distinguishes warm metadata/index caches from cold reads and explains kernel page-cache effects. This supports disk-oriented random access and careful cache accounting. Gemini uses it as generic evidence for low RAM and fast complete queries. IOPS is not filtered ANN recall, MMR latency or process RSS. The article itself explains why cold searches do not inherit the hot-path IOPS result. This is a useful corrective to the report's conflation of disk residency with negligible resident memory.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["retrieval"]
---
<!-- meta -->
# The Quest for One Million IOPS: Benchmarking Storage at LanceDB

**Weston Pace** | LanceDB Engineering, 2026-01-29 | 2026

**Full citation:** Weston Pace. *The Quest for One Million IOPS: Benchmarking Storage at LanceDB*. LanceDB Engineering, 2026-01-29. **Identity verified: yes. Support: partly.** [Working primary article](https://www.lancedb.com/blog/one-million-iops).

No local open-access PDF recorded; this may be a document or software source. | https://www.lancedb.com/blog/one-million-iops

Key: `gem319-lance-random-access-benchmark` | Area: `retrieval` | Type: `document`

LIT IDs: LIT-319

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-01-29",
  "identity_verified": true,
  "summary": "The benchmark-assumption section distinguishes warm metadata/index caches from cold reads and explains kernel page-cache effects. This supports disk-oriented random access and careful cache accounting. Gemini uses it as generic evidence for low RAM and fast complete queries. IOPS is not filtered ANN recall, MMR latency or process RSS. The article itself explains why cold searches do not inherit the hot-path IOPS result. This is a useful corrective to the report's conflation of disk residency with negligible resident memory.",
  "claims": "| GEM-CL-VEC-10 | DMW query RAM stays below 350 MB and builds finish in 3.5-21 seconds. | not verifiable | No cited primary measurement includes DMW data, metadata, Python objects, filtered queries, model or concurrent users (LIT-282/319/321). |\n| GEM-CL-VEC-94 | Memory-mapped serving means graph/index pages consume negligible RAM. | no | Views avoid eager copies but touched pages and caches consume resident memory; LIT-319 explicitly distinguishes warm and cold working sets. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "The benchmark-assumption section distinguishes warm metadata/index caches from cold reads and explains kernel page-cache effects. This supports disk-oriented random access and careful cache accounting. Gemini uses it as generic evidence for low RAM and fast complete queries. IOPS is not filtered ANN recall, MMR latency or process RSS. The article itself explains why cold searches do not inherit the hot-path IOPS result. This is a useful corrective to the report's conflation of disk residency with negligible resident memory.",
  "evidence_scope": "The benchmark-assumption section distinguishes warm metadata/index caches from cold reads and explains kernel page-cache effects. This supports disk-oriented random access and careful cache accounting. Gemini uses it as generic evidence for low RAM and fast complete queries. IOPS is not filtered ANN recall, MMR latency or process RSS. The article itself explains why cold searches do not inherit the hot-path IOPS result. This is a useful corrective to the report's conflation of disk residency with negligible resident memory.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-319 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Weston Pace. *The Quest for One Million IOPS: Benchmarking Storage at LanceDB*. LanceDB Engineering, 2026-01-29. **Identity verified: yes. Support: partly.** [Working primary article](https://www.lancedb.com/blog/one-million-iops).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The benchmark-assumption section distinguishes warm metadata/index caches from cold reads and explains kernel page-cache effects. This supports disk-oriented random access and careful cache accounting. Gemini uses it as generic evidence for low RAM and fast complete queries. IOPS is not filtered ANN recall, MMR latency or process RSS. The article itself explains why cold searches do not inherit the hot-path IOPS result. This is a useful corrective to the report's conflation of disk residency with negligible resident memory.

### Checks, version and read scope

The benchmark-assumption section distinguishes warm metadata/index caches from cold reads and explains kernel page-cache effects. This supports disk-oriented random access and careful cache accounting. Gemini uses it as generic evidence for low RAM and fast complete queries. IOPS is not filtered ANN recall, MMR latency or process RSS. The article itself explains why cold searches do not inherit the hot-path IOPS result. This is a useful corrective to the report's conflation of disk residency with negligible resident memory.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-10 | DMW query RAM stays below 350 MB and builds finish in 3.5-21 seconds. | not verifiable | No cited primary measurement includes DMW data, metadata, Python objects, filtered queries, model or concurrent users (LIT-282/319/321). |
| GEM-CL-VEC-94 | Memory-mapped serving means graph/index pages consume negligible RAM. | no | Views avoid eager copies but touched pages and caches consume resident memory; LIT-319 explicitly distinguishes warm and cold working sets. |

### Numbers and setup limits

The benchmark-assumption section distinguishes warm metadata/index caches from cold reads and explains kernel page-cache effects. IOPS is not filtered ANN recall, MMR latency or process RSS. This is a useful corrective to the report's conflation of disk residency with negligible resident memory.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for The Quest for One Million IOPS: Benchmarking Storage at LanceDB evidence within [[Embeddings and vector indexes]]. The benchmark-assumption section distinguishes warm metadata/index caches from cold reads and explains kernel page-cache effects.

### Ours vs theirs

IOPS is not filtered ANN recall, MMR latency or process RSS. The article itself explains why cold searches do not inherit the hot-path IOPS result. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? IOPS is not filtered ANN recall, MMR latency or process RSS. The article itself explains why cold searches do not inherit the hot-path IOPS result.

Related source identities: [[gem282-lancedb-rabitq-feature-and-benchmark|LIT-282]], [[gem321-continue-case-study|LIT-321]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
