---
key: "gem486-vllm-environment-variables-runpod-documentation"
aliases: ["LIT-486"]
lit_ids: ["LIT-486"]
status: "skimmed"
read: "Model, guided decoding, OpenAI compatibility and parser variables. Primary resolution: LIT-539."
evidence_scope: "Model, guided decoding, OpenAI compatibility and parser variables. Primary resolution: LIT-539.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# vLLM environment variables - Runpod Documentation

**Runpod** | docs.runpod.io | 2026

**Full citation:** Runpod. *vLLM environment variables - Runpod Documentation*. Publisher/platform: docs.runpod.io. Living Runpod Serverless documentation; page says last modified 2026-07-20. Retrieved/checked 2026-10-19. Citation IDs: 8.

No local open-access PDF recorded; this may be a document or software source. | https://docs.runpod.io/serverless/vllm/environment-variables

Key: `gem486-vllm-environment-variables-runpod-documentation` | Area: `providers` | Type: `document`

LIT IDs: LIT-486

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-07-20",
  "identity_verified": true,
  "summary": "Runpod documents worker environment variables for model length, aliases and parsing. These names configure its container wrapper. Native vLLM documentation uses CLI arguments and has a changing backend/parser surface. Runpod configuration is evidence about that deployment, not the universal vLLM interface.",
  "claims": "| GEM-CL-CAP-17 | vLLM /v1/models max_model_len is the authoritative physical GPU KV-cache window. | partly | LIT-486, LIT-502, LIT-539. It is a nullable configured sequence-length field. CPU serving and other constraints refute the exclusive physical-GPU interpretation. |\n| GEM-CL-CAP-18 | MAX_MODEL_LEN, TOOL_CALL_PARSER, REASONING_PARSER and GUIDED_DECODING_BACKEND are universal native vLLM environment flags. | no | LIT-486, LIT-539. These exact environment names belong to Runpod's wrapper. Native CLI/backend contracts differ and evolve. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Model, guided decoding, OpenAI compatibility and parser variables. Primary resolution: LIT-539.",
  "evidence_scope": "Model, guided decoding, OpenAI compatibility and parser variables. Primary resolution: LIT-539.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-486 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Runpod. *vLLM environment variables - Runpod Documentation*. Publisher/platform: docs.runpod.io. Living Runpod Serverless documentation; page says last modified 2026-07-20. Retrieved/checked 2026-10-19. Citation IDs: 8.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Runpod documents worker environment variables for model length, aliases and parsing. These names configure its container wrapper. Native vLLM documentation uses CLI arguments and has a changing backend/parser surface. Runpod configuration is evidence about that deployment, not the universal vLLM interface.

### Checks, version and read scope

Model, guided decoding, OpenAI compatibility and parser variables. Primary resolution: LIT-539.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-17 | vLLM /v1/models max_model_len is the authoritative physical GPU KV-cache window. | partly | LIT-486, LIT-502, LIT-539. It is a nullable configured sequence-length field. CPU serving and other constraints refute the exclusive physical-GPU interpretation. |
| GEM-CL-CAP-18 | MAX_MODEL_LEN, TOOL_CALL_PARSER, REASONING_PARSER and GUIDED_DECODING_BACKEND are universal native vLLM environment flags. | no | LIT-486, LIT-539. These exact environment names belong to Runpod's wrapper. Native CLI/backend contracts differ and evolve. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Model, guided decoding, OpenAI compatibility and parser variables. Primary resolution: LIT-539.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for vLLM environment variables - Runpod Documentation evidence within [[Provider capabilities]]. Runpod configuration is evidence about that deployment, not the universal vLLM interface.

### Ours vs theirs

Runpod configuration is evidence about that deployment, not the universal vLLM interface. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Runpod configuration is evidence about that deployment, not the universal vLLM interface.

Related source identities: [[gem502-deploying-llm-inference-on-cpus-with-red-hat-ai-inference-red-hat|LIT-502]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
