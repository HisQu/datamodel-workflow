---
key: "gem436-security-policies-for-code-execution-ai-agents-coddykit"
aliases: ["LIT-436"]
lit_ids: ["LIT-436"]
status: "skimmed"
read: "Web extraction read AST and output-limit sections; direct HTTP 403. Technical guarantees use Python docs and OS sources."
evidence_scope: "Web extraction read AST and output-limit sections; direct HTTP 403. Technical guarantees use Python docs and OS sources.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["agents"]
---
<!-- meta -->
# Security Policies for Code Execution — AI Agents | CoddyKit

**CoddyKit; individual author not shown** | CoddyKit course, undated living lesson | year not recorded

**Full citation:** CoddyKit; individual author not shown. *Security Policies for Code Execution — AI Agents | CoddyKit*. CoddyKit course, undated living lesson; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://www.coddykit.com/courses/ai_agents_basic/security-policies-for-code-execution-5341492>. Citation **60**.

No local open-access PDF recorded; this may be a document or software source. | https://www.coddykit.com/courses/ai_agents_basic/security-policies-for-code-execution-5341492

Key: `gem436-security-policies-for-code-execution-ai-agents-coddykit` | Area: `agents` | Type: `document`

LIT IDs: LIT-436

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The lesson presents AST import and dangerous-call checks alongside container/resource controls. It explicitly labels AST scanning defense in depth rather than a replacement for OS restrictions. The report’s claim that it eliminates injection overstates this source.",
  "claims": "- **GEM-CL-SKILL-51 — no.** *Sections 2/7: AST import blocking and HTTP_PROXY enforce offline execution on unelevated Windows.* LIT-439 calls proxy/environment suppression advisory. AST scanning is not a kernel network boundary; LIT-436 explicitly says it does not replace OS controls.\n- **GEM-CL-SKILL-69 — no.** *Sections 4/7: AST bans eliminate command injection and prevent malicious or defective code entering the catalog.* LIT-436 calls them defense in depth; LIT-425 is a PowerPoint allowlist, not a general Python proof. Approved libraries and indirect behavior remain in the trust boundary.",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Web extraction read AST and output-limit sections; direct HTTP 403. Technical guarantees use Python docs and OS sources.",
  "evidence_scope": "Web extraction read AST and output-limit sections; direct HTTP 403. Technical guarantees use Python docs and OS sources.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-436 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** CoddyKit; individual author not shown. *Security Policies for Code Execution — AI Agents | CoddyKit*. CoddyKit course, undated living lesson; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://www.coddykit.com/courses/ai_agents_basic/security-policies-for-code-execution-5341492>. Citation **60**.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The lesson presents AST import and dangerous-call checks alongside container/resource controls. It explicitly labels AST scanning defense in depth rather than a replacement for OS restrictions. The report’s claim that it eliminates injection overstates this source.

### Checks, version and read scope

Web extraction read AST and output-limit sections; direct HTTP 403. Technical guarantees use Python docs and OS sources.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-51 — no.** *Sections 2/7: AST import blocking and HTTP_PROXY enforce offline execution on unelevated Windows.* LIT-439 calls proxy/environment suppression advisory. AST scanning is not a kernel network boundary; LIT-436 explicitly says it does not replace OS controls.
- **GEM-CL-SKILL-69 — no.** *Sections 4/7: AST bans eliminate command injection and prevent malicious or defective code entering the catalog.* LIT-436 calls them defense in depth; LIT-425 is a PowerPoint allowlist, not a general Python proof. Approved libraries and indirect behavior remain in the trust boundary.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Web extraction read AST and output-limit sections; direct HTTP 403. Technical guarantees use Python docs and OS sources.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Security Policies for Code Execution — AI Agents | CoddyKit evidence within [[Skills MCP and sandboxing]]. The lesson presents AST import and dangerous-call checks alongside container/resource controls.

### Ours vs theirs

It explicitly labels AST scanning defense in depth rather than a replacement for OS restrictions. The report’s claim that it eliminates injection overstates this source. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It explicitly labels AST scanning defense in depth rather than a replacement for OS restrictions. The report’s claim that it eliminates injection overstates this source.

Related source identities: [[gem425-importlib-code-execution-in-build-deck-py-content-extra-py-loadin|LIT-425]], [[gem439-building-a-safe-effective-sandbox-to-enable-codex-on-windows|LIT-439]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
