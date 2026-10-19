---
key: "gem434-inline-script-metadata-python-packaging-user-guide"
aliases: ["LIT-434"]
lit_ids: ["LIT-434"]
status: "skimmed"
read: "Specification and reference implementation, including current multiline-string note."
evidence_scope: "Specification and reference implementation, including current multiline-string note.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["agents"]
---
<!-- meta -->
# Inline script metadata - Python Packaging User Guide

**Python Packaging Authority contributors; format originally by Ofek Lev** | Python Packaging User Guide, undated living specification | year not recorded

**Full citation:** Python Packaging Authority contributors; format originally by Ofek Lev. *Inline script metadata - Python Packaging User Guide*. Python Packaging User Guide, undated living specification; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://packaging.python.org/en/latest/specifications/inline-script-metadata/>. Citation **58**.

No local open-access PDF recorded; this may be a document or software source. | https://packaging.python.org/en/latest/specifications/inline-script-metadata/

Key: `gem434-inline-script-metadata-python-packaging-user-guide` | Area: `agents` | Type: `document`

LIT IDs: LIT-434

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The canonical spec defines top-level metadata blocks, duplicate-type errors and supported fields. The prose takes precedence over the optional regex. Metadata-looking text within another Python construct is explicitly tool-dependent.",
  "claims": "- **GEM-CL-SKILL-60 — yes.** *Section 3: PEP 723 is Final and supports inline script dependencies and requires-python.* LIT-431/LIT-434 confirm the format. A minor version range does not pin interpreter bytes.\n- **GEM-CL-SKILL-63 — yes.** *Section 3: uv/pipx and Pex differed on metadata-like blocks inside multiline strings.* The first-hand discussion LIT-432 identifies the implementations and links examples; current LIT-434 preserves the tool-dependent qualification.\n- **GEM-CL-SKILL-64 — no.** *Section 3: the spec requires regex recognition regardless of Python syntax, with metadata only on line one.* LIT-434 says prose takes precedence and embedded-string behavior is tool-dependent. Line-one placement and rejecting other textual markers are a proposed stricter DMW subset.",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Specification and reference implementation, including current multiline-string note.",
  "evidence_scope": "Specification and reference implementation, including current multiline-string note.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-434 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Python Packaging Authority contributors; format originally by Ofek Lev. *Inline script metadata - Python Packaging User Guide*. Python Packaging User Guide, undated living specification; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://packaging.python.org/en/latest/specifications/inline-script-metadata/>. Citation **58**.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The canonical spec defines top-level metadata blocks, duplicate-type errors and supported fields. The prose takes precedence over the optional regex. Metadata-looking text within another Python construct is explicitly tool-dependent.

### Checks, version and read scope

Specification and reference implementation, including current multiline-string note.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-60 — yes.** *Section 3: PEP 723 is Final and supports inline script dependencies and requires-python.* LIT-431/LIT-434 confirm the format. A minor version range does not pin interpreter bytes.
- **GEM-CL-SKILL-63 — yes.** *Section 3: uv/pipx and Pex differed on metadata-like blocks inside multiline strings.* The first-hand discussion LIT-432 identifies the implementations and links examples; current LIT-434 preserves the tool-dependent qualification.
- **GEM-CL-SKILL-64 — no.** *Section 3: the spec requires regex recognition regardless of Python syntax, with metadata only on line one.* LIT-434 says prose takes precedence and embedded-string behavior is tool-dependent. Line-one placement and rejecting other textual markers are a proposed stricter DMW subset.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Specification and reference implementation, including current multiline-string note.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Inline script metadata - Python Packaging User Guide evidence within [[Skills MCP and sandboxing]]. The canonical spec defines top-level metadata blocks, duplicate-type errors and supported fields.

### Ours vs theirs

Metadata-looking text within another Python construct is explicitly tool-dependent. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Metadata-looking text within another Python construct is explicitly tool-dependent.

Related source identities: [[gem431-pep-723-inline-script-metadata-python-enhancement-proposals|LIT-431]], [[gem432-clarify-that-pep-723-inline-script-metadata-recognition-is-textua|LIT-432]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
