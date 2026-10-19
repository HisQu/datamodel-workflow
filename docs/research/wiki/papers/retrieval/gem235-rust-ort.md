---
key: "gem235-rust-ort"
aliases: ["LIT-235"]
lit_ids: ["LIT-235"]
status: "skimmed"
read: "Official README and runtime description."
evidence_scope: "Official README and runtime description.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["retrieval"]
---
<!-- meta -->
# ort: Fast ML inference and training for ONNX models in Rust

**pyke and ort contributors** | Undated living official documentation,  | year not recorded

**Full citation:** pyke and ort contributors. ort: Fast ML inference and training for ONNX models in Rust. Undated living official documentation, retrieved 2026-10-19; no release pinned.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/pykeio/ort

Key: `gem235-rust-ort` | Area: `retrieval` | Type: `document`

LIT IDs: LIT-235

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The crate offers ONNX Runtime access from Rust. This verifies a deployment option. It neither selects Rust for DMW nor demonstrates the report’s embedding speed on a standard CPU.",
  "claims": "| <a id=\"gem-cl-onto-086\"></a>GEM-CL-ONTO-086 | **not verifiable** | Sub-8-ms quantized query embeddings on a standard CPU have no reproducible hardware/model/tokenizer/thread benchmark in the cited evidence. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), [LIT-234](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [LIT-235](https://github.com/pykeio/ort) |\n| <a id=\"gem-cl-onto-101\"></a>GEM-CL-ONTO-101 | **no** | The report’s phase-two server ONNX replacement conflicts with supplied local-first and v1 sentence-transformers-first intent. This is a design comparison, not a literature performance finding. | [LIT-234](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [LIT-235](https://github.com/pykeio/ort) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Official README and runtime description.",
  "evidence_scope": "Official README and runtime description.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-235 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** pyke and ort contributors. ort: Fast ML inference and training for ONNX models in Rust. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The crate offers ONNX Runtime access from Rust. This verifies a deployment option. It neither selects Rust for DMW nor demonstrates the report’s embedding speed on a standard CPU.

### Checks, version and read scope

Official README and runtime description.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-086"></a>GEM-CL-ONTO-086 | **not verifiable** | Sub-8-ms quantized query embeddings on a standard CPU have no reproducible hardware/model/tokenizer/thread benchmark in the cited evidence. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), [LIT-234](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [LIT-235](https://github.com/pykeio/ort) |
| <a id="gem-cl-onto-101"></a>GEM-CL-ONTO-101 | **no** | The report’s phase-two server ONNX replacement conflicts with supplied local-first and v1 sentence-transformers-first intent. This is a design comparison, not a literature performance finding. | [LIT-234](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [LIT-235](https://github.com/pykeio/ort) |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Official README and runtime description.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for ort: Fast ML inference and training for ONNX models in Rust evidence within [[Ontology lookup]]. It neither selects Rust for DMW nor demonstrates the report’s embedding speed on a standard CPU.

### Ours vs theirs

It neither selects Rust for DMW nor demonstrates the report’s embedding speed on a standard CPU. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It neither selects Rust for DMW nor demonstrates the report’s embedding speed on a standard CPU.

Related source identities: [[gem230-bge-m3|LIT-230]], [[gem231-multilingual-minilm-checkpoint|LIT-231]], [[gem234-onnx-runtime-quantization|LIT-234]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
