---
key: "gem588-respan-claude-caching-guide"
aliases: ["LIT-588"]
lit_ids: ["LIT-588"]
status: "skimmed"
read: "Pricing, TTL, invalidation and minimum-length sections."
evidence_scope: "Pricing, TTL, invalidation and minimum-length sections.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# Claude Prompt Caching: Pricing, 5-Min vs 1-Hour TTL (2026)

**Dylan Cable** | Respan, 2026-10-13. | 2026

**Full citation:** Dylan Cable. Claude Prompt Caching: Pricing, 5-Min vs 1-Hour TTL (2026). Respan, 2026-10-13.

No local open-access PDF recorded; this may be a document or software source. | https://www.respan.ai/articles/claude-prompt-caching

Key: `gem588-respan-claude-caching-guide` | Area: `runtime` | Type: `document`

LIT IDs: LIT-588

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-10-13",
  "identity_verified": true,
  "summary": "The guide explains prefix ordering, write premiums, refreshed TTLs and reuse economics. Its current Haiku 4.5 minimum is 4,096, unlike the audited report's 1,024. Official documentation controls the technical verdict.",
  "claims": "| GEM-CL-SESSION-22 | Five-minute hits refresh TTL from request start; 1.25x pays back after one reuse, 2x after two against uncached processing. | LIT-134/588; arithmetic conditional on the same prefix and eligible hits. | yes |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Pricing, TTL, invalidation and minimum-length sections.",
  "evidence_scope": "Pricing, TTL, invalidation and minimum-length sections.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-588 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Dylan Cable. Claude Prompt Caching: Pricing, 5-Min vs 1-Hour TTL (2026). Respan, 2026-10-13.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The guide explains prefix ordering, write premiums, refreshed TTLs and reuse economics. Its current Haiku 4.5 minimum is 4,096, unlike the audited report's 1,024. Official documentation controls the technical verdict.

### Checks, version and read scope

Pricing, TTL, invalidation and minimum-length sections.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-22 | Five-minute hits refresh TTL from request start; 1.25x pays back after one reuse, 2x after two against uncached processing. | LIT-134/588; arithmetic conditional on the same prefix and eligible hits. | yes |

### Numbers and setup limits

Its current Haiku 4.5 minimum is 4,096, unlike the audited report's 1,024.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Claude Prompt Caching: Pricing, 5-Min vs 1-Hour TTL (2026) evidence within [[Sessions caching and compaction]]. The guide explains prefix ordering, write premiums, refreshed TTLs and reuse economics.

### Ours vs theirs

Official documentation controls the technical verdict. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Official documentation controls the technical verdict.

Related source identities: [[anthropicndpromptcache|LIT-134]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
