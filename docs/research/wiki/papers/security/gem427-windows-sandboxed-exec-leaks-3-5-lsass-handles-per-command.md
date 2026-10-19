---
key: "gem427-windows-sandboxed-exec-leaks-3-5-lsass-handles-per-command"
aliases: ["LIT-427"]
lit_ids: ["LIT-427"]
status: "skimmed"
read: "Issue body and 9 August follow-up; no reproduction or endpoint measurements performed."
evidence_scope: "Issue body and 9 August follow-up; no reproduction or endpoint measurements performed.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["security"]
---
<!-- meta -->
# Windows: sandboxed exec leaks 3—5 lsass handles per command

**Codex issue #33356 participants, including jrf1001; full names not established** | GitHub issue #33356, 2026 discussion | 2026

**Full citation:** Codex issue #33356 participants, including jrf1001; full names not established. *Windows: sandboxed exec leaks 3—5 lsass handles per command*. GitHub issue #33356, 2026 discussion; open when checked. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://github.com/openai/codex/issues/33356>. Citation **51**.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/openai/codex/issues/33356

Key: `gem427-windows-sandboxed-exec-leaks-3-5-lsass-handles-per-command` | Area: `security` | Type: `document`

LIT IDs: LIT-427

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "Participants report LSASS handle accumulation during repeated sandboxed commands. A later analysis explicitly says process/thread handles are closed and limits the suspected cause to a logon/cleanup path. Reports and hypotheses must not become a confirmed root cause.",
  "claims": "- **GEM-CL-SKILL-54 — yes.** *Section 2: the Codex issue contains reports of LSASS handle growth over repeated commands.* LIT-427 is primary evidence of a reported issue, without an independent DMW reproduction.\n- **GEM-CL-SKILL-55 — no.** *Section 2: the issue establishes forgotten primary-token handles as the cause and deterministic CloseHandle cleanup as the fix.* LIT-427 explicitly notes returned process/thread handles are closed and describes a narrower suspected logon/cleanup path. Root cause and fix were not established.",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Issue body and 9 August follow-up; no reproduction or endpoint measurements performed.",
  "evidence_scope": "Issue body and 9 August follow-up; no reproduction or endpoint measurements performed.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-427 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Codex issue #33356 participants, including jrf1001; full names not established. *Windows: sandboxed exec leaks 3—5 lsass handles per command*. GitHub issue #33356, 2026 discussion; open when checked. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://github.com/openai/codex/issues/33356>. Citation **51**.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Participants report LSASS handle accumulation during repeated sandboxed commands. A later analysis explicitly says process/thread handles are closed and limits the suspected cause to a logon/cleanup path. Reports and hypotheses must not become a confirmed root cause.

### Checks, version and read scope

Issue body and 9 August follow-up; no reproduction or endpoint measurements performed.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-54 — yes.** *Section 2: the Codex issue contains reports of LSASS handle growth over repeated commands.* LIT-427 is primary evidence of a reported issue, without an independent DMW reproduction.
- **GEM-CL-SKILL-55 — no.** *Section 2: the issue establishes forgotten primary-token handles as the cause and deterministic CloseHandle cleanup as the fix.* LIT-427 explicitly notes returned process/thread handles are closed and describes a narrower suspected logon/cleanup path. Root cause and fix were not established.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Issue body and 9 August follow-up; no reproduction or endpoint measurements performed.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Windows: sandboxed exec leaks 3—5 lsass handles per command evidence within [[Skills MCP and sandboxing]]. Participants report LSASS handle accumulation during repeated sandboxed commands.

### Ours vs theirs

A later analysis explicitly says process/thread handles are closed and limits the suspected cause to a logon/cleanup path. Reports and hypotheses must not become a confirmed root cause. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? A later analysis explicitly says process/thread handles are closed and limits the suspected cause to a logon/cleanup path. Reports and hypotheses must not become a confirmed root cause.


[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
