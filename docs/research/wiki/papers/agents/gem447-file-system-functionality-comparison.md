---
key: "gem447-file-system-functionality-comparison"
aliases: ["LIT-447"]
lit_ids: ["LIT-447"]
status: "skimmed"
read: "Security table and scope. Public article body was readable."
evidence_scope: "Security table and scope. Public article body was readable.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["agents"]
---
<!-- meta -->
# File System Functionality Comparison

**Microsoft** | Microsoft Learn, undated living comparison | year not recorded

**Full citation:** Microsoft. *File System Functionality Comparison*. Microsoft Learn, undated living comparison; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** [Working evidence URL](https://learn.microsoft.com/en-us/windows/win32/fileio/filesystem-functionality-comparison).

No local open-access PDF recorded; this may be a document or software source. | https://learn.microsoft.com/en-us/windows/win32/fileio/filesystem-functionality-comparison

Key: `gem447-file-system-functionality-comparison` | Area: `agents` | Type: `document`

LIT IDs: LIT-447

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The Security table lists ACLs for NTFS and none for exFAT/FAT32. This supports a specific local-filesystem limitation. It does not establish that every network share lacks enforceable ACLs or that ReFS is unsupported.",
  "claims": "- **GEM-CL-SKILL-52 — yes.** *Section 2: FAT32/exFAT lack the local ACL mechanism required by this DACL design.* Microsoft’s Security table LIT-447 supports this limited claim. The cited Reddit attribution LIT-426 does not.\n- **GEM-CL-SKILL-53 — no.** *Section 2: every non-NTFS or network drive cannot enforce split writable roots.* LIT-447 covers four local filesystems, not every network share or filesystem. LIT-426 supplies no such universal evidence.",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Security table and scope. Public article body was readable.",
  "evidence_scope": "Security table and scope. Public article body was readable.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-447 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Microsoft. *File System Functionality Comparison*. Microsoft Learn, undated living comparison; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** [Working evidence URL](https://learn.microsoft.com/en-us/windows/win32/fileio/filesystem-functionality-comparison).

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The Security table lists ACLs for NTFS and none for exFAT/FAT32. This supports a specific local-filesystem limitation. It does not establish that every network share lacks enforceable ACLs or that ReFS is unsupported.

### Checks, version and read scope

Security table and scope. Public article body was readable.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-52 — yes.** *Section 2: FAT32/exFAT lack the local ACL mechanism required by this DACL design.* Microsoft’s Security table LIT-447 supports this limited claim. The cited Reddit attribution LIT-426 does not.
- **GEM-CL-SKILL-53 — no.** *Section 2: every non-NTFS or network drive cannot enforce split writable roots.* LIT-447 covers four local filesystems, not every network share or filesystem. LIT-426 supplies no such universal evidence.

### Numbers and setup limits

The Security table lists ACLs for NTFS and none for exFAT/FAT32.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for File System Functionality Comparison evidence within [[Skills MCP and sandboxing]]. The Security table lists ACLs for NTFS and none for exFAT/FAT32.

### Ours vs theirs

This supports a specific local-filesystem limitation. It does not establish that every network share lacks enforceable ACLs or that ReFS is unsupported. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? This supports a specific local-filesystem limitation. It does not establish that every network share lacks enforceable ACLs or that ReFS is unsupported.

Related source identities: [[gem426-codex-on-windows-falls-back-to-the-unelevated-sandbox-reddit|LIT-426]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
