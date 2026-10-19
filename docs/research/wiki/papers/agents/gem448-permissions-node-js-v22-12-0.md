---
key: "gem448-permissions-node-js-v22-12-0"
aliases: ["LIT-448"]
lit_ids: ["LIT-448"]
status: "skimmed"
read: "Permission Model, stability label and filesystem permissions. Different revision from LIT-074, LIT-085 and LIT-404."
evidence_scope: "Permission Model, stability label and filesystem permissions. Different revision from LIT-074, LIT-085 and LIT-404.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["agents"]
---
<!-- meta -->
# Permissions — Node.js v22.12.0

**Node.js contributors / OpenJS Foundation** | Node.js frozen release documentation, 2024 | 2024

**Full citation:** Node.js contributors / OpenJS Foundation. *Permissions — Node.js v22.12.0*. Node.js frozen release documentation, 2024; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** [Working evidence URL](https://nodejs.org/download/release/v22.12.0/docs/api/permissions.html).

No local open-access PDF recorded; this may be a document or software source. | https://nodejs.org/download/release/v22.12.0/docs/api/permissions.html

Key: `gem448-permissions-node-js-v22-12-0` | Area: `agents` | Type: `document`

LIT IDs: LIT-448

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "This exact release places the model behind --experimental-permission and documents --allow-fs-read and --allow-fs-write. It directly corrects the report’s 22.12+ stable-flag shorthand and reversed flag example.",
  "claims": "- **GEM-CL-SKILL-28 — yes.** *Section 2: Node permissions alone are not a malicious-code boundary.* LIT-074 and the frozen LIT-404/LIT-448 document runtime limitations.\n- **GEM-CL-SKILL-29 — no.** *Section 2: Node --permission is the documented stable flag from v22.12 and --allow-read-fs is valid syntax.* LIT-448 uses --experimental-permission and --allow-fs-read. LIT-401 itself distinguishes 22.12 from later behavior.",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Permission Model, stability label and filesystem permissions. Different revision from LIT-074, LIT-085 and LIT-404.",
  "evidence_scope": "Permission Model, stability label and filesystem permissions. Different revision from LIT-074, LIT-085 and LIT-404.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-448 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Node.js contributors / OpenJS Foundation. *Permissions — Node.js v22.12.0*. Node.js frozen release documentation, 2024; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** [Working evidence URL](https://nodejs.org/download/release/v22.12.0/docs/api/permissions.html).

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

This exact release places the model behind --experimental-permission and documents --allow-fs-read and --allow-fs-write. It directly corrects the report’s 22.12+ stable-flag shorthand and reversed flag example.

### Checks, version and read scope

Permission Model, stability label and filesystem permissions. Different revision from LIT-074, LIT-085 and LIT-404.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-28 — yes.** *Section 2: Node permissions alone are not a malicious-code boundary.* LIT-074 and the frozen LIT-404/LIT-448 document runtime limitations.
- **GEM-CL-SKILL-29 — no.** *Section 2: Node --permission is the documented stable flag from v22.12 and --allow-read-fs is valid syntax.* LIT-448 uses --experimental-permission and --allow-fs-read. LIT-401 itself distinguishes 22.12 from later behavior.

### Numbers and setup limits

It directly corrects the report’s 22.12+ stable-flag shorthand and reversed flag example.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Permissions — Node.js v22.12.0 evidence within [[Skills MCP and sandboxing]]. This exact release places the model behind --experimental-permission and documents --allow-fs-read and --allow-fs-write.

### Ours vs theirs

It directly corrects the report’s 22.12+ stable-flag shorthand and reversed flag example. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It directly corrects the report’s 22.12+ stable-flag shorthand and reversed flag example.

Related source identities: [[nodendpermissions26|LIT-074]], [[node2025permissions24|LIT-085]], [[gem401-enable-node-js-permission-model|LIT-401]], [[gem404-permissions-node-js-v21-7-1-documentation|LIT-404]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
