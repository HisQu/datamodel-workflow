---
key: "gem529-bug-realtime-preview-model-prices-and-context-window-json-for-azu"
aliases: ["LIT-529"]
lit_ids: ["LIT-529"]
status: "skimmed"
read: "Issue environment, non-blocking trace and deployment-name discussion. Primary resolution: LIT-105."
evidence_scope: "Issue environment, non-blocking trace and deployment-name discussion. Primary resolution: LIT-105.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# [Bug]: realtime-preview model_prices_and_context_window.json for Azure not working · Issue #9814 · BerriAI/litellm · GitHub

**marty-sullivan, public issue author; LiteLLM contributors** | github.com | 2025

**Full citation:** marty-sullivan, public issue author; LiteLLM contributors. *[Bug]: realtime-preview model_prices_and_context_window.json for Azure not working · Issue #9814 · BerriAI/litellm · GitHub*. Publisher/platform: github.com. LiteLLM issue 9814, opened 2025-04-08; v1.65.4; closed as not planned. Retrieved/checked 2026-10-19. Citation IDs: 59.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/BerriAI/litellm/issues/9814

Key: `gem529-bug-realtime-preview-model-prices-and-context-window-json-for-azu` | Area: `providers` | Type: `document`

LIT IDs: LIT-529

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2025-04-08",
  "identity_verified": true,
  "summary": "The issue concerns Azure realtime pricing lookup and deployment naming. Its trace labels the cost error non-blocking. It predates the January 2026 malformed-map incident and cannot corroborate that incident's cause or global effects. It does support keeping catalog keys separate from deployment aliases.",
  "claims": "| GEM-CL-CAP-45 | Commit 562f0a0 caused a global inference/routing outage. | no | LIT-105, LIT-529. The first-party incident explicitly says no LLM calls were blocked. Newer-model cost tracking was affected. |\n| GEM-CL-CAP-47 | Catalog keys and deployment aliases must be kept distinct. | yes | LIT-489, LIT-529. Exact key semantics verified. The report's later generic prefix stripping conflicts with this evidence. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Issue environment, non-blocking trace and deployment-name discussion. Primary resolution: LIT-105.",
  "evidence_scope": "Issue environment, non-blocking trace and deployment-name discussion. Primary resolution: LIT-105.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-529 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** marty-sullivan, public issue author; LiteLLM contributors. *[Bug]: realtime-preview model_prices_and_context_window.json for Azure not working · Issue #9814 · BerriAI/litellm · GitHub*. Publisher/platform: github.com. LiteLLM issue 9814, opened 2025-04-08; v1.65.4; closed as not planned. Retrieved/checked 2026-10-19. Citation IDs: 59.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The issue concerns Azure realtime pricing lookup and deployment naming. Its trace labels the cost error non-blocking. It predates the January 2026 malformed-map incident and cannot corroborate that incident's cause or global effects. It does support keeping catalog keys separate from deployment aliases.

### Checks, version and read scope

Issue environment, non-blocking trace and deployment-name discussion. Primary resolution: LIT-105.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-45 | Commit 562f0a0 caused a global inference/routing outage. | no | LIT-105, LIT-529. The first-party incident explicitly says no LLM calls were blocked. Newer-model cost tracking was affected. |
| GEM-CL-CAP-47 | Catalog keys and deployment aliases must be kept distinct. | yes | LIT-489, LIT-529. Exact key semantics verified. The report's later generic prefix stripping conflicts with this evidence. |

### Numbers and setup limits

Its trace labels the cost error non-blocking. It predates the January 2026 malformed-map incident and cannot corroborate that incident's cause or global effects.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for [Bug]: realtime-preview model_prices_and_context_window.json for Azure not working · Issue #9814 · BerriAI/litellm · GitHub evidence within [[Provider capabilities]]. The issue concerns Azure realtime pricing lookup and deployment naming.

### Ours vs theirs

It predates the January 2026 malformed-map incident and cannot corroborate that incident's cause or global effects. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It predates the January 2026 malformed-map incident and cannot corroborate that incident's cause or global effects.

Related source identities: [[jaffer2026costincident|LIT-105]], [[gem489-catalog-package-github-com-voocel-litellm-catalog-go-packages|LIT-489]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
