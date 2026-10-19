---
key: "gem532-for-ai-crawlers-text-only-openrouter"
aliases: ["LIT-532"]
lit_ids: ["LIT-532"]
status: "skimmed"
read: "Website/model overview; API claims checked in dedicated guides. Primary resolution: LIT-107, LIT-534."
evidence_scope: "Website/model overview; API claims checked in dedicated guides. Primary resolution: LIT-107, LIT-534.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# For AI Crawlers (Text-Only) | OpenRouter

**OpenRouter** | openrouter.ai | year not recorded

**Full citation:** OpenRouter. *For AI Crawlers (Text-Only) | OpenRouter*. Publisher/platform: openrouter.ai. Undated living crawler-oriented website representation. Retrieved/checked 2026-10-19. Citation IDs: 62.

No local open-access PDF recorded; this may be a document or software source. | https://openrouter.ai/for-ai

Key: `gem532-for-ai-crawlers-text-only-openrouter` | Area: `providers` | Type: `document`

LIT IDs: LIT-532

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "This page exposes site/model descriptions for crawlers. It confirms that multiple modalities and model families exist on the broker. It is not the API schema or a guarantee that a default models call returns all those models. The Models and Decisions guides provide the relevant primary contracts.",
  "claims": "| GEM-CL-CAP-48 | OpenRouter exposes modalities and parameters through an unauthenticated models API. | partly | LIT-107, LIT-534, LIT-531, LIT-532. Unauthenticated retrieval succeeded. It returns an object containing data, not a bare JSON array. |\n| GEM-CL-CAP-49 | Unqualified /api/v1/models returns the entire all-modality catalog. | no | LIT-107, LIT-534. Default output is text only; other types need filters/all. Optional pagination must also be completed. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Website/model overview; API claims checked in dedicated guides. Primary resolution: LIT-107, LIT-534.",
  "evidence_scope": "Website/model overview; API claims checked in dedicated guides. Primary resolution: LIT-107, LIT-534.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-532 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** OpenRouter. *For AI Crawlers (Text-Only) | OpenRouter*. Publisher/platform: openrouter.ai. Undated living crawler-oriented website representation. Retrieved/checked 2026-10-19. Citation IDs: 62.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

This page exposes site/model descriptions for crawlers. It confirms that multiple modalities and model families exist on the broker. It is not the API schema or a guarantee that a default models call returns all those models. The Models and Decisions guides provide the relevant primary contracts.

### Checks, version and read scope

Website/model overview; API claims checked in dedicated guides. Primary resolution: LIT-107, LIT-534.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-48 | OpenRouter exposes modalities and parameters through an unauthenticated models API. | partly | LIT-107, LIT-534, LIT-531, LIT-532. Unauthenticated retrieval succeeded. It returns an object containing data, not a bare JSON array. |
| GEM-CL-CAP-49 | Unqualified /api/v1/models returns the entire all-modality catalog. | no | LIT-107, LIT-534. Default output is text only; other types need filters/all. Optional pagination must also be completed. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Website/model overview; API claims checked in dedicated guides. Primary resolution: LIT-107, LIT-534.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for For AI Crawlers (Text-Only) | OpenRouter evidence within [[Provider capabilities]]. This page exposes site/model descriptions for crawlers.

### Ours vs theirs

It is not the API schema or a guarantee that a default models call returns all those models. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It is not the API schema or a guarantee that a default models call returns all those models.

Related source identities: [[openrouterndcatalogue|LIT-107]], [[gem531-openrouter-api-base-url-openai-compatible-endpoints|LIT-531]], [[gem534-multimodal-decisions-images-audio-and-video-in-the-openrouter-dec|LIT-534]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
