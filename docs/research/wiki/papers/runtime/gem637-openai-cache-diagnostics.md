---
key: "gem637-openai-cache-diagnostics"
aliases: ["LIT-637"]
lit_ids: ["LIT-637"]
status: "skimmed"
read: "How it works; comparison_response_id example and result."
evidence_scope: "How it works; comparison_response_id example and result.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# Prompt cache diagnostics

**OpenAI** | Official API documentation | year not recorded

**Full citation:** OpenAI. Prompt cache diagnostics. Official API documentation. Undated living guide; retrieved 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://developers.openai.com/api/docs/guides/prompt-caching/diagnostics

Key: `gem637-openai-cache-diagnostics` | Area: `runtime` | Type: `document`

LIT IDs: LIT-637

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The guide documents Responses API diagnostics for supported GPT-5.6+ models, using a comparison response ID. Usage measures actual reuse. It is not a portable ACP or Chat Completions field on every route.",
  "claims": "| GEM-CL-SESSION-63 | Named diagnostics exist and identify every miss from TTL, routing or tool changes on all routes. | LIT-636/637 verify opt-in, API/model-scoped comparison; absent/pending results and non-divergence misses remain unknown. | partly |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "How it works; comparison_response_id example and result.",
  "evidence_scope": "How it works; comparison_response_id example and result.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-637 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** OpenAI. Prompt cache diagnostics. Official API documentation. Undated living guide; retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The guide documents Responses API diagnostics for supported GPT-5.6+ models, using a comparison response ID. Usage measures actual reuse. It is not a portable ACP or Chat Completions field on every route.

### Checks, version and read scope

How it works; comparison_response_id example and result.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-63 | Named diagnostics exist and identify every miss from TTL, routing or tool changes on all routes. | LIT-636/637 verify opt-in, API/model-scoped comparison; absent/pending results and non-divergence misses remain unknown. | partly |

### Numbers and setup limits

The guide documents Responses API diagnostics for supported GPT-5.6+ models, using a comparison response ID.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Prompt cache diagnostics evidence within [[Sessions caching and compaction]]. The guide documents Responses API diagnostics for supported GPT-5.6+ models, using a comparison response ID.

### Ours vs theirs

It is not a portable ACP or Chat Completions field on every route. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It is not a portable ACP or Chat Completions field on every route.

Related source identities: [[gem636-claude-cache-diagnostics|LIT-636]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
