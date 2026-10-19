---
key: "gem546-structured-outputs"
aliases: ["LIT-546"]
lit_ids: ["LIT-546"]
status: "skimmed"
read: "** Overview, response schema examples and supported JSON Schema features."
evidence_scope: "** Overview, response schema examples and supported JSON Schema features.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Structured outputs

**Google** | ai.google.dev | year not recorded

**Full citation:** Google. *Structured outputs*. Publisher/platform: ai.google.dev. Undated living Gemini documentation. Retrieved/checked 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://ai.google.dev/gemini-api/docs/structured-output

Key: `gem546-structured-outputs` | Area: `providers` | Type: `document`

LIT IDs: LIT-546

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The guide supports schema-directed structured output and SDK types. Its operation-specific configuration and supported schema features matter. The models resource is not the source for those request contracts, and a generic schema rewrite cannot assume full dialect equivalence.",
  "claims": "| GEM-CL-CAP-73 | Every listed provider's structured-output strategy is equivalent native constrained grammar. | partly | LIT-092, LIT-543, LIT-546, LIT-539, LIT-108, LIT-551. Documented native schema mechanisms exist; request shapes, schema subsets, routing and failure cases differ. |\n| GEM-CL-CAP-74 | A canonicalizer can inject additionalProperties:false or remove unsupported schema parts without changing the step contract. | no | LIT-092, LIT-543, LIT-546. These can change permitted outputs. Validate against the original schema and reject unsupported requirements or explicitly version the transformation. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "** Overview, response schema examples and supported JSON Schema features.",
  "evidence_scope": "** Overview, response schema examples and supported JSON Schema features.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-546 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Google. *Structured outputs*. Publisher/platform: ai.google.dev. Undated living Gemini documentation. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The guide supports schema-directed structured output and SDK types. Its operation-specific configuration and supported schema features matter. The models resource is not the source for those request contracts, and a generic schema rewrite cannot assume full dialect equivalence.

### Checks, version and read scope

** Overview, response schema examples and supported JSON Schema features.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-73 | Every listed provider's structured-output strategy is equivalent native constrained grammar. | partly | LIT-092, LIT-543, LIT-546, LIT-539, LIT-108, LIT-551. Documented native schema mechanisms exist; request shapes, schema subsets, routing and failure cases differ. |
| GEM-CL-CAP-74 | A canonicalizer can inject additionalProperties:false or remove unsupported schema parts without changing the step contract. | no | LIT-092, LIT-543, LIT-546. These can change permitted outputs. Validate against the original schema and reject unsupported requirements or explicitly version the transformation. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is ** Overview, response schema examples and supported JSON Schema features.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Structured outputs evidence within [[Provider capabilities]]. Its operation-specific configuration and supported schema features matter.

### Ours vs theirs

The models resource is not the source for those request contracts, and a generic schema rewrite cannot assume full dialect equivalence. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The models resource is not the source for those request contracts, and a generic schema rewrite cannot assume full dialect equivalence.

Related source identities: [[openaindreasoningoutputs|LIT-092]], [[openrouterndrouting|LIT-108]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]], [[gem543-structured-outputs|LIT-543]], [[gem551-migrate-to-the-responses-api|LIT-551]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
