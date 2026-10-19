---
key: "gem426-codex-on-windows-falls-back-to-the-unelevated-sandbox-reddit"
aliases: ["LIT-426"]
lit_ids: ["LIT-426"]
status: "skimmed"
read: "Web thread opened; direct HTTP returned a thin Reddit shell. Filesystem feature support was checked separately in LIT-447."
evidence_scope: "Web thread opened; direct HTTP returned a thin Reddit shell. Filesystem feature support was checked separately in LIT-447.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["security"]
---
<!-- meta -->
# Codex on Windows falls back to the unelevated sandbox - Reddit

**Reddit r/OpenAI participants; author handle not established** | Reddit thread 1v3t8cj, undated in evidence read | year not recorded

**Full citation:** Reddit r/OpenAI participants; author handle not established. *Codex on Windows falls back to the unelevated sandbox - Reddit*. Reddit thread 1v3t8cj, undated in evidence read; retrieved 2026-10-19. **Identity: verified. Source support: no. Checked: 2026-10-19.** Working evidence URL: <https://www.reddit.com/r/OpenAI/comments/1v3t8cj/codex_on_windows_falls_back_to_the_unelevated/>. Citation **50**.

No local open-access PDF recorded; this may be a document or software source. | https://www.reddit.com/r/OpenAI/comments/1v3t8cj/codex_on_windows_falls_back_to_the_unelevated/

Key: `gem426-codex-on-windows-falls-back-to-the-unelevated-sandbox-reddit` | Area: `security` | Type: `document`

LIT IDs: LIT-426

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The thread reports unelevated fallback, EPERM and child-process problems. Searches of the opened text found neither NTFS nor exFAT. It does not substantiate the report’s blanket non-NTFS and network-drive statement.",
  "claims": "- **GEM-CL-SKILL-52 — yes.** *Section 2: FAT32/exFAT lack the local ACL mechanism required by this DACL design.* Microsoft’s Security table LIT-447 supports this limited claim. The cited Reddit attribution LIT-426 does not.\n- **GEM-CL-SKILL-53 — no.** *Section 2: every non-NTFS or network drive cannot enforce split writable roots.* LIT-447 covers four local filesystems, not every network share or filesystem. LIT-426 supplies no such universal evidence.",
  "support": "no",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Web thread opened; direct HTTP returned a thin Reddit shell. Filesystem feature support was checked separately in LIT-447.",
  "evidence_scope": "Web thread opened; direct HTTP returned a thin Reddit shell. Filesystem feature support was checked separately in LIT-447.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-426 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Reddit r/OpenAI participants; author handle not established. *Codex on Windows falls back to the unelevated sandbox - Reddit*. Reddit thread 1v3t8cj, undated in evidence read; retrieved 2026-10-19. **Identity: verified. Source support: no. Checked: 2026-10-19.** Working evidence URL: <https://www.reddit.com/r/OpenAI/comments/1v3t8cj/codex_on_windows_falls_back_to_the_unelevated/>. Citation **50**.

**Source identity:** verified. **This report’s source-bundle support:** no.

### English source summary

The thread reports unelevated fallback, EPERM and child-process problems. Searches of the opened text found neither NTFS nor exFAT. It does not substantiate the report’s blanket non-NTFS and network-drive statement.

### Checks, version and read scope

Web thread opened; direct HTTP returned a thin Reddit shell. Filesystem feature support was checked separately in LIT-447.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-52 — yes.** *Section 2: FAT32/exFAT lack the local ACL mechanism required by this DACL design.* Microsoft’s Security table LIT-447 supports this limited claim. The cited Reddit attribution LIT-426 does not.
- **GEM-CL-SKILL-53 — no.** *Section 2: every non-NTFS or network drive cannot enforce split writable roots.* LIT-447 covers four local filesystems, not every network share or filesystem. LIT-426 supplies no such universal evidence.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Web thread opened; direct HTTP returned a thin Reddit shell. Filesystem feature support was checked separately in LIT-447.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Codex on Windows falls back to the unelevated sandbox - Reddit evidence within [[Skills MCP and sandboxing]]. The thread reports unelevated fallback, EPERM and child-process problems.

### Ours vs theirs

It does not substantiate the report’s blanket non-NTFS and network-drive statement. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not substantiate the report’s blanket non-NTFS and network-drive statement.

Related source identities: [[gem447-file-system-functionality-comparison|LIT-447]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
