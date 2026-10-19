---
key: "gem439-building-a-safe-effective-sandbox-to-enable-codex-on-windows"
aliases: ["LIT-439"]
lit_ids: ["LIT-439"]
status: "skimmed"
read: "Existing Windows tools; unelevated prototype; network suppression; elevated redesign. The primary date differs from LIT-381’s claimed 27 May origin."
evidence_scope: "Existing Windows tools; unelevated prototype; network suppression; elevated redesign. The primary date differs from LIT-381’s claimed 27 May origin.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["agents"]
---
<!-- meta -->
# Building a safe, effective sandbox to enable Codex on Windows

**David Wiesen** | OpenAI, 13 May 2026 | 2026

**Full citation:** David Wiesen. *Building a safe, effective sandbox to enable Codex on Windows*. OpenAI, 13 May 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** [Working evidence URL](https://openai.com/index/building-codex-windows-sandbox/).

No local open-access PDF recorded; this may be a document or software source. | https://openai.com/index/building-codex-windows-sandbox/

Key: `gem439-building-a-safe-effective-sandbox-to-enable-codex-on-windows` | Area: `agents` | Type: `document`

LIT IDs: LIT-439

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-05-13",
  "identity_verified": true,
  "summary": "The original engineer explains synthetic SIDs, write-restricted tokens, advisory prototype networking and the elevated redesign. AppContainer was the wrong fit for broad developer workflows. That is not a finding that narrowly packaged Win32 tools can never use it.",
  "claims": "- **GEM-CL-SKILL-22 — no.** *Section 1: disabling client terminal/write callbacks prevents a CLI agent from bypassing connector isolation.* Those flags govern callbacks only. They do not remove an agent’s native shell/filesystem authority; LIT-397 and LIT-439 distinguish protocol from OS authority.\n- **GEM-CL-SKILL-49 — partly.** *Section 2: AppContainer breaks standard Python/Git/compiler workloads and restricted tokens preserve full compatibility.* LIT-439 reports a mismatch for open-ended developer work. LIT-080 supports Win32 isolation. No DMW runtime-closure test proves either universal breakage or full compatibility.\n- **GEM-CL-SKILL-50 — yes.** *Section 2: Codex’s stronger Windows firewall boundary uses dedicated principals and elevated setup.* LIT-439 supports why synthetic restricted SIDs were insufficient for its firewall matching; LIT-389 documents current SRT alpha setup.\n- **GEM-CL-SKILL-51 — no.** *Sections 2/7: AST import blocking and HTTP_PROXY enforce offline execution on unelevated Windows.* LIT-439 calls proxy/environment suppression advisory. AST scanning is not a kernel network boundary; LIT-436 explicitly says it does not replace OS controls.",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Existing Windows tools; unelevated prototype; network suppression; elevated redesign. The primary date differs from LIT-381’s claimed 27 May origin.",
  "evidence_scope": "Existing Windows tools; unelevated prototype; network suppression; elevated redesign. The primary date differs from LIT-381’s claimed 27 May origin.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-439 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** David Wiesen. *Building a safe, effective sandbox to enable Codex on Windows*. OpenAI, 13 May 2026. **Identity: verified. Source support: partly. Checked: 2026-10-19.** [Working evidence URL](https://openai.com/index/building-codex-windows-sandbox/).

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The original engineer explains synthetic SIDs, write-restricted tokens, advisory prototype networking and the elevated redesign. AppContainer was the wrong fit for broad developer workflows. That is not a finding that narrowly packaged Win32 tools can never use it.

### Checks, version and read scope

Existing Windows tools; unelevated prototype; network suppression; elevated redesign. The primary date differs from LIT-381’s claimed 27 May origin.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-22 — no.** *Section 1: disabling client terminal/write callbacks prevents a CLI agent from bypassing connector isolation.* Those flags govern callbacks only. They do not remove an agent’s native shell/filesystem authority; LIT-397 and LIT-439 distinguish protocol from OS authority.
- **GEM-CL-SKILL-49 — partly.** *Section 2: AppContainer breaks standard Python/Git/compiler workloads and restricted tokens preserve full compatibility.* LIT-439 reports a mismatch for open-ended developer work. LIT-080 supports Win32 isolation. No DMW runtime-closure test proves either universal breakage or full compatibility.
- **GEM-CL-SKILL-50 — yes.** *Section 2: Codex’s stronger Windows firewall boundary uses dedicated principals and elevated setup.* LIT-439 supports why synthetic restricted SIDs were insufficient for its firewall matching; LIT-389 documents current SRT alpha setup.
- **GEM-CL-SKILL-51 — no.** *Sections 2/7: AST import blocking and HTTP_PROXY enforce offline execution on unelevated Windows.* LIT-439 calls proxy/environment suppression advisory. AST scanning is not a kernel network boundary; LIT-436 explicitly says it does not replace OS controls.

### Numbers and setup limits

The original engineer explains synthetic SIDs, write-restricted tokens, advisory prototype networking and the elevated redesign. That is not a finding that narrowly packaged Win32 tools can never use it.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Building a safe, effective sandbox to enable Codex on Windows evidence within [[Skills MCP and sandboxing]]. The original engineer explains synthetic SIDs, write-restricted tokens, advisory prototype networking and the elevated redesign.

### Ours vs theirs

AppContainer was the wrong fit for broad developer workflows. That is not a finding that narrowly packaged Win32 tools can never use it. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? AppContainer was the wrong fit for broad developer workflows. That is not a finding that narrowly packaged Win32 tools can never use it.

Related source identities: [[microsoft2025appcontainer|LIT-080]], [[gem381-openai-built-codex-s-windows-sandbox-the-hard-way|LIT-381]], [[gem389-github-anthropics-sandbox-runtime|LIT-389]], [[gem397-schema-agent-client-protocol|LIT-397]], [[gem436-security-policies-for-code-execution-ai-agents-coddykit|LIT-436]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
