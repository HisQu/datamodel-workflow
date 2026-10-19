---
key: "gem551-migrate-to-the-responses-api"
aliases: ["LIT-551"]
lit_ids: ["LIT-551"]
status: "skimmed"
read: "** Responses benefits and API-shape differences."
evidence_scope: "** Responses benefits and API-shape differences.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Migrate to the Responses API

**OpenAI** | developers.openai.com | year not recorded

**Full citation:** OpenAI. *Migrate to the Responses API*. Publisher/platform: developers.openai.com. Undated living API documentation. Retrieved/checked 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://developers.openai.com/api/docs/guides/migrate-to-responses

Key: `gem551-migrate-to-the-responses-api` | Area: `providers` | Type: `document`

LIT IDs: LIT-551

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The guide distinguishes Responses from Chat Completions and documents built-in tools. It states that Responses structured output uses text.format rather than response_format and explains function-call shape differences. Current tool/reasoning combinations also have model-specific compatibility rules. This directly corrects the report's shared-wire-parameter normalization.",
  "claims": "| GEM-CL-CAP-04 | Different OpenAI operations require different models and request shapes. | partly | LIT-493, LIT-551. The distinction is real. The report's old path list and all endpoint/model combinations were not verified. |\n| GEM-CL-CAP-05 | Responses supports built-in tools that cannot be inferred from models.list. | partly | LIT-491, LIT-493, LIT-551. Confirmed for the documented built-in suite. The report's unrestricted uniqueness phrasing is broader than the inspected evidence. |\n| GEM-CL-CAP-66 | OpenAI Responses and Chat Completions both accept native reasoning_effort and response_format identically. | no | LIT-092, LIT-551, LIT-491, LIT-537. Responses uses reasoning.effort and text.format. Allowed levels and compatible tools vary by model/operation. |\n| GEM-CL-CAP-73 | Every listed provider's structured-output strategy is equivalent native constrained grammar. | partly | LIT-092, LIT-543, LIT-546, LIT-539, LIT-108, LIT-551. Documented native schema mechanisms exist; request shapes, schema subsets, routing and failure cases differ. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "** Responses benefits and API-shape differences.",
  "evidence_scope": "** Responses benefits and API-shape differences.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-551 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** OpenAI. *Migrate to the Responses API*. Publisher/platform: developers.openai.com. Undated living API documentation. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The guide distinguishes Responses from Chat Completions and documents built-in tools. It states that Responses structured output uses text.format rather than response_format and explains function-call shape differences. Current tool/reasoning combinations also have model-specific compatibility rules. This directly corrects the report's shared-wire-parameter normalization.

### Checks, version and read scope

** Responses benefits and API-shape differences.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-04 | Different OpenAI operations require different models and request shapes. | partly | LIT-493, LIT-551. The distinction is real. The report's old path list and all endpoint/model combinations were not verified. |
| GEM-CL-CAP-05 | Responses supports built-in tools that cannot be inferred from models.list. | partly | LIT-491, LIT-493, LIT-551. Confirmed for the documented built-in suite. The report's unrestricted uniqueness phrasing is broader than the inspected evidence. |
| GEM-CL-CAP-66 | OpenAI Responses and Chat Completions both accept native reasoning_effort and response_format identically. | no | LIT-092, LIT-551, LIT-491, LIT-537. Responses uses reasoning.effort and text.format. Allowed levels and compatible tools vary by model/operation. |
| GEM-CL-CAP-73 | Every listed provider's structured-output strategy is equivalent native constrained grammar. | partly | LIT-092, LIT-543, LIT-546, LIT-539, LIT-108, LIT-551. Documented native schema mechanisms exist; request shapes, schema subsets, routing and failure cases differ. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is ** Responses benefits and API-shape differences.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Migrate to the Responses API evidence within [[Provider capabilities]]. The guide distinguishes Responses from Chat Completions and documents built-in tools.

### Ours vs theirs

It states that Responses structured output uses text.format rather than response_format and explains function-call shape differences. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It states that Responses structured output uses text.format rather than response_format and explains function-call shape differences.

Related source identities: [[openaindreasoningoutputs|LIT-092]], [[openrouterndrouting|LIT-108]], [[gem491-openai-language-models-spice-ai-cloud-docs-spice-ai|LIT-491]], [[gem493-api-overview-openai-api-reference|LIT-493]], [[gem537-scorecontent-ai-writer-wordpress-plugin-wordpress-org-deutsch|LIT-537]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]], [[gem543-structured-outputs|LIT-543]], [[gem546-structured-outputs|LIT-546]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
