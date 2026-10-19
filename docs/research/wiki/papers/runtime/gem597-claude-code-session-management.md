---
key: "gem597-claude-code-session-management"
aliases: ["LIT-597"]
lit_ids: ["LIT-597"]
status: "skimmed"
read: "Resume a session and branch/session management sections."
evidence_scope: "Resume a session and branch/session management sections.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["runtime"]
---
<!-- meta -->
# Manage sessions

**Anthropic** | Claude Code documentation | year not recorded

**Full citation:** Anthropic. Manage sessions. Claude Code documentation. Undated living document; retrieved 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://code.claude.com/docs/en/sessions

Key: `gem597-claude-code-session-management` | Area: `runtime` | Type: `document`

LIT IDs: LIT-597

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "Sessions are local, project-bound transcripts with resume and branch actions. Worktree scoping helps discovery. Session history and filesystem state remain different; resuming cannot substitute for versioned artifact recovery.",
  "claims": "| GEM-CL-SESSION-17 | Claude has project/worktree-local transcripts, resume/rewind, 100 checkpoint snapshots and roughly 30-day retention. | LIT-125/596/597; checkpointed files follow session editing coverage, not simply Git tracked files. | partly |",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Resume a session and branch/session management sections.",
  "evidence_scope": "Resume a session and branch/session management sections.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-597 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Anthropic. Manage sessions. Claude Code documentation. Undated living document; retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Sessions are local, project-bound transcripts with resume and branch actions. Worktree scoping helps discovery. Session history and filesystem state remain different; resuming cannot substitute for versioned artifact recovery.

### Checks, version and read scope

Resume a session and branch/session management sections.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-17 | Claude has project/worktree-local transcripts, resume/rewind, 100 checkpoint snapshots and roughly 30-day retention. | LIT-125/596/597; checkpointed files follow session editing coverage, not simply Git tracked files. | partly |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Resume a session and branch/session management sections.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Manage sessions evidence within [[Sessions caching and compaction]]. Session history and filesystem state remain different; resuming cannot substitute for versioned artifact recovery.

### Ours vs theirs

Session history and filesystem state remain different; resuming cannot substitute for versioned artifact recovery. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Session history and filesystem state remain different; resuming cannot substitute for versioned artifact recovery.

Related source identities: [[anthropicndcodelifecycle|LIT-125]], [[gem596-claude-code-checkpointing|LIT-596]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
