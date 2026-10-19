---
key: "gem355-faiss-on-disk-inverted-lists"
aliases: ["LIT-355"]
lit_ids: ["LIT-355"]
status: "skimmed"
read: "The on-disk inverted-list section documents disk-backed IVF storage and associated training/build limitations. It supports Gemini's distinction between in-memory HNSW and an on-disk IVF path. It does not make every CPU FAISS index disk-backed, require the same metadata selector for every query or prove the report's 300 MB/60-180-second forecast. The core FAISS project identity is reused LIT-043. Metadata and exact versioned source references remain DMW responsibilities."
evidence_scope: "The on-disk inverted-list section documents disk-backed IVF storage and associated training/build limitations. It supports Gemini's distinction between in-memory HNSW and an on-disk IVF path. It does not make every CPU FAISS index disk-backed, require the same metadata selector for every query or prove the report's 300 MB/60-180-second forecast. The core FAISS project identity is reused LIT-043. Metadata and exact versioned source references remain DMW responsibilities.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["retrieval"]
---
<!-- meta -->
# Indexes that do not fit in RAM

**Meta FAIR/FAISS contributors** | Official FAISS wiki, undated living page,  | year not recorded

**Full citation:** Meta FAIR/FAISS contributors. *Indexes that do not fit in RAM*. Official FAISS wiki, undated living page, retrieved 2026-10-19. **Identity verified: yes. Support: partly.** [Working primary wiki](https://github.com/facebookresearch/faiss/wiki/Indexes-that-do-not-fit-in-RAM).

No local open-access PDF recorded; this may be a document or software source. | https://github.com/facebookresearch/faiss/wiki/Indexes-that-do-not-fit-in-RAM

Key: `gem355-faiss-on-disk-inverted-lists` | Area: `retrieval` | Type: `document`

LIT IDs: LIT-355

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The on-disk inverted-list section documents disk-backed IVF storage and associated training/build limitations. It supports Gemini's distinction between in-memory HNSW and an on-disk IVF path. It does not make every CPU FAISS index disk-backed, require the same metadata selector for every query or prove the report's 300 MB/60-180-second forecast. The core FAISS project identity is reused LIT-043. Metadata and exact versioned source references remain DMW responsibilities.",
  "claims": "| GEM-CL-VEC-27 | FAISS has an on-disk IVF path as well as in-memory index families. | yes | LIT-043/355 verify this. It does not prove a universal small memory budget. |\n| GEM-CL-VEC-105 | USearch's 200-600MB/45-120s and FAISS's 300MB/60-180s budgets are established for DMW. | not verifiable | LIT-328/355 establish mechanisms, not these metadata/hardware/precision-specific forecasts. No shared benchmark validates the report's alternative-engine resource rows. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "The on-disk inverted-list section documents disk-backed IVF storage and associated training/build limitations. It supports Gemini's distinction between in-memory HNSW and an on-disk IVF path. It does not make every CPU FAISS index disk-backed, require the same metadata selector for every query or prove the report's 300 MB/60-180-second forecast. The core FAISS project identity is reused LIT-043. Metadata and exact versioned source references remain DMW responsibilities.",
  "evidence_scope": "The on-disk inverted-list section documents disk-backed IVF storage and associated training/build limitations. It supports Gemini's distinction between in-memory HNSW and an on-disk IVF path. It does not make every CPU FAISS index disk-backed, require the same metadata selector for every query or prove the report's 300 MB/60-180-second forecast. The core FAISS project identity is reused LIT-043. Metadata and exact versioned source references remain DMW responsibilities.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-355 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Meta FAIR/FAISS contributors. *Indexes that do not fit in RAM*. Official FAISS wiki, undated living page, retrieved 2026-10-19. **Identity verified: yes. Support: partly.** [Working primary wiki](https://github.com/facebookresearch/faiss/wiki/Indexes-that-do-not-fit-in-RAM).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The on-disk inverted-list section documents disk-backed IVF storage and associated training/build limitations. It supports Gemini's distinction between in-memory HNSW and an on-disk IVF path. It does not make every CPU FAISS index disk-backed, require the same metadata selector for every query or prove the report's 300 MB/60-180-second forecast. The core FAISS project identity is reused LIT-043. Metadata and exact versioned source references remain DMW responsibilities.

### Checks, version and read scope

The on-disk inverted-list section documents disk-backed IVF storage and associated training/build limitations. It supports Gemini's distinction between in-memory HNSW and an on-disk IVF path. It does not make every CPU FAISS index disk-backed, require the same metadata selector for every query or prove the report's 300 MB/60-180-second forecast. The core FAISS project identity is reused LIT-043. Metadata and exact versioned source references remain DMW responsibilities.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-27 | FAISS has an on-disk IVF path as well as in-memory index families. | yes | LIT-043/355 verify this. It does not prove a universal small memory budget. |
| GEM-CL-VEC-105 | USearch's 200-600MB/45-120s and FAISS's 300MB/60-180s budgets are established for DMW. | not verifiable | LIT-328/355 establish mechanisms, not these metadata/hardware/precision-specific forecasts. No shared benchmark validates the report's alternative-engine resource rows. |

### Numbers and setup limits

It supports Gemini's distinction between in-memory HNSW and an on-disk IVF path. It does not make every CPU FAISS index disk-backed, require the same metadata selector for every query or prove the report's 300 MB/60-180-second forecast. The core FAISS project identity is reused LIT-043.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Indexes that do not fit in RAM evidence within [[Embeddings and vector indexes]]. Metadata and exact versioned source references remain DMW responsibilities.

### Ours vs theirs

The on-disk inverted-list section documents disk-backed IVF storage and associated training/build limitations. It does not make every CPU FAISS index disk-backed, require the same metadata selector for every query or prove the report's 300 MB/60-180-second forecast. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The on-disk inverted-list section documents disk-backed IVF storage and associated training/build limitations. It does not make every CPU FAISS index disk-backed, require the same metadata selector for every query or prove the report's 300 MB/60-180-second forecast.

Related source identities: [[metandfaiss|LIT-043]], [[gem328-usearch-package-and-rust-api|LIT-328]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
