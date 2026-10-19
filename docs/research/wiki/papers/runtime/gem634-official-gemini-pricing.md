---
key: "gem634-official-gemini-pricing"
aliases: ["LIT-634"]
lit_ids: ["LIT-634"]
status: "skimmed"
read: "Gemini 3.1 Pro Preview and 2.5 Pro standard paid tables."
evidence_scope: "Gemini 3.1 Pro Preview and 2.5 Pro standard paid tables.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# Gemini Developer API pricing

**Google** | Google AI for Developers | year not recorded

**Full citation:** Google. Gemini Developer API pricing. Google AI for Developers. Undated living table for this audit; retrieved 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://ai.google.dev/gemini-api/docs/pricing

Key: `gem634-official-gemini-pricing` | Area: `runtime` | Type: `document`

LIT IDs: LIT-634

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The table lists 3.1 Pro input, output including thinking, cache reads and hourly rent with context tiers. It verifies the repricing condition while contradicting the report's 0.25 read ratio for 3.1 Pro.",
  "claims": "| GEM-CL-SESSION-30 | A 0.25 read multiplier is a current 3.1 Pro explicit-cache tier. | LIT-634 lists 0.20/2.00 or 0.40/4.00: 0.10 in both tiers. Cloud LIT-139 assigns 75% discount to 2.0, not 3.1. | no |\n| GEM-CL-SESSION-31 | 3.1/2.5 Pro rent is $4.50/M-token-hour; 100K 3.1 prefix rent is $0.45/hour and savings $0.18/read. | LIT-634 verifies rates and arithmetic. 2.5 reads/hour ignores initial creation and compares against fully uncached traffic, not free implicit hits. | partly |\n| GEM-CL-SESSION-33 | 3.1 Pro over 200K input reprices the whole request at $4/M input and $18/M output including thinking. | LIT-634 standard paid tier verifies this dated condition; not a universal Gemini rule. | yes |\n| GEM-CL-SESSION-65 | The equation computes exact turn cost by adding output and thinking tokens plus cached/fresh categories. | LIT-634 output includes thinking; blindly adding reasoning can double-count. Normalize source semantics, pricing tiers and unknowns before estimating. | no |\n| GEM-CL-SESSION-69 | 120K on 1M models and 190K on Gemini are proven effective-context caps. | No DMW evaluation establishes those caps. LIT-634 verifies a tariff threshold, not an effective-context limit. | not verifiable |",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Gemini 3.1 Pro Preview and 2.5 Pro standard paid tables.",
  "evidence_scope": "Gemini 3.1 Pro Preview and 2.5 Pro standard paid tables.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-634 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Google. Gemini Developer API pricing. Google AI for Developers. Undated living table for this audit; retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The table lists 3.1 Pro input, output including thinking, cache reads and hourly rent with context tiers. It verifies the repricing condition while contradicting the report's 0.25 read ratio for 3.1 Pro.

### Checks, version and read scope

Gemini 3.1 Pro Preview and 2.5 Pro standard paid tables.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-30 | A 0.25 read multiplier is a current 3.1 Pro explicit-cache tier. | LIT-634 lists 0.20/2.00 or 0.40/4.00: 0.10 in both tiers. Cloud LIT-139 assigns 75% discount to 2.0, not 3.1. | no |
| GEM-CL-SESSION-31 | 3.1/2.5 Pro rent is $4.50/M-token-hour; 100K 3.1 prefix rent is $0.45/hour and savings $0.18/read. | LIT-634 verifies rates and arithmetic. 2.5 reads/hour ignores initial creation and compares against fully uncached traffic, not free implicit hits. | partly |
| GEM-CL-SESSION-33 | 3.1 Pro over 200K input reprices the whole request at $4/M input and $18/M output including thinking. | LIT-634 standard paid tier verifies this dated condition; not a universal Gemini rule. | yes |
| GEM-CL-SESSION-65 | The equation computes exact turn cost by adding output and thinking tokens plus cached/fresh categories. | LIT-634 output includes thinking; blindly adding reasoning can double-count. Normalize source semantics, pricing tiers and unknowns before estimating. | no |
| GEM-CL-SESSION-69 | 120K on 1M models and 190K on Gemini are proven effective-context caps. | No DMW evaluation establishes those caps. LIT-634 verifies a tariff threshold, not an effective-context limit. | not verifiable |

### Numbers and setup limits

The table lists 3.1 Pro input, output including thinking, cache reads and hourly rent with context tiers. It verifies the repricing condition while contradicting the report's 0.25 read ratio for 3.1 Pro.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Gemini Developer API pricing evidence within [[Sessions caching and compaction]]. The table lists 3.1 Pro input, output including thinking, cache reads and hourly rent with context tiers.

### Ours vs theirs

It verifies the repricing condition while contradicting the report's 0.25 read ratio for 3.1 Pro. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It verifies the repricing condition while contradicting the report's 0.25 read ratio for 3.1 Pro.

Related source identities: [[googlecloud2026cache|LIT-139]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
