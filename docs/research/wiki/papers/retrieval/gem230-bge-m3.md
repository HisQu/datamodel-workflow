---
key: "gem230-bge-m3"
aliases: ["LIT-230", "LIT-345"]
lit_ids: ["LIT-230", "LIT-345"]
status: "skimmed"
read: "Official card’s specifications and usage."
evidence_scope: "Official card’s specifications and usage.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["retrieval"]
---
<!-- meta -->
# BAAI/bge-m3 model card

**BAAI / FlagEmbedding contributors** | Undated living official documentation,  | year not recorded

**Full citation:** BAAI / FlagEmbedding contributors. BAAI/bge-m3 model card. Undated living official documentation, retrieved 2026-10-19; no release pinned.

No local open-access PDF recorded; this may be a document or software source. | https://huggingface.co/BAAI/bge-m3

Key: `gem230-bge-m3` | Area: `retrieval` | Type: `document`

LIT IDs: LIT-230, LIT-345

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The card reports 1,024-dimensional vectors and multiple retrieval modes. This verifies the model identity. It provides no universal sub-8-ms CPU bound. Five thousand float32 vectors alone need 20.48 MB, before runtime, labels or index overhead.",
  "claims": "| <a id=\"gem-cl-onto-084\"></a>GEM-CL-ONTO-084 | **partly** | Under 10 MB can cover 5,000 384-D float32 vectors (7.68 MB), not 1,024-D BGE-M3 vectors (20.48 MB) or the complete encoder/index process. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) |\n| <a id=\"gem-cl-onto-086\"></a>GEM-CL-ONTO-086 | **not verifiable** | Sub-8-ms quantized query embeddings on a standard CPU have no reproducible hardware/model/tokenizer/thread benchmark in the cited evidence. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), [LIT-234](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [LIT-235](https://github.com/pykeio/ort) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Official card’s specifications and usage.",
  "evidence_scope": "Official card’s specifications and usage.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-230 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** BAAI / FlagEmbedding contributors. BAAI/bge-m3 model card. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The card reports 1,024-dimensional vectors and multiple retrieval modes. This verifies the model identity. It provides no universal sub-8-ms CPU bound. Five thousand float32 vectors alone need 20.48 MB, before runtime, labels or index overhead.

### Checks, version and read scope

Official card’s specifications and usage.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-084"></a>GEM-CL-ONTO-084 | **partly** | Under 10 MB can cover 5,000 384-D float32 vectors (7.68 MB), not 1,024-D BGE-M3 vectors (20.48 MB) or the complete encoder/index process. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) |
| <a id="gem-cl-onto-086"></a>GEM-CL-ONTO-086 | **not verifiable** | Sub-8-ms quantized query embeddings on a standard CPU have no reproducible hardware/model/tokenizer/thread benchmark in the cited evidence. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), [LIT-234](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [LIT-235](https://github.com/pykeio/ort) |

### Numbers and setup limits

The card reports 1,024-dimensional vectors and multiple retrieval modes. It provides no universal sub-8-ms CPU bound. Five thousand float32 vectors alone need 20.48 MB, before runtime, labels or index overhead.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for BAAI/bge-m3 model card evidence within [[Ontology lookup]]. Five thousand float32 vectors alone need 20.48 MB, before runtime, labels or index overhead.

### Ours vs theirs

It provides no universal sub-8-ms CPU bound. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It provides no universal sub-8-ms CPU bound.

Related source identities: [[gem231-multilingual-minilm-checkpoint|LIT-231]], [[gem234-onnx-runtime-quantization|LIT-234]], [[gem235-rust-ort|LIT-235]].

## Gemini report attribution: LIT-345 · Embeddings and vector indexes

[[Gemini Embeddings and vector indexes]] · [Completed source audit](../../../literature/gemini/vector-search.md) · [Captured report](../../../2026-10-20-gemini/local-first-vector-search.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** BAAI/BGE contributors. *BAAI/bge-m3*. Official undated living model card, retrieved 2026-10-19. **Identity verified: yes. Support: partly.** [Working primary card](https://huggingface.co/BAAI/bge-m3).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The model and usage sections document multilingual dense, sparse and multi-vector retrieval. This supports Gemini's feature description and a possible evaluation candidate. It does not establish native sparse output through every ONNX wrapper, the report's CPU throughput or historical-corpus rank. Combining sparse/dense results is another retrieval policy requiring recorded settings. A model family's features should not be inferred solely from its dimensionality or an integration vendor's recommendation.

### Checks, version and read scope

The model and usage sections document multilingual dense, sparse and multi-vector retrieval. This supports Gemini's feature description and a possible evaluation candidate. It does not establish native sparse output through every ONNX wrapper, the report's CPU throughput or historical-corpus rank. Combining sparse/dense results is another retrieval policy requiring recorded settings. A model family's features should not be inferred solely from its dimensionality or an integration vendor's recommendation.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Checked evidence / correction |
|---|---|---|---|
| GEM-CL-VEC-28 | The report's encoder dimensions, model names and licences can be treated as a fixed application table. | partly | Several cards support dimensions/licences, but exact IDs and versions matter. Nomic's ID includes -moe and Jina v3 has a non-commercial licence (LIT-342-345). |
| GEM-CL-VEC-40 | Current multilingual models are proven strongest for mixed historical Latin/ENHG. | not verifiable | Corpus use, broad model coverage and modern benchmarks do not establish a DMW ranking (LIT-288/293/304/342-345). |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is The model and usage sections document multilingual dense, sparse and multi-vector retrieval. This supports Gemini's feature description and a possible evaluation candidate. It does not establish native sparse output through every ONNX wrapper, the report's CPU throughput or historical-corpus rank. Combining sparse/dense results is another retrieval policy requiring recorded settings. A model family's features should not be inferred solely from its dimensionality or an integration vendor's recommendation.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for BAAI/bge-m3 model card evidence within [[Embeddings and vector indexes]]. It does not establish native sparse output through every ONNX wrapper, the report's CPU throughput or historical-corpus rank.

### Ours vs theirs

It does not establish native sparse output through every ONNX wrapper, the report's CPU throughput or historical-corpus rank. A model family's features should not be inferred solely from its dimensionality or an integration vendor's recommendation. The report-level comparison and advisory recommendations are in [[Gemini Embeddings and vector indexes]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not establish native sparse output through every ONNX wrapper, the report's CPU throughput or historical-corpus rank. A model family's features should not be inferred solely from its dimensionality or an integration vendor's recommendation.

Related source identities: [[gem288-decoding-bullinger-letters|LIT-288]], [[gem293-mmteb-primary-paper|LIT-293]], [[gem304-enhg-translation-study|LIT-304]], [[gem342-nomic-multilingual-moe-model-card|LIT-342]], [[gem343-jina-v3-model-card|LIT-343]], [[gem344-multilingual-e5-base-card|LIT-344]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
