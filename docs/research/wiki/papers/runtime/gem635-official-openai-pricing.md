---
key: "gem635-official-openai-pricing"
aliases: ["LIT-635"]
lit_ids: ["LIT-635"]
status: "skimmed"
read: "Text-token pricing tables, cache writes and older-model rows."
evidence_scope: "Text-token pricing tables, cache writes and older-model rows.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# Pricing

**OpenAI** | Official API documentation | year not recorded

**Full citation:** OpenAI. Pricing. Official API documentation. Undated living table; retrieved 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://developers.openai.com/api/docs/pricing

Key: `gem635-official-openai-pricing` | Area: `runtime` | Type: `document`

LIT IDs: LIT-635

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The table verifies dated GPT-6 input and cache rates with short/long context conditions. Earlier model discounts differ. The report's old-model blanket rule cannot replace per-model tariffs.",
  "claims": "| GEM-CL-SESSION-26 | GPT-6 Astra/Sol/Luna input/read figures apply as current listed tariffs. | LIT-635 matches short-context standard rates; long context and other billing modes differ. | yes |\n| GEM-CL-SESSION-27 | All pre-GPT-5.6 models have a flat 50% cached discount and one universal 1,024–2,048 minimum. | LIT-135/635 show model/settings-dependent minimums and varying older tariffs; LIT-621 is overbroad. | no |",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Text-token pricing tables, cache writes and older-model rows.",
  "evidence_scope": "Text-token pricing tables, cache writes and older-model rows.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-635 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** OpenAI. Pricing. Official API documentation. Undated living table; retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The table verifies dated GPT-6 input and cache rates with short/long context conditions. Earlier model discounts differ. The report's old-model blanket rule cannot replace per-model tariffs.

### Checks, version and read scope

Text-token pricing tables, cache writes and older-model rows.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-26 | GPT-6 Astra/Sol/Luna input/read figures apply as current listed tariffs. | LIT-635 matches short-context standard rates; long context and other billing modes differ. | yes |
| GEM-CL-SESSION-27 | All pre-GPT-5.6 models have a flat 50% cached discount and one universal 1,024–2,048 minimum. | LIT-135/635 show model/settings-dependent minimums and varying older tariffs; LIT-621 is overbroad. | no |

### Numbers and setup limits

The table verifies dated GPT-6 input and cache rates with short/long context conditions.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Pricing evidence within [[Sessions caching and compaction]]. The table verifies dated GPT-6 input and cache rates with short/long context conditions.

### Ours vs theirs

The report's old-model blanket rule cannot replace per-model tariffs. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The report's old-model blanket rule cannot replace per-model tariffs.

Related source identities: [[openaindpromptcache|LIT-135]], [[gem621-packet-ai-cache-savings-guide|LIT-621]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
