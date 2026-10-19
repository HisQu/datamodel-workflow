---
key: "gem633-official-claude-pricing"
aliases: ["LIT-633"]
lit_ids: ["LIT-633"]
status: "skimmed"
read: "Model input/output/cache columns and Haiku 5.5 context tiers."
evidence_scope: "Model input/output/cache columns and Haiku 5.5 context tiers.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# Pricing

**Anthropic** | Claude Platform documentation | year not recorded

**Full citation:** Anthropic. Pricing. Claude Platform documentation. Undated living table; retrieved 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://platform.claude.com/docs/en/about-claude/pricing

Key: `gem633-official-claude-pricing` | Area: `runtime` | Type: `document`

LIT IDs: LIT-633

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The table verifies the named current and older Claude tariffs and Haiku's context-conditioned tier. These values describe a dated billing surface. They should be observed or configured route facts, not compiled model constants.",
  "claims": "| GEM-CL-SESSION-20 | Current Fable/Opus/Sonnet base/read tariffs and 1.25x/2x Anthropic write multipliers match the table. | LIT-633 and 134 verify the dated model-specific rates, not permanent constants. | yes |\n| GEM-CL-SESSION-34 | 150K warm Opus 5.5 input costs $0.030 versus $0.075 fresh Haiku 5.5 long-context input. | LIT-633; conditional input-only arithmetic. New suffix, output, tier and later turns are excluded. | yes |\n| GEM-CL-SESSION-72 | The uncached 30-turn $9.44 baseline follows the stated token and Sonnet 4.6 assumptions. | Independent reconstruction below gives $9.4365 under an explicit current-user/prior-tool convention; LIT-633 verifies rates. | yes |",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Model input/output/cache columns and Haiku 5.5 context tiers.",
  "evidence_scope": "Model input/output/cache columns and Haiku 5.5 context tiers.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-633 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Anthropic. Pricing. Claude Platform documentation. Undated living table; retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The table verifies the named current and older Claude tariffs and Haiku's context-conditioned tier. These values describe a dated billing surface. They should be observed or configured route facts, not compiled model constants.

### Checks, version and read scope

Model input/output/cache columns and Haiku 5.5 context tiers.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-20 | Current Fable/Opus/Sonnet base/read tariffs and 1.25x/2x Anthropic write multipliers match the table. | LIT-633 and 134 verify the dated model-specific rates, not permanent constants. | yes |
| GEM-CL-SESSION-34 | 150K warm Opus 5.5 input costs $0.030 versus $0.075 fresh Haiku 5.5 long-context input. | LIT-633; conditional input-only arithmetic. New suffix, output, tier and later turns are excluded. | yes |
| GEM-CL-SESSION-72 | The uncached 30-turn $9.44 baseline follows the stated token and Sonnet 4.6 assumptions. | Independent reconstruction below gives $9.4365 under an explicit current-user/prior-tool convention; LIT-633 verifies rates. | yes |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Model input/output/cache columns and Haiku 5.5 context tiers.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Pricing evidence within [[Sessions caching and compaction]]. The table verifies the named current and older Claude tariffs and Haiku's context-conditioned tier.

### Ours vs theirs

They should be observed or configured route facts, not compiled model constants. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? They should be observed or configured route facts, not compiled model constants.


[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
