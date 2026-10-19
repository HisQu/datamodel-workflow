---
key: "gem487-vllm-quirks-netclaw"
aliases: ["LIT-487"]
lit_ids: ["LIT-487"]
status: "skimmed"
read: "All troubleshooting sections; linked upstream issue. Primary resolution: LIT-539, LIT-540, LIT-549."
evidence_scope: "All troubleshooting sections; linked upstream issue. Primary resolution: LIT-539, LIT-540, LIT-549.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# vLLM Quirks | netclaw

**Petabridge, LLC; netclaw contributors** | netclaw.dev | year not recorded

**Full citation:** Petabridge, LLC; netclaw contributors. *vLLM Quirks | netclaw*. Publisher/platform: netclaw.dev. Undated living troubleshooting page; copyright 2026. Retrieved/checked 2026-10-19. Citation IDs: 9.

No local open-access PDF recorded; this may be a document or software source. | https://netclaw.dev/troubleshooting/vllm/

Key: `gem487-vllm-quirks-netclaw` | Area: `providers` | Type: `document`

LIT IDs: LIT-487

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The page describes netclaw's own alias lookup, image omission, parser fallback and telemetry. Its linked upstream issue is real but was closed as fixed in May 2026. Later similar reports remain comments. The page supports investigating deployment-specific quirks, not automatically parsing every vLLM text stream into executable tool calls.",
  "claims": "| GEM-CL-CAP-19 | Friendly aliases make vLLM vision input disappear. | partly | LIT-487, LIT-539. The described loss is netclaw's fallback and omission behavior, not an established universal vLLM server behavior. |\n| GEM-CL-CAP-20 | The Hermes streaming bug remains open since v0.15.1 and requires an XML fallback on every deployment. | no | LIT-487, LIT-540. Issue opened January 7 and closed fixed May 21. Later comments warrant version-specific investigation, not universal fallback. |\n| GEM-CL-CAP-21 | llama.cpp and vLLM have different timing and inspection surfaces exactly as listed. | partly | LIT-487, LIT-539, LIT-549. Broad difference confirmed; detailed timing keys include cache_n, while cached_tokens belongs to usage. Every-response guarantee was not established. |\n| GEM-CL-CAP-56 | Stripping vendor prefixes, date suffixes and quantization tags safely resolves canonical model identity. | no | LIT-101, LIT-489, LIT-487. Primary evidence supplies explicit relationships or exact keys, not this lossy heuristic. Deployment/model revisions must remain distinct. |\n| GEM-CL-CAP-59 | A 1–5-token probe and HTTP 200/400/422 can resolve feature support reliably. | no | LIT-487, LIT-498, LIT-092, LIT-539. Acceptance can ignore input/parameters; failures can reflect auth, limits, schema or parser setup. No reliability experiment was run. |\n| GEM-CL-CAP-61 | Referenced applications establish the report's exact project/global/environment override order. | not verifiable | LIT-498, LIT-487. Pi documents environment overrides above config. DMW's reviewed project overrides are a separate policy choice. |\n| GEM-CL-CAP-70 | Automatic XML thought/tool extraction and history clearing are safe transparent adaptations. | not verifiable | LIT-487, LIT-539, LIT-542. These require versioned parser rules, limits and tool authorization. No DMW implementation/security test was supplied. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "All troubleshooting sections; linked upstream issue. Primary resolution: LIT-539, LIT-540, LIT-549.",
  "evidence_scope": "All troubleshooting sections; linked upstream issue. Primary resolution: LIT-539, LIT-540, LIT-549.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-487 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Petabridge, LLC; netclaw contributors. *vLLM Quirks | netclaw*. Publisher/platform: netclaw.dev. Undated living troubleshooting page; copyright 2026. Retrieved/checked 2026-10-19. Citation IDs: 9.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The page describes netclaw's own alias lookup, image omission, parser fallback and telemetry. Its linked upstream issue is real but was closed as fixed in May 2026. Later similar reports remain comments. The page supports investigating deployment-specific quirks, not automatically parsing every vLLM text stream into executable tool calls.

### Checks, version and read scope

All troubleshooting sections; linked upstream issue. Primary resolution: LIT-539, LIT-540, LIT-549.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-19 | Friendly aliases make vLLM vision input disappear. | partly | LIT-487, LIT-539. The described loss is netclaw's fallback and omission behavior, not an established universal vLLM server behavior. |
| GEM-CL-CAP-20 | The Hermes streaming bug remains open since v0.15.1 and requires an XML fallback on every deployment. | no | LIT-487, LIT-540. Issue opened January 7 and closed fixed May 21. Later comments warrant version-specific investigation, not universal fallback. |
| GEM-CL-CAP-21 | llama.cpp and vLLM have different timing and inspection surfaces exactly as listed. | partly | LIT-487, LIT-539, LIT-549. Broad difference confirmed; detailed timing keys include cache_n, while cached_tokens belongs to usage. Every-response guarantee was not established. |
| GEM-CL-CAP-56 | Stripping vendor prefixes, date suffixes and quantization tags safely resolves canonical model identity. | no | LIT-101, LIT-489, LIT-487. Primary evidence supplies explicit relationships or exact keys, not this lossy heuristic. Deployment/model revisions must remain distinct. |
| GEM-CL-CAP-59 | A 1–5-token probe and HTTP 200/400/422 can resolve feature support reliably. | no | LIT-487, LIT-498, LIT-092, LIT-539. Acceptance can ignore input/parameters; failures can reflect auth, limits, schema or parser setup. No reliability experiment was run. |
| GEM-CL-CAP-61 | Referenced applications establish the report's exact project/global/environment override order. | not verifiable | LIT-498, LIT-487. Pi documents environment overrides above config. DMW's reviewed project overrides are a separate policy choice. |
| GEM-CL-CAP-70 | Automatic XML thought/tool extraction and history clearing are safe transparent adaptations. | not verifiable | LIT-487, LIT-539, LIT-542. These require versioned parser rules, limits and tool authorization. No DMW implementation/security test was supplied. |

### Numbers and setup limits

Its linked upstream issue is real but was closed as fixed in May 2026.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for vLLM Quirks | netclaw evidence within [[Provider capabilities]]. The page describes netclaw's own alias lookup, image omission, parser fallback and telemetry.

### Ours vs theirs

The page supports investigating deployment-specific quirks, not automatically parsing every vLLM text stream into executable tool calls. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The page supports investigating deployment-specific quirks, not automatically parsing every vLLM text stream into executable tool calls.

Related source identities: [[openaindreasoningoutputs|LIT-092]], [[modelsdevndrecords|LIT-101]], [[gem489-catalog-package-github-com-voocel-litellm-catalog-go-packages|LIT-489]], [[gem498-pi-ollama-cloud-packages-pi|LIT-498]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]], [[gem540-streaming-mode-with-tool-call-parser-hermes-returns-raw-text-inst|LIT-540]], [[gem542-thinking-controls-manual-budgets-and-migration|LIT-542]], [[gem549-llama-cpp-http-server-readme|LIT-549]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
