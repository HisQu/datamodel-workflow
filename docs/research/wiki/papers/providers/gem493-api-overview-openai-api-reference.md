---
key: "gem493-api-overview-openai-api-reference"
aliases: ["LIT-493"]
lit_ids: ["LIT-493"]
status: "skimmed"
read: "Start here, authentication, scoping and request logging. Primary resolution: LIT-090, LIT-092."
evidence_scope: "Start here, authentication, scoping and request logging. Primary resolution: LIT-090, LIT-092.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# API Overview | OpenAI API Reference

**OpenAI** | developers.openai.com | year not recorded

**Full citation:** OpenAI. *API Overview | OpenAI API Reference*. Publisher/platform: developers.openai.com. Undated living API Reference, API Overview. Retrieved/checked 2026-10-19. Citation IDs: 18.

No local open-access PDF recorded; this may be a document or software source. | https://developers.openai.com/api/reference/overview

Key: `gem493-api-overview-openai-api-reference` | Area: `providers` | Type: `document`

LIT IDs: LIT-493

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The overview distinguishes Responses, Realtime and administration. It documents organization/project scoping and request IDs. This supports operation-scoped discovery and logs. It does not provide a complete capability catalog inside model-list responses or prove the report's exact inventory of endpoints is exhaustive.",
  "claims": "| GEM-CL-CAP-04 | Different OpenAI operations require different models and request shapes. | partly | LIT-493, LIT-551. The distinction is real. The report's old path list and all endpoint/model combinations were not verified. |\n| GEM-CL-CAP-05 | Responses supports built-in tools that cannot be inferred from models.list. | partly | LIT-491, LIT-493, LIT-551. Confirmed for the documented built-in suite. The report's unrestricted uniqueness phrasing is broader than the inspected evidence. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Start here, authentication, scoping and request logging. Primary resolution: LIT-090, LIT-092.",
  "evidence_scope": "Start here, authentication, scoping and request logging. Primary resolution: LIT-090, LIT-092.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-493 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** OpenAI. *API Overview | OpenAI API Reference*. Publisher/platform: developers.openai.com. Undated living API Reference, API Overview. Retrieved/checked 2026-10-19. Citation IDs: 18.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The overview distinguishes Responses, Realtime and administration. It documents organization/project scoping and request IDs. This supports operation-scoped discovery and logs. It does not provide a complete capability catalog inside model-list responses or prove the report's exact inventory of endpoints is exhaustive.

### Checks, version and read scope

Start here, authentication, scoping and request logging. Primary resolution: LIT-090, LIT-092.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-04 | Different OpenAI operations require different models and request shapes. | partly | LIT-493, LIT-551. The distinction is real. The report's old path list and all endpoint/model combinations were not verified. |
| GEM-CL-CAP-05 | Responses supports built-in tools that cannot be inferred from models.list. | partly | LIT-491, LIT-493, LIT-551. Confirmed for the documented built-in suite. The report's unrestricted uniqueness phrasing is broader than the inspected evidence. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Start here, authentication, scoping and request logging. Primary resolution: LIT-090, LIT-092.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for API Overview | OpenAI API Reference evidence within [[Provider capabilities]]. The overview distinguishes Responses, Realtime and administration.

### Ours vs theirs

It does not provide a complete capability catalog inside model-list responses or prove the report's exact inventory of endpoints is exhaustive. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not provide a complete capability catalog inside model-list responses or prove the report's exact inventory of endpoints is exhaustive.

Related source identities: [[openaindmodelinventory|LIT-090]], [[openaindreasoningoutputs|LIT-092]], [[gem491-openai-language-models-spice-ai-cloud-docs-spice-ai|LIT-491]], [[gem551-migrate-to-the-responses-api|LIT-551]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
