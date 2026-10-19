---
key: "gem231-multilingual-minilm-checkpoint"
aliases: ["LIT-231"]
lit_ids: ["LIT-231"]
status: "skimmed"
read: "Card dimensions, pooling, architecture and local encoding example."
evidence_scope: "Card dimensions, pooling, architecture and local encoding example.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["retrieval"]
---
<!-- meta -->
# paraphrase-multilingual-MiniLM-L12-v2 model card

**Sentence Transformers contributors** | Undated living official documentation,  | year not recorded

**Full citation:** Sentence Transformers contributors. paraphrase-multilingual-MiniLM-L12-v2 model card. Undated living official documentation, retrieved 2026-10-19; no release pinned.

No local open-access PDF recorded; this may be a document or software source. | https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2

Key: `gem231-multilingual-minilm-checkpoint` | Area: `retrieval` | Type: `document`

LIT IDs: LIT-231

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The card gives 384 dimensions and a local SentenceTransformer flow. Five thousand float32 vectors need 7.68 MB of vector bytes. That is not the total resident memory of the index plus encoder. Historical Latin quality and quantized latency remain untested.",
  "claims": "| <a id=\"gem-cl-onto-084\"></a>GEM-CL-ONTO-084 | **partly** | Under 10 MB can cover 5,000 384-D float32 vectors (7.68 MB), not 1,024-D BGE-M3 vectors (20.48 MB) or the complete encoder/index process. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) |\n| <a id=\"gem-cl-onto-086\"></a>GEM-CL-ONTO-086 | **not verifiable** | Sub-8-ms quantized query embeddings on a standard CPU have no reproducible hardware/model/tokenizer/thread benchmark in the cited evidence. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), [LIT-234](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [LIT-235](https://github.com/pykeio/ort) |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Card dimensions, pooling, architecture and local encoding example.",
  "evidence_scope": "Card dimensions, pooling, architecture and local encoding example.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-231 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Sentence Transformers contributors. paraphrase-multilingual-MiniLM-L12-v2 model card. Undated living official documentation, retrieved 2026-10-19; no release pinned.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The card gives 384 dimensions and a local SentenceTransformer flow. Five thousand float32 vectors need 7.68 MB of vector bytes. That is not the total resident memory of the index plus encoder. Historical Latin quality and quantized latency remain untested.

### Checks, version and read scope

Card dimensions, pooling, architecture and local encoding example.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-084"></a>GEM-CL-ONTO-084 | **partly** | Under 10 MB can cover 5,000 384-D float32 vectors (7.68 MB), not 1,024-D BGE-M3 vectors (20.48 MB) or the complete encoder/index process. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) |
| <a id="gem-cl-onto-086"></a>GEM-CL-ONTO-086 | **not verifiable** | Sub-8-ms quantized query embeddings on a standard CPU have no reproducible hardware/model/tokenizer/thread benchmark in the cited evidence. | [LIT-230](https://huggingface.co/BAAI/bge-m3), [LIT-231](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), [LIT-234](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html), [LIT-235](https://github.com/pykeio/ort) |

### Numbers and setup limits

The card gives 384 dimensions and a local SentenceTransformer flow. Five thousand float32 vectors need 7.68 MB of vector bytes. That is not the total resident memory of the index plus encoder. Historical Latin quality and quantized latency remain untested.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for paraphrase-multilingual-MiniLM-L12-v2 model card evidence within [[Ontology lookup]]. Historical Latin quality and quantized latency remain untested.

### Ours vs theirs

That is not the total resident memory of the index plus encoder. Historical Latin quality and quantized latency remain untested. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? That is not the total resident memory of the index plus encoder. Historical Latin quality and quantized latency remain untested.

Related source identities: [[gem230-bge-m3|LIT-230]], [[gem234-onnx-runtime-quantization|LIT-234]], [[gem235-rust-ort|LIT-235]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
