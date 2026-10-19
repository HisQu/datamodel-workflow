---
key: "gem625-google-cache-notebook"
aliases: ["LIT-625"]
lit_ids: ["LIT-625"]
status: "skimmed"
read: "Raw notebook markdown and cache lifecycle code; GitHub viewer alone was only a shell."
evidence_scope: "Raw notebook markdown and cache lifecycle code; GitHub viewer alone was only a shell.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# Intro to Context Caching with the Gemini API

**Eric Dong and Holt Skinner** | GoogleCloudPlatform/generative-ai, public notebook | year not recorded

**Full citation:** Eric Dong and Holt Skinner. Intro to Context Caching with the Gemini API. GoogleCloudPlatform/generative-ai, public notebook. Copyright 2024; moving main, exact revision date not established; retrieved 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/GoogleCloudPlatform/generative-ai/blob/main/gemini/context-caching/intro_context_caching.ipynb | https://raw.githubusercontent.com/GoogleCloudPlatform/generative-ai/main/gemini/context-caching/intro_context_caching.ipynb

Key: `gem625-google-cache-notebook` | Area: `runtime` | Type: `document`

LIT IDs: LIT-625

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The notebook demonstrates explicit create, use, expiration update and deletion. Its code is first-party example evidence. It does not establish a general cross-model KV-sharing guarantee or the report's economics.",
  "claims": "| GEM-CL-SESSION-29 | Gemini explicit caching uses manual resources with expiry and deletion; not supported for Argon/Interactions. | LIT-138/139/622–625; supported backend/model combinations remain required. | yes |\n| GEM-CL-SESSION-32 | An orphaned 1M cache costs $756 over a week because its default TTL has no upper ceiling. | 4.50*168=$756, but the default expires after 60 minutes (LIT-139/625). A week-long charge requires a deliberately longer or renewed resource lifetime. | partly |",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Raw notebook markdown and cache lifecycle code; GitHub viewer alone was only a shell.",
  "evidence_scope": "Raw notebook markdown and cache lifecycle code; GitHub viewer alone was only a shell.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-625 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Eric Dong and Holt Skinner. Intro to Context Caching with the Gemini API. GoogleCloudPlatform/generative-ai, public notebook. Copyright 2024; moving main, exact revision date not established; retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The notebook demonstrates explicit create, use, expiration update and deletion. Its code is first-party example evidence. It does not establish a general cross-model KV-sharing guarantee or the report's economics.

### Checks, version and read scope

Raw notebook markdown and cache lifecycle code; GitHub viewer alone was only a shell.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-29 | Gemini explicit caching uses manual resources with expiry and deletion; not supported for Argon/Interactions. | LIT-138/139/622–625; supported backend/model combinations remain required. | yes |
| GEM-CL-SESSION-32 | An orphaned 1M cache costs $756 over a week because its default TTL has no upper ceiling. | 4.50*168=$756, but the default expires after 60 minutes (LIT-139/625). A week-long charge requires a deliberately longer or renewed resource lifetime. | partly |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Raw notebook markdown and cache lifecycle code; GitHub viewer alone was only a shell.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Intro to Context Caching with the Gemini API evidence within [[Sessions caching and compaction]]. The notebook demonstrates explicit create, use, expiration update and deletion.

### Ours vs theirs

It does not establish a general cross-model KV-sharing guarantee or the report's economics. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not establish a general cross-model KV-sharing guarantee or the report's economics.

Related source identities: [[google2026developercache|LIT-138]], [[googlecloud2026cache|LIT-139]], [[gem622-gemini-4-argon-guide|LIT-622]], [[gem623-firebase-caching-guide|LIT-623]], [[gem624-historical-vertex-cache-tutorial|LIT-624]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
