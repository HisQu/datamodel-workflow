---
key: "gem401-enable-node-js-permission-model"
aliases: ["LIT-401"]
lit_ids: ["LIT-401"]
status: "skimmed"
read: "Guide note and examples; frozen official Node 22.12 and current Node docs rechecked."
evidence_scope: "Guide note and examples; frozen official Node 22.12 and current Node docs rechecked.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["security"]
---
<!-- meta -->
# Enable Node.js Permission Model

**Learn Node.js Security maintainers; individual byline not shown** | Learn Node.js Security, undated living guide | year not recorded

**Full citation:** Learn Node.js Security maintainers; individual byline not shown. *Enable Node.js Permission Model*. Learn Node.js Security, undated living guide; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://www.nodejs-security.com/learn/nodejs-runtime-security/nodejs-permissions-model>. Citation **25**.

No local open-access PDF recorded; this may be a document or software source. | https://www.nodejs-security.com/learn/nodejs-runtime-security/nodejs-permissions-model

Key: `gem401-enable-node-js-permission-model` | Area: `security` | Type: `document`

LIT IDs: LIT-401

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The guide distinguishes experimental Node 22.12 behavior from the later --permission flag. It warns about bypasses. Its examples reverse the official filesystem flag word order, so the exact Node CLI reference is needed.",
  "claims": "- **GEM-CL-SKILL-29 — no.** *Section 2: Node --permission is the documented stable flag from v22.12 and --allow-read-fs is valid syntax.* LIT-448 uses --experimental-permission and --allow-fs-read. LIT-401 itself distinguishes 22.12 from later behavior.",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Guide note and examples; frozen official Node 22.12 and current Node docs rechecked.",
  "evidence_scope": "Guide note and examples; frozen official Node 22.12 and current Node docs rechecked.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-401 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Learn Node.js Security maintainers; individual byline not shown. *Enable Node.js Permission Model*. Learn Node.js Security, undated living guide; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://www.nodejs-security.com/learn/nodejs-runtime-security/nodejs-permissions-model>. Citation **25**.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The guide distinguishes experimental Node 22.12 behavior from the later --permission flag. It warns about bypasses. Its examples reverse the official filesystem flag word order, so the exact Node CLI reference is needed.

### Checks, version and read scope

Guide note and examples; frozen official Node 22.12 and current Node docs rechecked.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-29 — no.** *Section 2: Node --permission is the documented stable flag from v22.12 and --allow-read-fs is valid syntax.* LIT-448 uses --experimental-permission and --allow-fs-read. LIT-401 itself distinguishes 22.12 from later behavior.

### Numbers and setup limits

The guide distinguishes experimental Node 22.12 behavior from the later --permission flag.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Enable Node.js Permission Model evidence within [[Skills MCP and sandboxing]]. The guide distinguishes experimental Node 22.12 behavior from the later --permission flag.

### Ours vs theirs

Its examples reverse the official filesystem flag word order, so the exact Node CLI reference is needed. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Its examples reverse the official filesystem flag word order, so the exact Node CLI reference is needed.

Related source identities: [[gem448-permissions-node-js-v22-12-0|LIT-448]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
