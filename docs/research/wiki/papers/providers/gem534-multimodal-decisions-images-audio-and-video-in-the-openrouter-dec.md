---
key: "gem534-multimodal-decisions-images-audio-and-video-in-the-openrouter-dec"
aliases: ["LIT-534"]
lit_ids: ["LIT-534"]
status: "skimmed"
read: "Supported models, query examples, quickstart and media limits. Primary resolution: LIT-107."
evidence_scope: "Supported models, query examples, quickstart and media limits. Primary resolution: LIT-107.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Multimodal Decisions - Images, Audio, and Video in the OpenRouter Decisions API

**OpenRouter** | openrouter.ai | year not recorded

**Full citation:** OpenRouter. *Multimodal Decisions - Images, Audio, and Video in the OpenRouter Decisions API*. Publisher/platform: openrouter.ai. Undated living Multimodal Decisions guide; example uses /api/alpha/decisions. Retrieved/checked 2026-10-19. Citation IDs: 64.

No local open-access PDF recorded; this may be a document or software source. | https://openrouter.ai/docs/guides/community/multimodal-decisions

Key: `gem534-multimodal-decisions-images-audio-and-video-in-the-openrouter-dec` | Area: `providers` | Type: `document`

LIT IDs: LIT-534

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The guide documents decisions filtering, accepted input modalities and a distinct typed-decision operation. It supplies limits and media-shape caveats per model. It verifies decisions as a real broker surface. It does not imply those models accept ordinary chat completion or arbitrary JSON Schema output.",
  "claims": "| GEM-CL-CAP-48 | OpenRouter exposes modalities and parameters through an unauthenticated models API. | partly | LIT-107, LIT-534, LIT-531, LIT-532. Unauthenticated retrieval succeeded. It returns an object containing data, not a bare JSON array. |\n| GEM-CL-CAP-49 | Unqualified /api/v1/models returns the entire all-modality catalog. | no | LIT-107, LIT-534. Default output is text only; other types need filters/all. Optional pagination must also be completed. |\n| GEM-CL-CAP-73 | Every listed provider's structured-output strategy is equivalent native constrained grammar. | partly | LIT-092, LIT-543, LIT-546, LIT-539, LIT-108, LIT-551. Documented native schema mechanisms exist; request shapes, schema subsets, routing and failure cases differ. |",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Supported models, query examples, quickstart and media limits. Primary resolution: LIT-107.",
  "evidence_scope": "Supported models, query examples, quickstart and media limits. Primary resolution: LIT-107.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-534 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** OpenRouter. *Multimodal Decisions - Images, Audio, and Video in the OpenRouter Decisions API*. Publisher/platform: openrouter.ai. Undated living Multimodal Decisions guide; example uses /api/alpha/decisions. Retrieved/checked 2026-10-19. Citation IDs: 64.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The guide documents decisions filtering, accepted input modalities and a distinct typed-decision operation. It supplies limits and media-shape caveats per model. It verifies decisions as a real broker surface. It does not imply those models accept ordinary chat completion or arbitrary JSON Schema output.

### Checks, version and read scope

Supported models, query examples, quickstart and media limits. Primary resolution: LIT-107.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-48 | OpenRouter exposes modalities and parameters through an unauthenticated models API. | partly | LIT-107, LIT-534, LIT-531, LIT-532. Unauthenticated retrieval succeeded. It returns an object containing data, not a bare JSON array. |
| GEM-CL-CAP-49 | Unqualified /api/v1/models returns the entire all-modality catalog. | no | LIT-107, LIT-534. Default output is text only; other types need filters/all. Optional pagination must also be completed. |
| GEM-CL-CAP-73 | Every listed provider's structured-output strategy is equivalent native constrained grammar. | partly | LIT-092, LIT-543, LIT-546, LIT-539, LIT-108, LIT-551. Documented native schema mechanisms exist; request shapes, schema subsets, routing and failure cases differ. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Supported models, query examples, quickstart and media limits. Primary resolution: LIT-107.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Multimodal Decisions - Images, Audio, and Video in the OpenRouter Decisions API evidence within [[Provider capabilities]]. The guide documents decisions filtering, accepted input modalities and a distinct typed-decision operation.

### Ours vs theirs

It supplies limits and media-shape caveats per model. It does not imply those models accept ordinary chat completion or arbitrary JSON Schema output. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It supplies limits and media-shape caveats per model. It does not imply those models accept ordinary chat completion or arbitrary JSON Schema output.

Related source identities: [[openaindreasoningoutputs|LIT-092]], [[openrouterndcatalogue|LIT-107]], [[openrouterndrouting|LIT-108]], [[gem531-openrouter-api-base-url-openai-compatible-endpoints|LIT-531]], [[gem532-for-ai-crawlers-text-only-openrouter|LIT-532]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]], [[gem543-structured-outputs|LIT-543]], [[gem546-structured-outputs|LIT-546]], [[gem551-migrate-to-the-responses-api|LIT-551]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
