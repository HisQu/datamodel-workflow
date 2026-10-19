---
key: "gem498-pi-ollama-cloud-packages-pi"
aliases: ["LIT-498"]
lit_ids: ["LIT-498"]
status: "skimmed"
read: "Features, model registration field table and configuration precedence. Primary resolution: LIT-098, LIT-099."
evidence_scope: "Features, model registration field table and configuration precedence. Primary resolution: LIT-098, LIT-099.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# pi-ollama-cloud · Packages · Pi

**fgrehm, public maintainer handle** | pi.dev | 2026

**Full citation:** fgrehm, public maintainer handle. *pi-ollama-cloud · Packages · Pi*. Publisher/platform: pi.dev. Pi package pi-ollama-cloud v0.13.0, published 2026-10-07. Retrieved/checked 2026-10-19. Citation IDs: 23.

No local open-access PDF recorded; this may be a document or software source. | https://pi.dev/packages/pi-ollama-cloud

Key: `gem498-pi-ollama-cloud-packages-pi` | Area: `providers` | Type: `document`

LIT IDs: LIT-498

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-10-07",
  "identity_verified": true,
  "summary": "The package describes live cloud discovery plus baked-in fallback tables. It explicitly defaults missing context to 128000 and unprobed output to 32768. Unmatched prices default to zero. Those are plugin choices that conflict with evidence-only DMW discovery. Its environment override also outranks config files.",
  "claims": "| GEM-CL-CAP-12 | Ollama cloud /v1/models and local /api/tags share the full file-metadata response listed in the report. | no | LIT-497, LIT-498. The report conflates OpenAI-compatible inventory with native local tags metadata. |\n| GEM-CL-CAP-15 | Cloud output limits need a fallback of 32768 when absent. | partly | LIT-498, LIT-099. 32768 is the plugin's fallback, not a verified provider limit or a DMW requirement. Keep unknown instead. |\n| GEM-CL-CAP-54 | Five strict precedence layers are necessary and sufficient for durable capability resolution. | not verifiable | LIT-488, LIT-498, LIT-525. This is the report's architecture proposal. No cited contract or DMW validation establishes it. |\n| GEM-CL-CAP-55 | Bundled snapshots plus asynchronous refresh guarantee uninterrupted air-gapped operation. | partly | LIT-484, LIT-498, LIT-525, LIT-104. They can avoid network-dependent metadata startup. They cannot guarantee hosted inference, fresh access or model availability. |\n| GEM-CL-CAP-58 | Automatically probing unknowns or running optimistically with an assumption is the correct step gate. | not verifiable | LIT-488, LIT-498, LIT-518. Proposed policy, not demonstrated correctness. It differs from CAP-1/CAP-3 and P-15 E-6. |\n| GEM-CL-CAP-59 | A 1–5-token probe and HTTP 200/400/422 can resolve feature support reliably. | no | LIT-487, LIT-498, LIT-092, LIT-539. Acceptance can ignore input/parameters; failures can reflect auth, limits, schema or parser setup. No reliability experiment was run. |\n| GEM-CL-CAP-60 | Hashing base_url, model_id and creation/digest permits probing at most once per deployment lifecycle. | no | LIT-498, LIT-539. Same ID/weights can run with changed parsers, settings, account or operation. The proposed identity omits these changes. |\n| GEM-CL-CAP-61 | Referenced applications establish the report's exact project/global/environment override order. | not verifiable | LIT-498, LIT-487. Pi documents environment overrides above config. DMW's reviewed project overrides are a separate policy choice. |\n| GEM-CL-CAP-69 | Ollama thinking is universally a reversible boolean inferred from show. | partly | LIT-098, LIT-497, LIT-498. Some contracts expose boolean values; generation accepts levels too. Use the actual advertised choices, not a fixed toggle. |\n| GEM-CL-CAP-80 | Local inference or an academic host by itself verifies a zero price. | no | LIT-498, LIT-510, LIT-508. Record route-specific actual metering and terms. Local resource cost, subscription-equivalent prices, fair-use access and commercial routes differ. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Features, model registration field table and configuration precedence. Primary resolution: LIT-098, LIT-099.",
  "evidence_scope": "Features, model registration field table and configuration precedence. Primary resolution: LIT-098, LIT-099.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-498 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** fgrehm, public maintainer handle. *pi-ollama-cloud · Packages · Pi*. Publisher/platform: pi.dev. Pi package pi-ollama-cloud v0.13.0, published 2026-10-07. Retrieved/checked 2026-10-19. Citation IDs: 23.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The package describes live cloud discovery plus baked-in fallback tables. It explicitly defaults missing context to 128000 and unprobed output to 32768. Unmatched prices default to zero. Those are plugin choices that conflict with evidence-only DMW discovery. Its environment override also outranks config files.

### Checks, version and read scope

Features, model registration field table and configuration precedence. Primary resolution: LIT-098, LIT-099.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-12 | Ollama cloud /v1/models and local /api/tags share the full file-metadata response listed in the report. | no | LIT-497, LIT-498. The report conflates OpenAI-compatible inventory with native local tags metadata. |
| GEM-CL-CAP-15 | Cloud output limits need a fallback of 32768 when absent. | partly | LIT-498, LIT-099. 32768 is the plugin's fallback, not a verified provider limit or a DMW requirement. Keep unknown instead. |
| GEM-CL-CAP-54 | Five strict precedence layers are necessary and sufficient for durable capability resolution. | not verifiable | LIT-488, LIT-498, LIT-525. This is the report's architecture proposal. No cited contract or DMW validation establishes it. |
| GEM-CL-CAP-55 | Bundled snapshots plus asynchronous refresh guarantee uninterrupted air-gapped operation. | partly | LIT-484, LIT-498, LIT-525, LIT-104. They can avoid network-dependent metadata startup. They cannot guarantee hosted inference, fresh access or model availability. |
| GEM-CL-CAP-58 | Automatically probing unknowns or running optimistically with an assumption is the correct step gate. | not verifiable | LIT-488, LIT-498, LIT-518. Proposed policy, not demonstrated correctness. It differs from CAP-1/CAP-3 and P-15 E-6. |
| GEM-CL-CAP-59 | A 1–5-token probe and HTTP 200/400/422 can resolve feature support reliably. | no | LIT-487, LIT-498, LIT-092, LIT-539. Acceptance can ignore input/parameters; failures can reflect auth, limits, schema or parser setup. No reliability experiment was run. |
| GEM-CL-CAP-60 | Hashing base_url, model_id and creation/digest permits probing at most once per deployment lifecycle. | no | LIT-498, LIT-539. Same ID/weights can run with changed parsers, settings, account or operation. The proposed identity omits these changes. |
| GEM-CL-CAP-61 | Referenced applications establish the report's exact project/global/environment override order. | not verifiable | LIT-498, LIT-487. Pi documents environment overrides above config. DMW's reviewed project overrides are a separate policy choice. |
| GEM-CL-CAP-69 | Ollama thinking is universally a reversible boolean inferred from show. | partly | LIT-098, LIT-497, LIT-498. Some contracts expose boolean values; generation accepts levels too. Use the actual advertised choices, not a fixed toggle. |
| GEM-CL-CAP-80 | Local inference or an academic host by itself verifies a zero price. | no | LIT-498, LIT-510, LIT-508. Record route-specific actual metering and terms. Local resource cost, subscription-equivalent prices, fair-use access and commercial routes differ. |

### Numbers and setup limits

It explicitly defaults missing context to 128000 and unprobed output to 32768.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for pi-ollama-cloud · Packages · Pi evidence within [[Provider capabilities]]. Those are plugin choices that conflict with evidence-only DMW discovery.

### Ours vs theirs

Those are plugin choices that conflict with evidence-only DMW discovery. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Those are plugin choices that conflict with evidence-only DMW discovery.

Related source identities: [[openaindreasoningoutputs|LIT-092]], [[ollamandmodels|LIT-098]], [[ollamandcontext|LIT-099]], [[litellmndloader|LIT-104]], [[gem484-raycast-store-models-dev|LIT-484]], [[gem487-vllm-quirks-netclaw|LIT-487]], [[gem488-models-dev-api-routing-pricing-and-capability-checks-wavespeed-bl|LIT-488]], [[gem497-ollama-docs-api-md-at-main-ollama-ollama-github|LIT-497]], [[gem508-institutional-access-to-ai-services-documentation-for-hpc|LIT-508]], [[gem510-ai-toollab-llm-api-access-ag-generative-ki|LIT-510]], [[gem518-acpruntime-package-github-com-saaskit-dev-acp-runtime-go-go-packa|LIT-518]], [[gem525-auto-sync-new-models-day-0-launches-litellm|LIT-525]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
