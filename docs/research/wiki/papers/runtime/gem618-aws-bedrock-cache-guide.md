---
key: "gem618-aws-bedrock-cache-guide"
aliases: ["LIT-618"]
lit_ids: ["LIT-618"]
status: "skimmed"
read: "TTL description and October editor update."
evidence_scope: "TTL description and October editor update.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# Optimizing cost and latency with Amazon Bedrock prompt caching for Anthropic models

**Daniel Abib** | AWS Machine Learning Blog, 2026-09-15 | 2026

**Full citation:** Daniel Abib. Optimizing cost and latency with Amazon Bedrock prompt caching for Anthropic models. AWS Machine Learning Blog, 2026-09-15; updated 2026-10-09. Author identified in the article's biography.

No local open-access PDF recorded; this may be a document or software source. | https://aws.amazon.com/blogs/machine-learning/optimizing-cost-and-latency-with-amazon-bedrock-prompt-caching/

Key: `gem618-aws-bedrock-cache-guide` | Area: `runtime` | Type: `document`

LIT IDs: LIT-618

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "AWS documents five-minute caching and selected one-hour support, including newer Claude models. It does not establish a 30-minute Claude cache tier. That claim confuses model families.",
  "claims": "| GEM-CL-SESSION-24 | Anthropic on Bedrock has a 30-minute TTL; batch discounts can stack with caching. | LIT-618/619 put the cited 30-minute discussion on GPT-5.6. Batch stacking is separately supported by LIT-134; the Claude TTL attribution fails. | partly |",
  "support": "no",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "TTL description and October editor update.",
  "evidence_scope": "TTL description and October editor update.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-618 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Daniel Abib. Optimizing cost and latency with Amazon Bedrock prompt caching for Anthropic models. AWS Machine Learning Blog, 2026-09-15; updated 2026-10-09. Author identified in the article's biography.

**Source identity:** verified. **This report’s source-bundle support:** no.

### English source summary

AWS documents five-minute caching and selected one-hour support, including newer Claude models. It does not establish a 30-minute Claude cache tier. That claim confuses model families.

### Checks, version and read scope

TTL description and October editor update.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-24 | Anthropic on Bedrock has a 30-minute TTL; batch discounts can stack with caching. | LIT-618/619 put the cited 30-minute discussion on GPT-5.6. Batch stacking is separately supported by LIT-134; the Claude TTL attribution fails. | partly |

### Numbers and setup limits

It does not establish a 30-minute Claude cache tier.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Optimizing cost and latency with Amazon Bedrock prompt caching for Anthropic models evidence within [[Sessions caching and compaction]]. AWS documents five-minute caching and selected one-hour support, including newer Claude models.

### Ours vs theirs

It does not establish a 30-minute Claude cache tier. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not establish a 30-minute Claude cache tier.

Related source identities: [[anthropicndpromptcache|LIT-134]], [[gem619-tensormesh-cache-pricing-guide|LIT-619]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
