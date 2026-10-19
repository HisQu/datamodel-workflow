---
key: "gem489-catalog-package-github-com-voocel-litellm-catalog-go-packages"
aliases: ["LIT-489"]
lit_ids: ["LIT-489"]
status: "skimmed"
read: "Overview, Catalog.Get, LoadFromReader, pricing types and validation. Primary resolution: LIT-103."
evidence_scope: "Overview, Catalog.Get, LoadFromReader, pricing types and validation. Primary resolution: LIT-103.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# catalog package - github.com/voocel/litellm/catalog - Go Packages

**voocel/litellm contributors; individual full names not established** | pkg.go.dev | 2026

**Full citation:** voocel/litellm contributors; individual full names not established. *catalog package - github.com/voocel/litellm/catalog - Go Packages*. Publisher/platform: pkg.go.dev. Go package documentation, displayed v1.9.6, published 2026-10-17; Apache-2.0. Retrieved/checked 2026-10-19. Citation IDs: 11.

No local open-access PDF recorded; this may be a document or software source. | https://pkg.go.dev/github.com/voocel/litellm/catalog

Key: `gem489-catalog-package-github-com-voocel-litellm-catalog-go-packages` | Area: `providers` | Type: `document`

LIT IDs: LIT-489

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-10-17",
  "identity_verified": true,
  "summary": "This Go package consumes LiteLLM data. It preserves exact vendor-prefixed names, separates absent prices from zero and supports tiered rates. Its atomic load retains the prior table on invalid models. It is not Berri AI's upstream schema authority or evidence of a uniquely largest registry.",
  "claims": "| GEM-CL-CAP-42 | LiteLLM's raw map contains broad feature, limit and price-meter data. | yes | LIT-103, LIT-489. sample_spec and parsed current data verify the breadth, not every row's completeness. |\n| GEM-CL-CAP-47 | Catalog keys and deployment aliases must be kept distinct. | yes | LIT-489, LIT-529. Exact key semantics verified. The report's later generic prefix stripping conflicts with this evidence. |\n| GEM-CL-CAP-52 | Unknown limits/prices must remain distinct from verified zero values. | yes | LIT-489, LIT-488, LIT-103. Supported as an evidence distinction. It does not imply every source implements it correctly. |\n| GEM-CL-CAP-56 | Stripping vendor prefixes, date suffixes and quantization tags safely resolves canonical model identity. | no | LIT-101, LIT-489, LIT-487. Primary evidence supplies explicit relationships or exact keys, not this lossy heuristic. Deployment/model revisions must remain distinct. |",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Overview, Catalog.Get, LoadFromReader, pricing types and validation. Primary resolution: LIT-103.",
  "evidence_scope": "Overview, Catalog.Get, LoadFromReader, pricing types and validation. Primary resolution: LIT-103.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-489 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** voocel/litellm contributors; individual full names not established. *catalog package - github.com/voocel/litellm/catalog - Go Packages*. Publisher/platform: pkg.go.dev. Go package documentation, displayed v1.9.6, published 2026-10-17; Apache-2.0. Retrieved/checked 2026-10-19. Citation IDs: 11.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

This Go package consumes LiteLLM data. It preserves exact vendor-prefixed names, separates absent prices from zero and supports tiered rates. Its atomic load retains the prior table on invalid models. It is not Berri AI's upstream schema authority or evidence of a uniquely largest registry.

### Checks, version and read scope

Overview, Catalog.Get, LoadFromReader, pricing types and validation. Primary resolution: LIT-103.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-42 | LiteLLM's raw map contains broad feature, limit and price-meter data. | yes | LIT-103, LIT-489. sample_spec and parsed current data verify the breadth, not every row's completeness. |
| GEM-CL-CAP-47 | Catalog keys and deployment aliases must be kept distinct. | yes | LIT-489, LIT-529. Exact key semantics verified. The report's later generic prefix stripping conflicts with this evidence. |
| GEM-CL-CAP-52 | Unknown limits/prices must remain distinct from verified zero values. | yes | LIT-489, LIT-488, LIT-103. Supported as an evidence distinction. It does not imply every source implements it correctly. |
| GEM-CL-CAP-56 | Stripping vendor prefixes, date suffixes and quantization tags safely resolves canonical model identity. | no | LIT-101, LIT-489, LIT-487. Primary evidence supplies explicit relationships or exact keys, not this lossy heuristic. Deployment/model revisions must remain distinct. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Overview, Catalog.Get, LoadFromReader, pricing types and validation. Primary resolution: LIT-103.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for catalog package - github.com/voocel/litellm/catalog - Go Packages evidence within [[Provider capabilities]]. This Go package consumes LiteLLM data.

### Ours vs theirs

It is not Berri AI's upstream schema authority or evidence of a uniquely largest registry. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It is not Berri AI's upstream schema authority or evidence of a uniquely largest registry.

Related source identities: [[modelsdevndrecords|LIT-101]], [[litellmndcostmap|LIT-103]], [[gem487-vllm-quirks-netclaw|LIT-487]], [[gem488-models-dev-api-routing-pricing-and-capability-checks-wavespeed-bl|LIT-488]], [[gem529-bug-realtime-preview-model-prices-and-context-window-json-for-azu|LIT-529]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
