---
key: "gem596-claude-code-checkpointing"
aliases: ["LIT-596"]
lit_ids: ["LIT-596"]
status: "skimmed"
read: "Automatic tracking; rewind actions; Bash, subagent and external-edit limitations."
evidence_scope: "Automatic tracking; rewind actions; Bash, subagent and external-edit limitations.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# Checkpointing

**Anthropic** | Claude Code documentation | year not recorded

**Full citation:** Anthropic. Checkpointing. Claude Code documentation. Undated living document; retrieved 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://code.claude.com/docs/en/checkpointing

Key: `gem596-claude-code-checkpointing` | Area: `runtime` | Type: `document`

LIT IDs: LIT-596

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The guide documents 100 recent checkpoint snapshots and roughly 30-day retention. It explains rewind and selective summaries. Coverage follows files edited in the session, not Git tracked status. Some subagent and shell changes are outside coverage.",
  "claims": "| GEM-CL-SESSION-17 | Claude has project/worktree-local transcripts, resume/rewind, 100 checkpoint snapshots and roughly 30-day retention. | LIT-125/596/597; checkpointed files follow session editing coverage, not simply Git tracked files. | partly |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Automatic tracking; rewind actions; Bash, subagent and external-edit limitations.",
  "evidence_scope": "Automatic tracking; rewind actions; Bash, subagent and external-edit limitations.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-596 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Anthropic. Checkpointing. Claude Code documentation. Undated living document; retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The guide documents 100 recent checkpoint snapshots and roughly 30-day retention. It explains rewind and selective summaries. Coverage follows files edited in the session, not Git tracked status. Some subagent and shell changes are outside coverage.

### Checks, version and read scope

Automatic tracking; rewind actions; Bash, subagent and external-edit limitations.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-17 | Claude has project/worktree-local transcripts, resume/rewind, 100 checkpoint snapshots and roughly 30-day retention. | LIT-125/596/597; checkpointed files follow session editing coverage, not simply Git tracked files. | partly |

### Numbers and setup limits

The guide documents 100 recent checkpoint snapshots and roughly 30-day retention.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Checkpointing evidence within [[Sessions caching and compaction]]. The guide documents 100 recent checkpoint snapshots and roughly 30-day retention.

### Ours vs theirs

Coverage follows files edited in the session, not Git tracked status. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Coverage follows files edited in the session, not Git tracked status.

Related source identities: [[anthropicndcodelifecycle|LIT-125]], [[gem597-claude-code-session-management|LIT-597]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
