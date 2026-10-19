---
key: "gem234-onnx-runtime-quantization"
aliases: ["LIT-234"]
lit_ids: ["LIT-234"]
status: "skimmed"
read: "Quantization, accuracy debugging, CPU formats and performance FAQ."
evidence_scope: "Quantization, accuracy debugging, CPU formats and performance FAQ.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["retrieval"]
---
<!-- meta -->
# Quantize ONNX Models

**Microsoft and ONNX Runtime contributors** | Undated living official documentation,  | year not recorded

**Full citation:** Microsoft and ONNX Runtime contributors. Quantize ONNX Models. Undated living official documentation, retrieved 2026-10-19; no release pinned.

No local open-access PDF recorded; this may be a document or software source. | https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html

Key: `gem234-onnx-runtime-quantization` | Area: `retrieval` | Type: `document`

LIT IDs: LIT-234

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The official guide documents quantization and explicitly warns that accuracy and speed depend on model and hardware. Quantization can be slower on some devices. It supports an optimization experiment, not the report’s fixed latency or seamless replacement of v1 embeddings.",
  "claims": "| <a id=\"gem-cl-onto-086\"></a>GEM-CL-ONTO-086 | **not verifiable** | Sub-8-ms quantized query embeddings on a standard CPU have no reproducible hardware/model/tokenizer/thread benchmark in the cited evidence. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), [LIT-234](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [LIT-235](https://github.com/pykeio/ort) |\n| <a id=\"gem-cl-onto-101\"></a>GEM-CL-ONTO-101 | **no** | The report’s phase-two server ONNX replacement conflicts with supplied local-first and v1 sentence-transformers-first intent. This is a design comparison, not a literature performance finding. | [LIT-234](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [LIT-235](https://github.com/pykeio/ort) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Quantization, accuracy debugging, CPU formats and performance FAQ.",
  "evidence_scope": "Quantization, accuracy debugging, CPU formats and performance FAQ.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-234 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Microsoft and ONNX Runtime contributors. Quantize ONNX Models. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The official guide documents quantization and explicitly warns that accuracy and speed depend on model and hardware. Quantization can be slower on some devices. It supports an optimization experiment, not the report’s fixed latency or seamless replacement of v1 embeddings.

### Checks, version and read scope

Quantization, accuracy debugging, CPU formats and performance FAQ.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-086"></a>GEM-CL-ONTO-086 | **not verifiable** | Sub-8-ms quantized query embeddings on a standard CPU have no reproducible hardware/model/tokenizer/thread benchmark in the cited evidence. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), [LIT-234](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [LIT-235](https://github.com/pykeio/ort) |
| <a id="gem-cl-onto-101"></a>GEM-CL-ONTO-101 | **no** | The report’s phase-two server ONNX replacement conflicts with supplied local-first and v1 sentence-transformers-first intent. This is a design comparison, not a literature performance finding. | [LIT-234](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [LIT-235](https://github.com/pykeio/ort) |

### Numbers and setup limits

It supports an optimization experiment, not the report’s fixed latency or seamless replacement of v1 embeddings.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Quantize ONNX Models evidence within [[Ontology lookup]]. The official guide documents quantization and explicitly warns that accuracy and speed depend on model and hardware.

### Ours vs theirs

It supports an optimization experiment, not the report’s fixed latency or seamless replacement of v1 embeddings. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It supports an optimization experiment, not the report’s fixed latency or seamless replacement of v1 embeddings.

Related source identities: [[gem230-bge-m3|LIT-230]], [[gem231-multilingual-minilm-checkpoint|LIT-231]], [[gem235-rust-ort|LIT-235]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
