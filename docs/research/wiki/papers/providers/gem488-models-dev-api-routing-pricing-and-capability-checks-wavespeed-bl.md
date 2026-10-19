---
key: "gem488-models-dev-api-routing-pricing-and-capability-checks-wavespeed-bl"
aliases: ["LIT-488"]
lit_ids: ["LIT-488"]
status: "skimmed"
read: "Endpoint table, local type, identity, cost and verification sections. Primary resolution: LIT-101."
evidence_scope: "Endpoint table, local type, identity, cost and verification sections. Primary resolution: LIT-101.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Models.dev API: Routing, Pricing, and Capability Checks | WaveSpeed Blog

**Dora, byline as stated in article; WaveSpeed** | wavespeed.ai | 2026

**Full citation:** Dora, byline as stated in article; WaveSpeed. *Models.dev API: Routing, Pricing, and Capability Checks | WaveSpeed Blog*. Publisher/platform: wavespeed.ai. WaveSpeed Blog, 2026-06-30. Retrieved/checked 2026-10-19. Citation IDs: 10.

No local open-access PDF recorded; this may be a document or software source. | https://wavespeed.ai/blog/ai-api-pricing/models-dev-api-guide/

Key: `gem488-models-dev-api-routing-pricing-and-capability-checks-wavespeed-bl` | Area: `providers` | Type: `document`

LIT IDs: LIT-488

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-06-30",
  "identity_verified": true,
  "summary": "The author proposes a shortlist-oriented local model catalog. She distinguishes canonical and provider IDs, labels internal field names as her own, and warns that metadata cannot prove account access. The article's cost example uses a zero fallback despite its prose warning. Its advice does not justify ID stripping or registry authority over a deployment.",
  "claims": "| GEM-CL-CAP-39 | Models.dev separates canonical facts from provider overrides and provides api.json, models.json and catalog.json. | yes | LIT-101. README and live payloads verify endpoints and explicit base_model/canonical_model_id links. |\n| GEM-CL-CAP-40 | The report gives Models.dev's exact paths and field names. | partly | LIT-101, LIT-488. The blog labels camelCase names as its own internal type; native [limit].context/input/output and provider model paths differ. |\n| GEM-CL-CAP-41 | Models.dev is architecturally cleanest and LiteLLM uniquely largest. | not verifiable | LIT-488, LIT-526, LIT-527, LIT-103. No comparative coverage, accuracy, independence or architecture study establishes the superlatives. |\n| GEM-CL-CAP-52 | Unknown limits/prices must remain distinct from verified zero values. | yes | LIT-489, LIT-488, LIT-103. Supported as an evidence distinction. It does not imply every source implements it correctly. |\n| GEM-CL-CAP-54 | Five strict precedence layers are necessary and sufficient for durable capability resolution. | not verifiable | LIT-488, LIT-498, LIT-525. This is the report's architecture proposal. No cited contract or DMW validation establishes it. |\n| GEM-CL-CAP-56 | Stripping vendor prefixes, date suffixes and quantization tags safely resolves canonical model identity. | no | LIT-101, LIT-489, LIT-487. Primary evidence supplies explicit relationships or exact keys, not this lossy heuristic. Deployment/model revisions must remain distinct. |\n| GEM-CL-CAP-57 | Live provider fields must always override external data in exactly the proposed precedence order. | not verifiable | LIT-094, LIT-108, LIT-488. Scope-aware operational limits are useful. One universal precedence policy is not standardized or validated. |\n| GEM-CL-CAP-58 | Automatically probing unknowns or running optimistically with an assumption is the correct step gate. | not verifiable | LIT-488, LIT-498, LIT-518. Proposed policy, not demonstrated correctness. It differs from CAP-1/CAP-3 and P-15 E-6. |\n| GEM-CL-CAP-79 | The design guarantees self-healing operation for five years without code modifications. | not verifiable | LIT-488, LIT-525, LIT-516. Untested DMW prediction. New protocols, auth, shapes and semantics may need code changes. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Endpoint table, local type, identity, cost and verification sections. Primary resolution: LIT-101.",
  "evidence_scope": "Endpoint table, local type, identity, cost and verification sections. Primary resolution: LIT-101.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-488 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Dora, byline as stated in article; WaveSpeed. *Models.dev API: Routing, Pricing, and Capability Checks | WaveSpeed Blog*. Publisher/platform: wavespeed.ai. WaveSpeed Blog, 2026-06-30. Retrieved/checked 2026-10-19. Citation IDs: 10.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The author proposes a shortlist-oriented local model catalog. She distinguishes canonical and provider IDs, labels internal field names as her own, and warns that metadata cannot prove account access. The article's cost example uses a zero fallback despite its prose warning. Its advice does not justify ID stripping or registry authority over a deployment.

### Checks, version and read scope

Endpoint table, local type, identity, cost and verification sections. Primary resolution: LIT-101.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-39 | Models.dev separates canonical facts from provider overrides and provides api.json, models.json and catalog.json. | yes | LIT-101. README and live payloads verify endpoints and explicit base_model/canonical_model_id links. |
| GEM-CL-CAP-40 | The report gives Models.dev's exact paths and field names. | partly | LIT-101, LIT-488. The blog labels camelCase names as its own internal type; native [limit].context/input/output and provider model paths differ. |
| GEM-CL-CAP-41 | Models.dev is architecturally cleanest and LiteLLM uniquely largest. | not verifiable | LIT-488, LIT-526, LIT-527, LIT-103. No comparative coverage, accuracy, independence or architecture study establishes the superlatives. |
| GEM-CL-CAP-52 | Unknown limits/prices must remain distinct from verified zero values. | yes | LIT-489, LIT-488, LIT-103. Supported as an evidence distinction. It does not imply every source implements it correctly. |
| GEM-CL-CAP-54 | Five strict precedence layers are necessary and sufficient for durable capability resolution. | not verifiable | LIT-488, LIT-498, LIT-525. This is the report's architecture proposal. No cited contract or DMW validation establishes it. |
| GEM-CL-CAP-56 | Stripping vendor prefixes, date suffixes and quantization tags safely resolves canonical model identity. | no | LIT-101, LIT-489, LIT-487. Primary evidence supplies explicit relationships or exact keys, not this lossy heuristic. Deployment/model revisions must remain distinct. |
| GEM-CL-CAP-57 | Live provider fields must always override external data in exactly the proposed precedence order. | not verifiable | LIT-094, LIT-108, LIT-488. Scope-aware operational limits are useful. One universal precedence policy is not standardized or validated. |
| GEM-CL-CAP-58 | Automatically probing unknowns or running optimistically with an assumption is the correct step gate. | not verifiable | LIT-488, LIT-498, LIT-518. Proposed policy, not demonstrated correctness. It differs from CAP-1/CAP-3 and P-15 E-6. |
| GEM-CL-CAP-79 | The design guarantees self-healing operation for five years without code modifications. | not verifiable | LIT-488, LIT-525, LIT-516. Untested DMW prediction. New protocols, auth, shapes and semantics may need code changes. |

### Numbers and setup limits

The article's cost example uses a zero fallback despite its prose warning.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Models.dev API: Routing, Pricing, and Capability Checks | WaveSpeed Blog evidence within [[Provider capabilities]]. The author proposes a shortlist-oriented local model catalog.

### Ours vs theirs

The author proposes a shortlist-oriented local model catalog. She distinguishes canonical and provider IDs, labels internal field names as her own, and warns that metadata cannot prove account access. Its advice does not justify ID stripping or registry authority over a deployment. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The author proposes a shortlist-oriented local model catalog. She distinguishes canonical and provider IDs, labels internal field names as her own, and warns that metadata cannot prove account access. Its advice does not justify ID stripping or registry authority over a deployment.

Related source identities: [[anthropicndmodels|LIT-094]], [[modelsdevndrecords|LIT-101]], [[litellmndcostmap|LIT-103]], [[openrouterndrouting|LIT-108]], [[gem487-vllm-quirks-netclaw|LIT-487]], [[gem489-catalog-package-github-com-voocel-litellm-catalog-go-packages|LIT-489]], [[gem498-pi-ollama-cloud-packages-pi|LIT-498]], [[gem516-github-agentclientprotocol-agent-client-protocol-a-protocol-for-c|LIT-516]], [[gem518-acpruntime-package-github-com-saaskit-dev-acp-runtime-go-go-packa|LIT-518]], [[gem525-auto-sync-new-models-day-0-launches-litellm|LIT-525]], [[gem526-models-dev-makes-model-routing-feel-like-infrastructure|LIT-526]], [[gem527-how-model-use-has-changed-in-2025|LIT-527]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
