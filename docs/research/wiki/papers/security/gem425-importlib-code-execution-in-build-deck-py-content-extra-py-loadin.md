---
key: "gem425-importlib-code-execution-in-build-deck-py-content-extra-py-loadin"
aliases: ["LIT-425"]
lit_ids: ["LIT-425"]
status: "skimmed"
read: "Issue acceptance criteria, implementation details and test coverage. No tests or code executed."
evidence_scope: "Issue acceptance criteria, implementation details and test coverage. No tests or code executed.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["security"]
---
<!-- meta -->
# importlib code execution in build_deck.py content-extra.py loading

**Bill Berry (@WilliamBerryiii) and Microsoft hve-core contributors** | GitHub issue #1017, 13 March 2026 | 2026

**Full citation:** Bill Berry (@WilliamBerryiii) and Microsoft hve-core contributors. *importlib code execution in build_deck.py content-extra.py loading*. GitHub issue #1017, 13 March 2026; closed 15 March 2026 through #1027. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://github.com/microsoft/hve-core/issues/1017>. Citation **49**.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/microsoft/hve-core/issues/1017

Key: `gem425-importlib-code-execution-in-build-deck-py-content-extra-py-loadin` | Area: `security` | Type: `document`

LIT IDs: LIT-425

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The issue describes an AST allowlist and restricted builtins for PowerPoint content-extra scripts, including a trusted opt-out. This is a concrete narrow validator pattern. It does not establish a general Python security sandbox or no-network guarantee.",
  "claims": "- **GEM-CL-SKILL-68 — yes.** *Section 4: ast.parse/ast.walk can inspect imports and calls without executing the submitted body.* LIT-437 supplies the API; LIT-425 supplies a concrete narrow validation pattern. Parser CPU/stack/memory must also be bounded.\n- **GEM-CL-SKILL-69 — no.** *Sections 4/7: AST bans eliminate command injection and prevent malicious or defective code entering the catalog.* LIT-436 calls them defense in depth; LIT-425 is a PowerPoint allowlist, not a general Python proof. Approved libraries and indirect behavior remain in the trust boundary.",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Issue acceptance criteria, implementation details and test coverage. No tests or code executed.",
  "evidence_scope": "Issue acceptance criteria, implementation details and test coverage. No tests or code executed.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-425 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Bill Berry (@WilliamBerryiii) and Microsoft hve-core contributors. *importlib code execution in build_deck.py content-extra.py loading*. GitHub issue #1017, 13 March 2026; closed 15 March 2026 through #1027. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://github.com/microsoft/hve-core/issues/1017>. Citation **49**.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The issue describes an AST allowlist and restricted builtins for PowerPoint content-extra scripts, including a trusted opt-out. This is a concrete narrow validator pattern. It does not establish a general Python security sandbox or no-network guarantee.

### Checks, version and read scope

Issue acceptance criteria, implementation details and test coverage. No tests or code executed.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-68 — yes.** *Section 4: ast.parse/ast.walk can inspect imports and calls without executing the submitted body.* LIT-437 supplies the API; LIT-425 supplies a concrete narrow validation pattern. Parser CPU/stack/memory must also be bounded.
- **GEM-CL-SKILL-69 — no.** *Sections 4/7: AST bans eliminate command injection and prevent malicious or defective code entering the catalog.* LIT-436 calls them defense in depth; LIT-425 is a PowerPoint allowlist, not a general Python proof. Approved libraries and indirect behavior remain in the trust boundary.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Issue acceptance criteria, implementation details and test coverage. No tests or code executed.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for importlib code execution in build_deck.py content-extra.py loading evidence within [[Skills MCP and sandboxing]]. The issue describes an AST allowlist and restricted builtins for PowerPoint content-extra scripts, including a trusted opt-out.

### Ours vs theirs

It does not establish a general Python security sandbox or no-network guarantee. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not establish a general Python security sandbox or no-network guarantee.

Related source identities: [[gem436-security-policies-for-code-execution-ai-agents-coddykit|LIT-436]], [[gem437-ast-abstract-syntax-trees-python-3-15-0-documentation|LIT-437]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
