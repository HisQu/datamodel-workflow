---
key: "gem289-fastembed-official-runtime-and-model-cluster"
aliases: ["LIT-289"]
lit_ids: ["LIT-289"]
status: "skimmed"
read: "Read [README](https://github.com/qdrant/fastembed/), [model table](https://qdrant.github.io/fastembed/examples/Supported_Models/), [tutorial](https://qdrant.tech/documentation/tutorials-basics/generate-embeddings-fastembed/) and [registry source](https://raw.githubusercontent.com/qdrant/fastembed/main/fastembed/text/onnx_embedding.py). They support CPU ONNX inference, streaming and several encoders/rerankers. The rendered table lists multilingual-e5-large at 2.24 GB, German Jina v2 and multilingual MiniLM. It does not list the report's complete small/base/Nomic-v2 shortlist. A Rust integration's model enum does not prove Python support. Model size is not process RAM. Prefixes, quantization and licensing differ per model."
evidence_scope: "Read [README](https://github.com/qdrant/fastembed/), [model table](https://qdrant.github.io/fastembed/examples/Supported_Models/), [tutorial](https://qdrant.tech/documentation/tutorials-basics/generate-embeddings-fastembed/) and [registry source](https://raw.githubusercontent.com/qdrant/fastembed/main/fastembed/text/onnx_embedding.py). They support CPU ONNX inference, streaming and several encoders/rerankers. The rendered table lists multilingual-e5-large at 2.24 GB, German Jina v2 and multilingual MiniLM. It does not list the report's complete small/base/Nomic-v2 shortlist. A Rust integration's model enum does not prove Python support. Model size is not process RAM. Prefixes, quantization and licensing differ per model.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "mixed_source_cluster"
tags: ["retrieval"]
---
<!-- meta -->
# FastEmbed

**Qdrant/FastEmbed contributors; project credits Nirant Kasliwal as original creator** | *Supported Models*, *Generate Text Embeddings on CPU with FastEmbed and Qdrant*, and `fastembed/text/onnx_embedding.py` | year not recorded

**Full citation:** Qdrant/FastEmbed contributors; project credits Nirant Kasliwal as original creator. *FastEmbed*, *Supported Models*, *Generate Text Embeddings on CPU with FastEmbed and Qdrant*, and `fastembed/text/onnx_embedding.py`. Official undated living repository/docs, moving main, retrieved 2026-10-19. **Identity verified: yes. Support: partly.**

No local open-access PDF recorded; this may be a document or software source. | https://github.com/qdrant/fastembed/ | https://qdrant.github.io/fastembed/examples/Supported_Models/ | https://qdrant.tech/documentation/tutorials-basics/generate-embeddings-fastembed/ | https://raw.githubusercontent.com/qdrant/fastembed/main/fastembed/text/onnx_embedding.py

Key: `gem289-fastembed-official-runtime-and-model-cluster` | Area: `retrieval` | Type: `mixed_source_cluster`

LIT IDs: LIT-289

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "Read [README](https://github.com/qdrant/fastembed/), [model table](https://qdrant.github.io/fastembed/examples/Supported_Models/), [tutorial](https://qdrant.tech/documentation/tutorials-basics/generate-embeddings-fastembed/) and [registry source](https://raw.githubusercontent.com/qdrant/fastembed/main/fastembed/text/onnx_embedding.py). They support CPU ONNX inference, streaming and several encoders/rerankers. The rendered table lists multilingual-e5-large at 2.24 GB, German Jina v2 and multilingual MiniLM. It does not list the report's complete small/base/Nomic-v2 shortlist. A Rust integration's model enum does not prove Python support. Model size is not process RAM. Prefixes, quantization and licensing differ per model.",
  "claims": "| GEM-CL-VEC-01 | LanceDB/FastEmbed is the optimal DMW stack. | not verifiable | Feature evidence is real, but no shared DMW workload compares this stack with v1 or the earlier report's SQLite/USearch preference (LIT-280-290). |\n| GEM-CL-VEC-30 | All named E5-small/base/large and Nomic-v2 models are out-of-box Python FastEmbed options. | not verifiable | The opened Python table/source verifies large and other listed models, not the whole shortlist. Rust/JS examples do not prove Python registration; no installed-version check was performed (LIT-289/316/317). |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Read [README](https://github.com/qdrant/fastembed/), [model table](https://qdrant.github.io/fastembed/examples/Supported_Models/), [tutorial](https://qdrant.tech/documentation/tutorials-basics/generate-embeddings-fastembed/) and [registry source](https://raw.githubusercontent.com/qdrant/fastembed/main/fastembed/text/onnx_embedding.py). They support CPU ONNX inference, streaming and several encoders/rerankers. The rendered table lists multilingual-e5-large at 2.24 GB, German Jina v2 and multilingual MiniLM. It does not list the report's complete small/base/Nomic-v2 shortlist. A Rust integration's model enum does not prove Python support. Model size is not process RAM. Prefixes, quantization and licensing differ per model.",
  "evidence_scope": "Read [README](https://github.com/qdrant/fastembed/), [model table](https://qdrant.github.io/fastembed/examples/Supported_Models/), [tutorial](https://qdrant.tech/documentation/tutorials-basics/generate-embeddings-fastembed/) and [registry source](https://raw.githubusercontent.com/qdrant/fastembed/main/fastembed/text/onnx_embedding.py). They support CPU ONNX inference, streaming and several encoders/rerankers. The rendered table lists multilingual-e5-large at 2.24 GB, German Jina v2 and multilingual MiniLM. It does not list the report's complete small/base/Nomic-v2 shortlist. A Rust integration's model enum does not prove Python support. Model size is not process RAM. Prefixes, quantization and licensing differ per model.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-289 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Qdrant/FastEmbed contributors; project credits Nirant Kasliwal as original creator. *FastEmbed*, *Supported Models*, *Generate Text Embeddings on CPU with FastEmbed and Qdrant*, and `fastembed/text/onnx_embedding.py`. Official undated living repository/docs, moving main, retrieved 2026-10-19. **Identity verified: yes. Support: partly.**

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Read [README](https://github.com/qdrant/fastembed/), [model table](https://qdrant.github.io/fastembed/examples/Supported_Models/), [tutorial](https://qdrant.tech/documentation/tutorials-basics/generate-embeddings-fastembed/) and [registry source](https://raw.githubusercontent.com/qdrant/fastembed/main/fastembed/text/onnx_embedding.py). They support CPU ONNX inference, streaming and several encoders/rerankers. The rendered table lists multilingual-e5-large at 2.24 GB, German Jina v2 and multilingual MiniLM. It does not list the report's complete small/base/Nomic-v2 shortlist. A Rust integration's model enum does not prove Python support. Model size is not process RAM. Prefixes, quantization and licensing differ per model.

### Checks, version and read scope

Read [README](https://github.com/qdrant/fastembed/), [model table](https://qdrant.github.io/fastembed/examples/Supported_Models/), [tutorial](https://qdrant.tech/documentation/tutorials-basics/generate-embeddings-fastembed/) and [registry source](https://raw.githubusercontent.com/qdrant/fastembed/main/fastembed/text/onnx_embedding.py). They support CPU ONNX inference, streaming and several encoders/rerankers. The rendered table lists multilingual-e5-large at 2.24 GB, German Jina v2 and multilingual MiniLM. It does not list the report's complete small/base/Nomic-v2 shortlist. A Rust integration's model enum does not prove Python support. Model size is not process RAM. Prefixes, quantization and licensing differ per model.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-01 | LanceDB/FastEmbed is the optimal DMW stack. | not verifiable | Feature evidence is real, but no shared DMW workload compares this stack with v1 or the earlier report's SQLite/USearch preference (LIT-280-290). |
| GEM-CL-VEC-30 | All named E5-small/base/large and Nomic-v2 models are out-of-box Python FastEmbed options. | not verifiable | The opened Python table/source verifies large and other listed models, not the whole shortlist. Rust/JS examples do not prove Python registration; no installed-version check was performed (LIT-289/316/317). |

### Numbers and setup limits

The rendered table lists multilingual-e5-large at 2.24 GB, German Jina v2 and multilingual MiniLM. It does not list the report's complete small/base/Nomic-v2 shortlist.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for FastEmbed evidence within [[Embeddings and vector indexes]]. Read [README](https://github.com/qdrant/fastembed/), [model table](https://qdrant.github.io/fastembed/examples/Supported_Models/), [tutorial](https://qdrant.tech/documentation/tutorials-basics/generate-embeddings-fastembed/) and [registry source](https://raw.githubusercontent.com/qdrant/fastembed/main/fastembed/text/onnx_embedding.py).

### Ours vs theirs

It does not list the report's complete small/base/Nomic-v2 shortlist. A Rust integration's model enum does not prove Python support. Model size is not process RAM. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not list the report's complete small/base/Nomic-v2 shortlist. A Rust integration's model enum does not prove Python support. Model size is not process RAM.

Related source identities: [[gem280-embedded-vector-databases-for-go|LIT-280]], [[gem281-duckdb-practical-guide|LIT-281]], [[gem282-lancedb-rabitq-feature-and-benchmark|LIT-282]], [[gem283-embedded-database-comparison|LIT-283]], [[gem284-sqlite-vec-release-and-roadmap-cluster|LIT-284]], [[gem285-node-sqlite-tutorial|LIT-285]], [[gem286-lancedb-official-operational-documentation-cluster|LIT-286]], [[gem287-local-embedding-comparison|LIT-287]], [[gem288-decoding-bullinger-letters|LIT-288]], [[gem290-runtime-memory-comparison|LIT-290]], [[gem316-surrealdb-fastembed-integration|LIT-316]], [[gem317-fastembed-javascript-package|LIT-317]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
