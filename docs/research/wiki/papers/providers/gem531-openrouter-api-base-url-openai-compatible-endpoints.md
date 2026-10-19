---
key: "gem531-openrouter-api-base-url-openai-compatible-endpoints"
aliases: ["LIT-531"]
lit_ids: ["LIT-531"]
status: "skimmed"
read: "Base URL, endpoint and catalog discussion. Primary resolution: LIT-107, LIT-108."
evidence_scope: "Base URL, endpoint and catalog discussion. Primary resolution: LIT-107, LIT-108.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# OpenRouter API Base URL & OpenAI-Compatible Endpoints

**Tom, byline as stated; BrowseWiz** | browsewiz.com | year not recorded

**Full citation:** Tom, byline as stated; BrowseWiz. *OpenRouter API Base URL & OpenAI-Compatible Endpoints*. Publisher/platform: browsewiz.com. Living technical blog; says endpoints checked September 2026. Retrieved/checked 2026-10-19. Citation IDs: 61.

No local open-access PDF recorded; this may be a document or software source. | https://browsewiz.com/blog/expand-your-ai-assistant-with-custom-ai-chat-models-your-openai-api-compatible-services-guide

Key: `gem531-openrouter-api-base-url-openai-compatible-endpoints` | Area: `providers` | Type: `document`

LIT IDs: LIT-531

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The guide documents OpenRouter's base URL and an OpenAI-compatible chat client. It is useful for integration context. The primary catalog guide is more precise about filtered discovery, caching and top-provider metadata. This blog cannot establish the report's entire real-time inventory claim.",
  "claims": "| GEM-CL-CAP-48 | OpenRouter exposes modalities and parameters through an unauthenticated models API. | partly | LIT-107, LIT-534, LIT-531, LIT-532. Unauthenticated retrieval succeeded. It returns an object containing data, not a bare JSON array. |\n| GEM-CL-CAP-49 | Unqualified /api/v1/models returns the entire all-modality catalog. | no | LIT-107, LIT-534. Default output is text only; other types need filters/all. Optional pagination must also be completed. |\n| GEM-CL-CAP-50 | OpenRouter catalog metadata is strictly real-time and uncached. | no | LIT-107. The primary guide explicitly says edge-cached. 'Live' must mean current retrieved broker evidence with a timestamp. |\n| GEM-CL-CAP-51 | Broker context/parameter metadata is generally a union or lowest-common denominator transferable to direct/local routes. | no | LIT-107, LIT-108, LIT-535. Primary schema names top-provider fields; strict parameter routing is optional. No generic transfer rule follows. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Base URL, endpoint and catalog discussion. Primary resolution: LIT-107, LIT-108.",
  "evidence_scope": "Base URL, endpoint and catalog discussion. Primary resolution: LIT-107, LIT-108.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-531 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Tom, byline as stated; BrowseWiz. *OpenRouter API Base URL & OpenAI-Compatible Endpoints*. Publisher/platform: browsewiz.com. Living technical blog; says endpoints checked September 2026. Retrieved/checked 2026-10-19. Citation IDs: 61.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The guide documents OpenRouter's base URL and an OpenAI-compatible chat client. It is useful for integration context. The primary catalog guide is more precise about filtered discovery, caching and top-provider metadata. This blog cannot establish the report's entire real-time inventory claim.

### Checks, version and read scope

Base URL, endpoint and catalog discussion. Primary resolution: LIT-107, LIT-108.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-48 | OpenRouter exposes modalities and parameters through an unauthenticated models API. | partly | LIT-107, LIT-534, LIT-531, LIT-532. Unauthenticated retrieval succeeded. It returns an object containing data, not a bare JSON array. |
| GEM-CL-CAP-49 | Unqualified /api/v1/models returns the entire all-modality catalog. | no | LIT-107, LIT-534. Default output is text only; other types need filters/all. Optional pagination must also be completed. |
| GEM-CL-CAP-50 | OpenRouter catalog metadata is strictly real-time and uncached. | no | LIT-107. The primary guide explicitly says edge-cached. 'Live' must mean current retrieved broker evidence with a timestamp. |
| GEM-CL-CAP-51 | Broker context/parameter metadata is generally a union or lowest-common denominator transferable to direct/local routes. | no | LIT-107, LIT-108, LIT-535. Primary schema names top-provider fields; strict parameter routing is optional. No generic transfer rule follows. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Base URL, endpoint and catalog discussion. Primary resolution: LIT-107, LIT-108.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for OpenRouter API Base URL & OpenAI-Compatible Endpoints evidence within [[Provider capabilities]]. The guide documents OpenRouter's base URL and an OpenAI-compatible chat client.

### Ours vs theirs

This blog cannot establish the report's entire real-time inventory claim. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? This blog cannot establish the report's entire real-time inventory claim.

Related source identities: [[openrouterndcatalogue|LIT-107]], [[openrouterndrouting|LIT-108]], [[gem532-for-ai-crawlers-text-only-openrouter|LIT-532]], [[gem534-multimodal-decisions-images-audio-and-video-in-the-openrouter-dec|LIT-534]], [[gem535-migrate-to-openrouter-in-one-prompt|LIT-535]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
