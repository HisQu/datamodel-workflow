---
key: "gem636-claude-cache-diagnostics"
aliases: ["LIT-636"]
lit_ids: ["LIT-636"]
status: "skimmed"
read: "Opt-in request, response format, absence/pending semantics and streaming."
evidence_scope: "Opt-in request, response format, absence/pending semantics and streaming.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# Cache diagnostics

**Anthropic** | Claude Platform documentation | year not recorded

**Full citation:** Anthropic. Cache diagnostics. Claude Platform documentation. Undated living guide; retrieved 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://platform.claude.com/docs/en/build-with-claude/cache-diagnostics

Key: `gem636-claude-cache-diagnostics` | Area: `runtime` | Type: `document`

LIT IDs: LIT-636

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "Diagnostics compare requests when the caller supplies previous-message information. They may be absent or pending. A prefix-divergence result is not universal knowledge of provider eviction, routing or every TTL miss.",
  "claims": "| GEM-CL-SESSION-63 | Named diagnostics exist and identify every miss from TTL, routing or tool changes on all routes. | LIT-636/637 verify opt-in, API/model-scoped comparison; absent/pending results and non-divergence misses remain unknown. | partly |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Opt-in request, response format, absence/pending semantics and streaming.",
  "evidence_scope": "Opt-in request, response format, absence/pending semantics and streaming.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-636 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Anthropic. Cache diagnostics. Claude Platform documentation. Undated living guide; retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Diagnostics compare requests when the caller supplies previous-message information. They may be absent or pending. A prefix-divergence result is not universal knowledge of provider eviction, routing or every TTL miss.

### Checks, version and read scope

Opt-in request, response format, absence/pending semantics and streaming.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-63 | Named diagnostics exist and identify every miss from TTL, routing or tool changes on all routes. | LIT-636/637 verify opt-in, API/model-scoped comparison; absent/pending results and non-divergence misses remain unknown. | partly |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Opt-in request, response format, absence/pending semantics and streaming.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Cache diagnostics evidence within [[Sessions caching and compaction]]. Diagnostics compare requests when the caller supplies previous-message information.

### Ours vs theirs

A prefix-divergence result is not universal knowledge of provider eviction, routing or every TTL miss. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? A prefix-divergence result is not universal knowledge of provider eviction, routing or every TTL miss.

Related source identities: [[gem637-openai-cache-diagnostics|LIT-637]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
