---
key: "gem496-environment-variables-holmesgpt-documentation"
aliases: ["LIT-496"]
lit_ids: ["LIT-496"]
status: "skimmed"
read: "TOOL_SCHEMA_NO_PARAM_OBJECT_IF_NO_PARAMS and model-cost-map mirror sections. Primary resolution: LIT-544."
evidence_scope: "TOOL_SCHEMA_NO_PARAM_OBJECT_IF_NO_PARAMS and model-cost-map mirror sections. Primary resolution: LIT-544.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Environment Variables - HolmesGPT Documentation

**HolmesGPT contributors / Robusta** | holmesgpt.dev | year not recorded

**Full citation:** HolmesGPT contributors / Robusta. *Environment Variables - HolmesGPT Documentation*. Publisher/platform: holmesgpt.dev. HolmesGPT documentation path 0.40.0; undated living page. Retrieved/checked 2026-10-19. Citation IDs: 21.

No local open-access PDF recorded; this may be a document or software source. | https://holmesgpt.dev/0.40.0/reference/environment-variables/

Key: `gem496-environment-variables-holmesgpt-documentation` | Area: `providers` | Type: `document`

LIT IDs: LIT-496

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The page documents its empty-parameter workaround and regional LiteLLM mirrors. It says mirrors cache a last-known-good copy on upstream failure. This verifies the maintainer's documented behavior. It does not establish universal Gemini rejection across versions, and no mirror outage or regional failover was tested.",
  "claims": "| GEM-CL-CAP-11 | Empty parameter objects must always be removed for every Gemini model and route. | partly | LIT-496, LIT-544. HolmesGPT documents that workaround. Universal current rejection was not established; normalize only against a tested versioned contract. |\n| GEM-CL-CAP-44 | Robusta documents regional cached map mirrors with last-known-good fallback. | yes | LIT-496. Documentation read; US endpoint fetched successfully. Regional outage/failover behavior was not independently exercised. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "TOOL_SCHEMA_NO_PARAM_OBJECT_IF_NO_PARAMS and model-cost-map mirror sections. Primary resolution: LIT-544.",
  "evidence_scope": "TOOL_SCHEMA_NO_PARAM_OBJECT_IF_NO_PARAMS and model-cost-map mirror sections. Primary resolution: LIT-544.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-496 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** HolmesGPT contributors / Robusta. *Environment Variables - HolmesGPT Documentation*. Publisher/platform: holmesgpt.dev. HolmesGPT documentation path 0.40.0; undated living page. Retrieved/checked 2026-10-19. Citation IDs: 21.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The page documents its empty-parameter workaround and regional LiteLLM mirrors. It says mirrors cache a last-known-good copy on upstream failure. This verifies the maintainer's documented behavior. It does not establish universal Gemini rejection across versions, and no mirror outage or regional failover was tested.

### Checks, version and read scope

TOOL_SCHEMA_NO_PARAM_OBJECT_IF_NO_PARAMS and model-cost-map mirror sections. Primary resolution: LIT-544.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-11 | Empty parameter objects must always be removed for every Gemini model and route. | partly | LIT-496, LIT-544. HolmesGPT documents that workaround. Universal current rejection was not established; normalize only against a tested versioned contract. |
| GEM-CL-CAP-44 | Robusta documents regional cached map mirrors with last-known-good fallback. | yes | LIT-496. Documentation read; US endpoint fetched successfully. Regional outage/failover behavior was not independently exercised. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is TOOL_SCHEMA_NO_PARAM_OBJECT_IF_NO_PARAMS and model-cost-map mirror sections. Primary resolution: LIT-544.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Environment Variables - HolmesGPT Documentation evidence within [[Provider capabilities]]. It does not establish universal Gemini rejection across versions, and no mirror outage or regional failover was tested.

### Ours vs theirs

It does not establish universal Gemini rejection across versions, and no mirror outage or regional failover was tested. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not establish universal Gemini rejection across versions, and no mirror outage or regional failover was tested.

Related source identities: [[gem544-gemini-function-and-generation-contracts|LIT-544]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
