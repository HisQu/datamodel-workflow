---
key: "gem593-t3-code-public-architecture-cluster"
aliases: ["LIT-593"]
lit_ids: ["LIT-593"]
status: "skimmed"
read: "README and AGENTS; pinned persistence module. Exact named Session Reaper implementation not located."
evidence_scope: "README and AGENTS; pinned persistence module. Exact named Session Reaper implementation not located.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "mixed_source_cluster"
tags: ["runtime"]
---
<!-- meta -->
# T3 Code README; AGENTS.md; Sqlite.ts

**T3 Code contributors** | Official pingdotgg/t3code repository | year not recorded

**Full citation:** T3 Code contributors. T3 Code README; AGENTS.md; Sqlite.ts. Official pingdotgg/t3code repository. Pinned files at 1451e7cb23034d29774338608368a15d8845df36, 2026-10-19; moving root also opened.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/pingdotgg/t3code | https://github.com/pingdotgg/t3code/blob/main/AGENTS.md | https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/AGENTS.md | https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/apps/server/src/persistence/Sqlite.ts

Key: `gem593-t3-code-public-architecture-cluster` | Area: `runtime` | Type: `mixed_source_cluster`

LIT IDs: LIT-593

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The repository establishes a multi-provider control surface, typed contracts, a Node server and SQLite persistence. It does not establish that worktrees are security sandboxes or that all provider state survives every failure.",
  "claims": "| GEM-CL-SESSION-09 | T3 is a typed multi-provider WebSocket/SQLite control plane on Node or Bun. | LIT-593 supports Node, contracts and persistence. Generic Bun-server compatibility was not verified. | partly |\n| GEM-CL-SESSION-11 | A separate session directory or Git worktree makes each T3 agent sandboxed. | LIT-593/604 establish organizational separation, not security isolation; LIT-595 video content unavailable. | no |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "README and AGENTS; pinned persistence module. Exact named Session Reaper implementation not located.",
  "evidence_scope": "README and AGENTS; pinned persistence module. Exact named Session Reaper implementation not located.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-593 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** T3 Code contributors. T3 Code README; AGENTS.md; Sqlite.ts. Official pingdotgg/t3code repository. Pinned files at 1451e7cb23034d29774338608368a15d8845df36, 2026-10-19; moving root also opened.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The repository establishes a multi-provider control surface, typed contracts, a Node server and SQLite persistence. It does not establish that worktrees are security sandboxes or that all provider state survives every failure.

### Checks, version and read scope

README and AGENTS; pinned persistence module. Exact named Session Reaper implementation not located.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-09 | T3 is a typed multi-provider WebSocket/SQLite control plane on Node or Bun. | LIT-593 supports Node, contracts and persistence. Generic Bun-server compatibility was not verified. | partly |
| GEM-CL-SESSION-11 | A separate session directory or Git worktree makes each T3 agent sandboxed. | LIT-593/604 establish organizational separation, not security isolation; LIT-595 video content unavailable. | no |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is README and AGENTS; pinned persistence module. Exact named Session Reaper implementation not located.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for T3 Code README; AGENTS.md; Sqlite.ts evidence within [[Sessions caching and compaction]]. The repository establishes a multi-provider control surface, typed contracts, a Node server and SQLite persistence.

### Ours vs theirs

It does not establish that worktrees are security sandboxes or that all provider state survives every failure. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not establish that worktrees are security sandboxes or that all provider state survives every failure.

Related source identities: [[gem595-t3-tutorial-video-limited-access|LIT-595]], [[gem604-t3-competitor-comparison|LIT-604]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
