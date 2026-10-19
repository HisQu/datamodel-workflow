---
key: "gem346-qdrant-edge-primary-cluster"
aliases: ["LIT-346"]
lit_ids: ["LIT-346"]
status: "skimmed"
read: "The overview says beta and describes independent local Edge Shards with optional server sync. Package metadata confirms Apache-2.0 and wheels for Windows AMD64, Linux x86_64/AArch64, macOS ARM64 and x86_64. Gemini's `qdrant-edge` Python package name is wrong; that name is used by the Rust crate. Central-server synchronization and disabling graph construction are not mandatory conditions of local operation. Its fixed memory/build figures remain untested. Python local mode is a different implementation, LIT-045."
evidence_scope: "The overview says beta and describes independent local Edge Shards with optional server sync. Package metadata confirms Apache-2.0 and wheels for Windows AMD64, Linux x86_64/AArch64, macOS ARM64 and x86_64. Gemini's `qdrant-edge` Python package name is wrong; that name is used by the Rust crate. Central-server synchronization and disabling graph construction are not mandatory conditions of local operation. Its fixed memory/build figures remain untested. Python local mode is a different implementation, LIT-045.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "mixed_source_cluster"
tags: ["retrieval"]
---
<!-- meta -->
# Qdrant Edge

**Qdrant Team** | *Edge Quickstart*, and *qdrant-edge-py* package, **0.8.0** at retrieval | year not recorded

**Full citation:** Qdrant Team. *Qdrant Edge*, *Edge Quickstart*, and *qdrant-edge-py* package, **0.8.0** at retrieval. Official living documentation/package metadata, retrieved 2026-10-19. **Identity verified: yes. Support: partly.** [Overview](https://qdrant.tech/documentation/edge/), [correct quickstart](https://qdrant.tech/documentation/edge/edge-quickstart/), [package](https://pypi.org/project/qdrant-edge-py/).

No local open-access PDF recorded; this may be a document or software source. | https://qdrant.tech/documentation/edge/ | https://qdrant.tech/documentation/edge/edge-quickstart/ | https://pypi.org/project/qdrant-edge-py/

Key: `gem346-qdrant-edge-primary-cluster` | Area: `retrieval` | Type: `mixed_source_cluster`

LIT IDs: LIT-346

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The overview says beta and describes independent local Edge Shards with optional server sync. Package metadata confirms Apache-2.0 and wheels for Windows AMD64, Linux x86_64/AArch64, macOS ARM64 and x86_64. Gemini's `qdrant-edge` Python package name is wrong; that name is used by the Rust crate. Central-server synchronization and disabling graph construction are not mandatory conditions of local operation. Its fixed memory/build figures remain untested. Python local mode is a different implementation, LIT-045.",
  "claims": "| GEM-CL-VEC-19 | The Python package is named qdrant-edge and a central server is required. | no | LIT-346 identifies qdrant-edge-py; qdrant-edge is the Rust crate. The primary overview makes server synchronization optional. |\n| GEM-CL-VEC-20 | Qdrant Edge has Windows AMD64, Linux and macOS wheels. | yes | LIT-346 package 0.8.0 lists those wheel families, including macOS x86_64 and ARM64. No local install test was run. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "The overview says beta and describes independent local Edge Shards with optional server sync. Package metadata confirms Apache-2.0 and wheels for Windows AMD64, Linux x86_64/AArch64, macOS ARM64 and x86_64. Gemini's `qdrant-edge` Python package name is wrong; that name is used by the Rust crate. Central-server synchronization and disabling graph construction are not mandatory conditions of local operation. Its fixed memory/build figures remain untested. Python local mode is a different implementation, LIT-045.",
  "evidence_scope": "The overview says beta and describes independent local Edge Shards with optional server sync. Package metadata confirms Apache-2.0 and wheels for Windows AMD64, Linux x86_64/AArch64, macOS ARM64 and x86_64. Gemini's `qdrant-edge` Python package name is wrong; that name is used by the Rust crate. Central-server synchronization and disabling graph construction are not mandatory conditions of local operation. Its fixed memory/build figures remain untested. Python local mode is a different implementation, LIT-045.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-346 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Qdrant Team. *Qdrant Edge*, *Edge Quickstart*, and *qdrant-edge-py* package, **0.8.0** at retrieval. Official living documentation/package metadata, retrieved 2026-10-19. **Identity verified: yes. Support: partly.** [Overview](https://qdrant.tech/documentation/edge/), [correct quickstart](https://qdrant.tech/documentation/edge/edge-quickstart/), [package](https://pypi.org/project/qdrant-edge-py/).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The overview says beta and describes independent local Edge Shards with optional server sync. Package metadata confirms Apache-2.0 and wheels for Windows AMD64, Linux x86_64/AArch64, macOS ARM64 and x86_64. Gemini's `qdrant-edge` Python package name is wrong; that name is used by the Rust crate. Central-server synchronization and disabling graph construction are not mandatory conditions of local operation. Its fixed memory/build figures remain untested. Python local mode is a different implementation, LIT-045.

### Checks, version and read scope

The overview says beta and describes independent local Edge Shards with optional server sync. Package metadata confirms Apache-2.0 and wheels for Windows AMD64, Linux x86_64/AArch64, macOS ARM64 and x86_64. Gemini's `qdrant-edge` Python package name is wrong; that name is used by the Rust crate. Central-server synchronization and disabling graph construction are not mandatory conditions of local operation. Its fixed memory/build figures remain untested. Python local mode is a different implementation, LIT-045.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-19 | The Python package is named qdrant-edge and a central server is required. | no | LIT-346 identifies qdrant-edge-py; qdrant-edge is the Rust crate. The primary overview makes server synchronization optional. |
| GEM-CL-VEC-20 | Qdrant Edge has Windows AMD64, Linux and macOS wheels. | yes | LIT-346 package 0.8.0 lists those wheel families, including macOS x86_64 and ARM64. No local install test was run. |

### Numbers and setup limits

Package metadata confirms Apache-2.0 and wheels for Windows AMD64, Linux x86_64/AArch64, macOS ARM64 and x86_64. Its fixed memory/build figures remain untested. Python local mode is a different implementation, LIT-045.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Qdrant Edge evidence within [[Embeddings and vector indexes]]. The overview says beta and describes independent local Edge Shards with optional server sync.

### Ours vs theirs

Gemini's `qdrant-edge` Python package name is wrong; that name is used by the Rust crate. Central-server synchronization and disabling graph construction are not mandatory conditions of local operation. Its fixed memory/build figures remain untested. Python local mode is a different implementation, LIT-045. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Gemini's `qdrant-edge` Python package name is wrong; that name is used by the Rust crate. Central-server synchronization and disabling graph construction are not mandatory conditions of local operation. Its fixed memory/build figures remain untested. Python local mode is a different implementation, LIT-045.

Related source identities: [[qdrantndlocal|LIT-045]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
