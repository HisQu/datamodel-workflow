---
key: "gem601-opencode-v2-api"
aliases: ["LIT-601"]
lit_ids: ["LIT-601"]
status: "skimmed"
read: "Server info, location.reload and emitted location.shutdown definitions."
evidence_scope: "Server info, location.reload and emitted location.shutdown definitions.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# API

**OpenCode contributors** | Official OpenCode v2 reference | year not recorded

**Full citation:** OpenCode contributors. API. Official OpenCode v2 reference. Undated living API documentation; retrieved 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://opencode.ai/v2/docs/api/

Key: `gem601-opencode-v2-api` | Area: `runtime` | Type: `document`

LIT IDs: LIT-601

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The reference documents HTTP operations and schema responses. Reload emits location.shutdown for client recovery. That event name is not the reload operation, and API existence does not validate the report's persistence policy.",
  "claims": "| GEM-CL-SESSION-15 | OpenCode HTTP v2 location.shutdown is the rebuild operation. | LIT-601 documents location.reload as the operation and location.shutdown as its emitted recovery event. | partly |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Server info, location.reload and emitted location.shutdown definitions.",
  "evidence_scope": "Server info, location.reload and emitted location.shutdown definitions.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-601 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** OpenCode contributors. API. Official OpenCode v2 reference. Undated living API documentation; retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The reference documents HTTP operations and schema responses. Reload emits location.shutdown for client recovery. That event name is not the reload operation, and API existence does not validate the report's persistence policy.

### Checks, version and read scope

Server info, location.reload and emitted location.shutdown definitions.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-15 | OpenCode HTTP v2 location.shutdown is the rebuild operation. | LIT-601 documents location.reload as the operation and location.shutdown as its emitted recovery event. | partly |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Server info, location.reload and emitted location.shutdown definitions.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for API evidence within [[Sessions caching and compaction]]. The reference documents HTTP operations and schema responses.

### Ours vs theirs

That event name is not the reload operation, and API existence does not validate the report's persistence policy. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? That event name is not the reload operation, and API existence does not validate the report's persistence policy.


[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
