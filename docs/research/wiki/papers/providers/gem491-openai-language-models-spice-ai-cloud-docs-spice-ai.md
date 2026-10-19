---
key: "gem491-openai-language-models-spice-ai-cloud-docs-spice-ai"
aliases: ["LIT-491"]
lit_ids: ["LIT-491"]
status: "skimmed"
read: "from, params and Responses configuration. Primary resolution: LIT-092, LIT-493."
evidence_scope: "from, params and Responses configuration. Primary resolution: LIT-092, LIT-493.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# OpenAI Language Models - Spice.ai Cloud Docs | Spice AI

**Spice AI** | spice.ai | year not recorded

**Full citation:** Spice AI. *OpenAI Language Models - Spice.ai Cloud Docs | Spice AI*. Publisher/platform: spice.ai. Undated living integration documentation. Retrieved/checked 2026-10-19. Citation IDs: 16.

No local open-access PDF recorded; this may be a document or software source. | https://spice.ai/docs/building-blocks/model-providers/openai

Key: `gem491-openai-language-models-spice-ai-cloud-docs-spice-ai` | Area: `providers` | Type: `document`

LIT IDs: LIT-491

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "Spice documents its own configuration prefix, model aliases and switch for Responses tools. It demonstrates integration choices and reasoning configuration. Its openai_reasoning_effort setting is an application parameter. It is not the same as the native wire shape on every OpenAI endpoint.",
  "claims": "| GEM-CL-CAP-04 | Different OpenAI operations require different models and request shapes. | partly | LIT-493, LIT-551. The distinction is real. The report's old path list and all endpoint/model combinations were not verified. |\n| GEM-CL-CAP-05 | Responses supports built-in tools that cannot be inferred from models.list. | partly | LIT-491, LIT-493, LIT-551. Confirmed for the documented built-in suite. The report's unrestricted uniqueness phrasing is broader than the inspected evidence. |\n| GEM-CL-CAP-66 | OpenAI Responses and Chat Completions both accept native reasoning_effort and response_format identically. | no | LIT-092, LIT-551, LIT-491, LIT-537. Responses uses reasoning.effort and text.format. Allowed levels and compatible tools vary by model/operation. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "from, params and Responses configuration. Primary resolution: LIT-092, LIT-493.",
  "evidence_scope": "from, params and Responses configuration. Primary resolution: LIT-092, LIT-493.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-491 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Spice AI. *OpenAI Language Models - Spice.ai Cloud Docs | Spice AI*. Publisher/platform: spice.ai. Undated living integration documentation. Retrieved/checked 2026-10-19. Citation IDs: 16.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Spice documents its own configuration prefix, model aliases and switch for Responses tools. It demonstrates integration choices and reasoning configuration. Its openai_reasoning_effort setting is an application parameter. It is not the same as the native wire shape on every OpenAI endpoint.

### Checks, version and read scope

from, params and Responses configuration. Primary resolution: LIT-092, LIT-493.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-04 | Different OpenAI operations require different models and request shapes. | partly | LIT-493, LIT-551. The distinction is real. The report's old path list and all endpoint/model combinations were not verified. |
| GEM-CL-CAP-05 | Responses supports built-in tools that cannot be inferred from models.list. | partly | LIT-491, LIT-493, LIT-551. Confirmed for the documented built-in suite. The report's unrestricted uniqueness phrasing is broader than the inspected evidence. |
| GEM-CL-CAP-66 | OpenAI Responses and Chat Completions both accept native reasoning_effort and response_format identically. | no | LIT-092, LIT-551, LIT-491, LIT-537. Responses uses reasoning.effort and text.format. Allowed levels and compatible tools vary by model/operation. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is from, params and Responses configuration. Primary resolution: LIT-092, LIT-493.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for OpenAI Language Models - Spice.ai Cloud Docs | Spice AI evidence within [[Provider capabilities]]. Spice documents its own configuration prefix, model aliases and switch for Responses tools. It demonstrates integration choices and reasoning configuration.

### Ours vs theirs

It is not the same as the native wire shape on every OpenAI endpoint. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It is not the same as the native wire shape on every OpenAI endpoint.

Related source identities: [[openaindreasoningoutputs|LIT-092]], [[gem493-api-overview-openai-api-reference|LIT-493]], [[gem537-scorecontent-ai-writer-wordpress-plugin-wordpress-org-deutsch|LIT-537]], [[gem551-migrate-to-the-responses-api|LIT-551]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
