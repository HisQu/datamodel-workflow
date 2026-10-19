---
key: "gem497-ollama-docs-api-md-at-main-ollama-ollama-github"
aliases: ["LIT-497"]
lit_ids: ["LIT-497"]
status: "skimmed"
read: "API conventions, generation/JSON mode, chat and model information sections. Primary resolution: LIT-098, LIT-099."
evidence_scope: "API conventions, generation/JSON mode, chat and model information sections. Primary resolution: LIT-098, LIT-099.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# ollama/docs/api.md at main · ollama/ollama · GitHub

**Ollama contributors** | github.com | year not recorded

**Full citation:** Ollama contributors. *ollama/docs/api.md at main · ollama/ollama · GitHub*. Publisher/platform: github.com. GitHub main/docs/api.md; undated moving document; query variants are one identity. Retrieved/checked 2026-10-19. Citation IDs: 22, 69.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/ollama/ollama/blob/main/docs/api.md | https://github.com/ollama/ollama/blob/main/docs/api.md?plain=1 | https://raw.githubusercontent.com/ollama/ollama/main/docs/api.md | https://ollama.com/v1/models

Key: `gem497-ollama-docs-api-md-at-main-ollama-ollama-github` | Area: `providers` | Type: `document`

LIT IDs: LIT-497

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The API document distinguishes tags, show, generation, chat and runtime inspection. It documents JSON schema format, JSON prompt guidance, model tags and thinking controls that can include levels. Its local tags response is not automatically the response shape of the cloud OpenAI-compatible inventory.",
  "claims": "| GEM-CL-CAP-12 | Ollama cloud /v1/models and local /api/tags share the full file-metadata response listed in the report. | no | LIT-497, LIT-498. The report conflates OpenAI-compatible inventory with native local tags metadata. |\n| GEM-CL-CAP-13 | Ollama show exposes capabilities, thinking controls, model_info, parameters and template origin. | yes | LIT-098. Current show contract confirms these fields; individual presence and meaning still matter. |\n| GEM-CL-CAP-69 | Ollama thinking is universally a reversible boolean inferred from show. | partly | LIT-098, LIT-497, LIT-498. Some contracts expose boolean values; generation accepts levels too. Use the actual advertised choices, not a fixed toggle. |\n| GEM-CL-CAP-75 | JSON syntax mode needs prompt guidance and client-side schema validation to meet a richer contract. | yes | LIT-497, LIT-092. Ollama documents whitespace risk without JSON instructions. Syntax alone is not schema enforcement. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "API conventions, generation/JSON mode, chat and model information sections. Primary resolution: LIT-098, LIT-099.",
  "evidence_scope": "API conventions, generation/JSON mode, chat and model information sections. Primary resolution: LIT-098, LIT-099.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-497 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Ollama contributors. *ollama/docs/api.md at main · ollama/ollama · GitHub*. Publisher/platform: github.com. GitHub main/docs/api.md; undated moving document; query variants are one identity. Retrieved/checked 2026-10-19. Citation IDs: 22, 69.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The API document distinguishes tags, show, generation, chat and runtime inspection. It documents JSON schema format, JSON prompt guidance, model tags and thinking controls that can include levels. Its local tags response is not automatically the response shape of the cloud OpenAI-compatible inventory.

### Checks, version and read scope

API conventions, generation/JSON mode, chat and model information sections. Primary resolution: LIT-098, LIT-099.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-12 | Ollama cloud /v1/models and local /api/tags share the full file-metadata response listed in the report. | no | LIT-497, LIT-498. The report conflates OpenAI-compatible inventory with native local tags metadata. |
| GEM-CL-CAP-13 | Ollama show exposes capabilities, thinking controls, model_info, parameters and template origin. | yes | LIT-098. Current show contract confirms these fields; individual presence and meaning still matter. |
| GEM-CL-CAP-69 | Ollama thinking is universally a reversible boolean inferred from show. | partly | LIT-098, LIT-497, LIT-498. Some contracts expose boolean values; generation accepts levels too. Use the actual advertised choices, not a fixed toggle. |
| GEM-CL-CAP-75 | JSON syntax mode needs prompt guidance and client-side schema validation to meet a richer contract. | yes | LIT-497, LIT-092. Ollama documents whitespace risk without JSON instructions. Syntax alone is not schema enforcement. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is API conventions, generation/JSON mode, chat and model information sections. Primary resolution: LIT-098, LIT-099.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for ollama/docs/api.md at main · ollama/ollama · GitHub evidence within [[Provider capabilities]]. The API document distinguishes tags, show, generation, chat and runtime inspection.

### Ours vs theirs

Its local tags response is not automatically the response shape of the cloud OpenAI-compatible inventory. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Its local tags response is not automatically the response shape of the cloud OpenAI-compatible inventory.

Related source identities: [[openaindreasoningoutputs|LIT-092]], [[ollamandmodels|LIT-098]], [[ollamandcontext|LIT-099]], [[gem498-pi-ollama-cloud-packages-pi|LIT-498]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
