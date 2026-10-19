---
key: "gem539-vllm-serving-and-parser-contracts"
aliases: ["LIT-539"]
lit_ids: ["LIT-539"]
status: "skimmed"
read: "** Online Serving; tool quickstart and named-function section; reasoning field/migration table; ModelCard and UsageInfo source."
evidence_scope: "** Online Serving; tool quickstart and named-function section; reasoning field/migration table; ModelCard and UsageInfo source.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# vLLM serving and parser contracts

**vLLM contributors** | docs.vllm.ai | year not recorded

**Full citation:** vLLM contributors. *vLLM serving and parser contracts*. Publisher/platform: docs.vllm.ai. Undated living latest documentation and main source. Retrieved/checked 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://docs.vllm.ai/en/latest/serving/online_serving/ | https://docs.vllm.ai/en/latest/features/tool_calling/ | https://docs.vllm.ai/en/latest/features/reasoning_outputs/ | https://raw.githubusercontent.com/vllm-project/vllm/main/vllm/entrypoints/serve/engine/protocol.py

Key: `gem539-vllm-serving-and-parser-contracts` | Area: `providers` | Type: `document`

LIT IDs: LIT-539

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The server contract separates operations and model types. ModelCard includes nullable max_model_len without modality/tool fields. Tool support depends on template, parser and request mode. Current reasoning output is named reasoning, with a migration warning from reasoning_content. Wrapper environment variables are not the native vLLM contract. Named calls can be grammar-constrained; valid syntax does not prove task quality.",
  "claims": "| GEM-CL-CAP-01 | The inspected discovery surfaces expose materially different metadata. | yes | LIT-090, LIT-094, LIT-096, LIT-098, LIT-539. Verified provider contracts support the bounded comparison, not a universal nonexistence theorem. |\n| GEM-CL-CAP-17 | vLLM /v1/models max_model_len is the authoritative physical GPU KV-cache window. | partly | LIT-486, LIT-502, LIT-539. It is a nullable configured sequence-length field. CPU serving and other constraints refute the exclusive physical-GPU interpretation. |\n| GEM-CL-CAP-18 | MAX_MODEL_LEN, TOOL_CALL_PARSER, REASONING_PARSER and GUIDED_DECODING_BACKEND are universal native vLLM environment flags. | no | LIT-486, LIT-539. These exact environment names belong to Runpod's wrapper. Native CLI/backend contracts differ and evolve. |\n| GEM-CL-CAP-19 | Friendly aliases make vLLM vision input disappear. | partly | LIT-487, LIT-539. The described loss is netclaw's fallback and omission behavior, not an established universal vLLM server behavior. |\n| GEM-CL-CAP-21 | llama.cpp and vLLM have different timing and inspection surfaces exactly as listed. | partly | LIT-487, LIT-539, LIT-549. Broad difference confirmed; detailed timing keys include cache_n, while cached_tokens belongs to usage. Every-response guarantee was not established. |\n| GEM-CL-CAP-59 | A 1–5-token probe and HTTP 200/400/422 can resolve feature support reliably. | no | LIT-487, LIT-498, LIT-092, LIT-539. Acceptance can ignore input/parameters; failures can reflect auth, limits, schema or parser setup. No reliability experiment was run. |\n| GEM-CL-CAP-60 | Hashing base_url, model_id and creation/digest permits probing at most once per deployment lifecycle. | no | LIT-498, LIT-539. Same ID/weights can run with changed parsers, settings, account or operation. The proposed identity omits these changes. |\n| GEM-CL-CAP-67 | Anthropic effort, manual budgets and context clearing normalize transparently. | partly | LIT-094, LIT-542, LIT-538. Controls exist. Manual-budget exceptions, generation differences and context-editing beta/config rules defeat automatic proportional equivalence. |\n| GEM-CL-CAP-70 | Automatic XML thought/tool extraction and history clearing are safe transparent adaptations. | not verifiable | LIT-487, LIT-539, LIT-542. These require versioned parser rules, limits and tool authorization. No DMW implementation/security test was supplied. |\n| GEM-CL-CAP-73 | Every listed provider's structured-output strategy is equivalent native constrained grammar. | partly | LIT-092, LIT-543, LIT-546, LIT-539, LIT-108, LIT-551. Documented native schema mechanisms exist; request shapes, schema subsets, routing and failure cases differ. |\n| GEM-CL-CAP-76 | Forcing any tool-capable model to call a synthetic function guarantees strict schema output. | no | LIT-092, LIT-543, LIT-539. Generic tool support does not imply strict argument constraints or native grammar support. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "** Online Serving; tool quickstart and named-function section; reasoning field/migration table; ModelCard and UsageInfo source.",
  "evidence_scope": "** Online Serving; tool quickstart and named-function section; reasoning field/migration table; ModelCard and UsageInfo source.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-539 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** vLLM contributors. *vLLM serving and parser contracts*. Publisher/platform: docs.vllm.ai. Undated living latest documentation and main source. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The server contract separates operations and model types. ModelCard includes nullable max_model_len without modality/tool fields. Tool support depends on template, parser and request mode. Current reasoning output is named reasoning, with a migration warning from reasoning_content. Wrapper environment variables are not the native vLLM contract. Named calls can be grammar-constrained; valid syntax does not prove task quality.

### Checks, version and read scope

** Online Serving; tool quickstart and named-function section; reasoning field/migration table; ModelCard and UsageInfo source.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-01 | The inspected discovery surfaces expose materially different metadata. | yes | LIT-090, LIT-094, LIT-096, LIT-098, LIT-539. Verified provider contracts support the bounded comparison, not a universal nonexistence theorem. |
| GEM-CL-CAP-17 | vLLM /v1/models max_model_len is the authoritative physical GPU KV-cache window. | partly | LIT-486, LIT-502, LIT-539. It is a nullable configured sequence-length field. CPU serving and other constraints refute the exclusive physical-GPU interpretation. |
| GEM-CL-CAP-18 | MAX_MODEL_LEN, TOOL_CALL_PARSER, REASONING_PARSER and GUIDED_DECODING_BACKEND are universal native vLLM environment flags. | no | LIT-486, LIT-539. These exact environment names belong to Runpod's wrapper. Native CLI/backend contracts differ and evolve. |
| GEM-CL-CAP-19 | Friendly aliases make vLLM vision input disappear. | partly | LIT-487, LIT-539. The described loss is netclaw's fallback and omission behavior, not an established universal vLLM server behavior. |
| GEM-CL-CAP-21 | llama.cpp and vLLM have different timing and inspection surfaces exactly as listed. | partly | LIT-487, LIT-539, LIT-549. Broad difference confirmed; detailed timing keys include cache_n, while cached_tokens belongs to usage. Every-response guarantee was not established. |
| GEM-CL-CAP-59 | A 1–5-token probe and HTTP 200/400/422 can resolve feature support reliably. | no | LIT-487, LIT-498, LIT-092, LIT-539. Acceptance can ignore input/parameters; failures can reflect auth, limits, schema or parser setup. No reliability experiment was run. |
| GEM-CL-CAP-60 | Hashing base_url, model_id and creation/digest permits probing at most once per deployment lifecycle. | no | LIT-498, LIT-539. Same ID/weights can run with changed parsers, settings, account or operation. The proposed identity omits these changes. |
| GEM-CL-CAP-67 | Anthropic effort, manual budgets and context clearing normalize transparently. | partly | LIT-094, LIT-542, LIT-538. Controls exist. Manual-budget exceptions, generation differences and context-editing beta/config rules defeat automatic proportional equivalence. |
| GEM-CL-CAP-70 | Automatic XML thought/tool extraction and history clearing are safe transparent adaptations. | not verifiable | LIT-487, LIT-539, LIT-542. These require versioned parser rules, limits and tool authorization. No DMW implementation/security test was supplied. |
| GEM-CL-CAP-73 | Every listed provider's structured-output strategy is equivalent native constrained grammar. | partly | LIT-092, LIT-543, LIT-546, LIT-539, LIT-108, LIT-551. Documented native schema mechanisms exist; request shapes, schema subsets, routing and failure cases differ. |
| GEM-CL-CAP-76 | Forcing any tool-capable model to call a synthetic function guarantees strict schema output. | no | LIT-092, LIT-543, LIT-539. Generic tool support does not imply strict argument constraints or native grammar support. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is ** Online Serving; tool quickstart and named-function section; reasoning field/migration table; ModelCard and UsageInfo source.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for vLLM serving and parser contracts evidence within [[Provider capabilities]]. The server contract separates operations and model types.

### Ours vs theirs

Wrapper environment variables are not the native vLLM contract. Named calls can be grammar-constrained; valid syntax does not prove task quality. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Wrapper environment variables are not the native vLLM contract. Named calls can be grammar-constrained; valid syntax does not prove task quality.

Related source identities: [[openaindmodelinventory|LIT-090]], [[openaindreasoningoutputs|LIT-092]], [[anthropicndmodels|LIT-094]], [[google2026models|LIT-096]], [[ollamandmodels|LIT-098]], [[openrouterndrouting|LIT-108]], [[gem486-vllm-environment-variables-runpod-documentation|LIT-486]], [[gem487-vllm-quirks-netclaw|LIT-487]], [[gem498-pi-ollama-cloud-packages-pi|LIT-498]], [[gem502-deploying-llm-inference-on-cpus-with-red-hat-ai-inference-red-hat|LIT-502]], [[gem538-llm-provider-configuration-tinymce-documentation|LIT-538]], [[gem542-thinking-controls-manual-budgets-and-migration|LIT-542]], [[gem543-structured-outputs|LIT-543]], [[gem546-structured-outputs|LIT-546]], [[gem549-llama-cpp-http-server-readme|LIT-549]], [[gem551-migrate-to-the-responses-api|LIT-551]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
