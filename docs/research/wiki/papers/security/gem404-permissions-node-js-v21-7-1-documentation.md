---
key: "gem404-permissions-node-js-v21-7-1-documentation"
aliases: ["LIT-404"]
lit_ids: ["LIT-404"]
status: "skimmed"
read: "Permission Model constraints and child-process warnings."
evidence_scope: "Permission Model constraints and child-process warnings.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["security"]
---
<!-- meta -->
# Permissions | Node.js v21.7.1 Documentation

**Node.js contributors / OpenJS Foundation** | Node.js v21.7.1 release documentation, 2024 | 2024

**Full citation:** Node.js contributors / OpenJS Foundation. *Permissions | Node.js v21.7.1 Documentation*. Node.js v21.7.1 release documentation, 2024; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://nodejs.org/download/release/v21.7.1/docs/api/permissions.html>. Citation **28**.

No local open-access PDF recorded; this may be a document or software source. | https://nodejs.org/download/release/v21.7.1/docs/api/permissions.html

Key: `gem404-permissions-node-js-v21-7-1-documentation` | Area: `security` | Type: `document`

LIT IDs: LIT-404

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The frozen documentation describes the experimental permission model and warns that child processes are not constrained by the parent’s runtime permissions. This supports the boundary warning for that release, not a current-version feature inventory.",
  "claims": "- **GEM-CL-SKILL-28 — yes.** *Section 2: Node permissions alone are not a malicious-code boundary.* LIT-074 and the frozen LIT-404/LIT-448 document runtime limitations.\n- **GEM-CL-SKILL-31 — yes.** *Section 2: allowing native subprocesses does not propagate Node/Deno runtime API restrictions to arbitrary child binaries.* LIT-404 and LIT-071 support the boundary warning; OS isolation is separate.",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Permission Model constraints and child-process warnings.",
  "evidence_scope": "Permission Model constraints and child-process warnings.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-404 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Node.js contributors / OpenJS Foundation. *Permissions | Node.js v21.7.1 Documentation*. Node.js v21.7.1 release documentation, 2024; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://nodejs.org/download/release/v21.7.1/docs/api/permissions.html>. Citation **28**.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The frozen documentation describes the experimental permission model and warns that child processes are not constrained by the parent’s runtime permissions. This supports the boundary warning for that release, not a current-version feature inventory.

### Checks, version and read scope

Permission Model constraints and child-process warnings.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-28 — yes.** *Section 2: Node permissions alone are not a malicious-code boundary.* LIT-074 and the frozen LIT-404/LIT-448 document runtime limitations.
- **GEM-CL-SKILL-31 — yes.** *Section 2: allowing native subprocesses does not propagate Node/Deno runtime API restrictions to arbitrary child binaries.* LIT-404 and LIT-071 support the boundary warning; OS isolation is separate.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Permission Model constraints and child-process warnings.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Permissions | Node.js v21.7.1 Documentation evidence within [[Skills MCP and sandboxing]]. The frozen documentation describes the experimental permission model and warns that child processes are not constrained by the parent’s runtime permissions. This supports the boundary warning for that release, not a current-version feature inventory.

### Ours vs theirs

The frozen documentation describes the experimental permission model and warns that child processes are not constrained by the parent’s runtime permissions. This supports the boundary warning for that release, not a current-version feature inventory. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The frozen documentation describes the experimental permission model and warns that child processes are not constrained by the parent’s runtime permissions. This supports the boundary warning for that release, not a current-version feature inventory.

Related source identities: [[deno2026permissions|LIT-071]], [[nodendpermissions26|LIT-074]], [[gem448-permissions-node-js-v22-12-0|LIT-448]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
