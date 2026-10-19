---
key: "gem530-bug-on-litellm-import-an-http-request-to-model-prices-and-context"
aliases: ["LIT-530"]
lit_ids: ["LIT-530"]
status: "skimmed"
read: "Issue body, reproduction and closure history. Primary resolution: LIT-104, LIT-525."
evidence_scope: "Issue body, reproduction and closure history. Primary resolution: LIT-104, LIT-525.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# [Bug]: on litellm import, an http request to model_prices_and_context_window.json is executed, even if cost is not used · Issue #10293 · BerriAI/litellm · GitHub

**nonZero, public issue author; dacox; jankrepl; LiteLLM contributors** | github.com | 2025

**Full citation:** nonZero, public issue author; dacox; jankrepl; LiteLLM contributors. *[Bug]: on litellm import, an http request to model_prices_and_context_window.json is executed, even if cost is not used · Issue #10293 · BerriAI/litellm · GitHub*. Publisher/platform: github.com. LiteLLM issue 10293, opened 2025-04-24; v1.67.2; closed stale 2025-10-20. Retrieved/checked 2026-10-19. Citation IDs: 60.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/BerriAI/litellm/issues/10293

Key: `gem530-bug-on-litellm-import-an-http-request-to-model-prices-and-context` | Area: `providers` | Type: `document`

LIT IDs: LIT-530

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The issue supplies a reproducible import-time HTTP fetch and a linked __init__.py line. Closure was automated, not proof the behavior disappeared. Current first-party sync and loader documentation independently confirm configured remote loading and local-only exceptions.",
  "claims": "| GEM-CL-CAP-46 | LiteLLM always synchronously fetches the remote map on import unless only one environment flag is set. | partly | LIT-530, LIT-525, LIT-104. Import/startup fetch is real. Current loader has local-only configuration and CLI exceptions, so 'always' is too broad. |",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Issue body, reproduction and closure history. Primary resolution: LIT-104, LIT-525.",
  "evidence_scope": "Issue body, reproduction and closure history. Primary resolution: LIT-104, LIT-525.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-530 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** nonZero, public issue author; dacox; jankrepl; LiteLLM contributors. *[Bug]: on litellm import, an http request to model_prices_and_context_window.json is executed, even if cost is not used · Issue #10293 · BerriAI/litellm · GitHub*. Publisher/platform: github.com. LiteLLM issue 10293, opened 2025-04-24; v1.67.2; closed stale 2025-10-20. Retrieved/checked 2026-10-19. Citation IDs: 60.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The issue supplies a reproducible import-time HTTP fetch and a linked __init__.py line. Closure was automated, not proof the behavior disappeared. Current first-party sync and loader documentation independently confirm configured remote loading and local-only exceptions.

### Checks, version and read scope

Issue body, reproduction and closure history. Primary resolution: LIT-104, LIT-525.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-46 | LiteLLM always synchronously fetches the remote map on import unless only one environment flag is set. | partly | LIT-530, LIT-525, LIT-104. Import/startup fetch is real. Current loader has local-only configuration and CLI exceptions, so 'always' is too broad. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Issue body, reproduction and closure history. Primary resolution: LIT-104, LIT-525.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for [Bug]: on litellm import, an http request to model_prices_and_context_window.json is executed, even if cost is not used · Issue #10293 · BerriAI/litellm · GitHub evidence within [[Provider capabilities]]. The issue supplies a reproducible import-time HTTP fetch and a linked __init__.py line.

### Ours vs theirs

Closure was automated, not proof the behavior disappeared. Current first-party sync and loader documentation independently confirm configured remote loading and local-only exceptions. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Closure was automated, not proof the behavior disappeared. Current first-party sync and loader documentation independently confirm configured remote loading and local-only exceptions.

Related source identities: [[litellmndloader|LIT-104]], [[gem525-auto-sync-new-models-day-0-launches-litellm|LIT-525]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
