---
key: "gem631-requesty-gateway-measurements"
aliases: ["LIT-631"]
lit_ids: ["LIT-631"]
status: "skimmed"
read: "Data table, metric denominator and caveats."
evidence_scope: "Data table, metric denominator and caveats.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# Prompt-cache hit rate per provider, April 2026

**Requesty** | Requesty Data, updated 2026-05-09. | 2026

**Full citation:** Requesty. Prompt-cache hit rate per provider, April 2026. Requesty Data, updated 2026-05-09.

No local open-access PDF recorded; this may be a document or software source. | https://www.requesty.ai/data/cache-hit-rate-by-provider-april-2026

Key: `gem631-requesty-gateway-measurements` | Area: `runtime` | Type: `document`

LIT IDs: LIT-631

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-05-09",
  "identity_verified": true,
  "summary": "This primary gateway dataset reports token-weighted route aggregates. Its table gives 77.50% and 23.50%, while prose rounds inconsistently. It suggests configuration differences, not an experiment proving direct routing causes the gap.",
  "claims": "| GEM-CL-SESSION-35 | Requesty's 77% versus 24% proves direct Anthropic routing is over three times as cache-efficient. | LIT-631 table is 77.50%/23.50%, with inconsistent rounding in prose. It is observational gateway traffic, not controlled causal evidence. | partly |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Data table, metric denominator and caveats.",
  "evidence_scope": "Data table, metric denominator and caveats.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-631 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Requesty. Prompt-cache hit rate per provider, April 2026. Requesty Data, updated 2026-05-09.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

This primary gateway dataset reports token-weighted route aggregates. Its table gives 77.50% and 23.50%, while prose rounds inconsistently. It suggests configuration differences, not an experiment proving direct routing causes the gap.

### Checks, version and read scope

Data table, metric denominator and caveats.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-35 | Requesty's 77% versus 24% proves direct Anthropic routing is over three times as cache-efficient. | LIT-631 table is 77.50%/23.50%, with inconsistent rounding in prose. It is observational gateway traffic, not controlled causal evidence. | partly |

### Numbers and setup limits

This primary gateway dataset reports token-weighted route aggregates. Its table gives 77.50% and 23.50%, while prose rounds inconsistently.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Prompt-cache hit rate per provider, April 2026 evidence within [[Sessions caching and compaction]]. It suggests configuration differences, not an experiment proving direct routing causes the gap.

### Ours vs theirs

It suggests configuration differences, not an experiment proving direct routing causes the gap. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It suggests configuration differences, not an experiment proving direct routing causes the gap.


[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
