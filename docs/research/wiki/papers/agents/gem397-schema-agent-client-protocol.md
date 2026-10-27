---
key: "gem397-schema-agent-client-protocol"
aliases: ["LIT-397"]
lit_ids: ["LIT-397"]
status: "skimmed"
read: "InitializeRequest, AgentCapabilities, ClientCapabilities, LoadSessionRequest, CloseSession and compaction update definitions."
evidence_scope: "InitializeRequest, AgentCapabilities, ClientCapabilities, LoadSessionRequest, CloseSession and compaction update definitions.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["agents"]
---
<!-- meta -->
# Schema - Agent Client Protocol

**Agent Client Protocol contributors** | Agent Client Protocol, v1 living schema | year not recorded

**Full citation:** Agent Client Protocol contributors. *Schema - Agent Client Protocol*. Agent Client Protocol, v1 living schema; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://agentclientprotocol.com/protocol/v1/schema>. Citation **21**.

No local open-access PDF recorded; this may be a document or software source. | https://agentclientprotocol.com/protocol/v1/schema

Key: `gem397-schema-agent-client-protocol` | Area: `agents` | Type: `document`

LIT IDs: LIT-397

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The schema defines initialize, client filesystem/terminal capabilities and session methods. Load uses loadSession; resume and close use their own sessionCapabilities. Compaction notifications need the client’s advertised compaction support. These are negotiated protocol facts.",
  "claims": "- **GEM-CL-SKILL-18 — yes.** *Section 1: ACP client-to-agent direction differs from MCP host/client-to-tool-server direction.* Official ACP overview/schema and MCP tools support this separation; LIT-395, LIT-397 and LIT-066.\n- **GEM-CL-SKILL-21 — yes.** *Section 1: initialize negotiates protocolVersion and client filesystem/terminal capabilities.* LIT-397 defines protocolVersion and clientCapabilities.fs.readTextFile/writeTextFile plus terminal. The dotted names in prose are not wire method spellings.\n- **GEM-CL-SKILL-22 — no.** *Section 1: disabling client terminal/write callbacks prevents a CLI agent from bypassing connector isolation.* Those flags govern callbacks only. They do not remove an agent’s native shell/filesystem authority; LIT-397 and LIT-439 distinguish protocol from OS authority.\n- **GEM-CL-SKILL-23 — no.** *Section 1: session/load and session/resume are both advertised under agentCapabilities.sessionCapabilities.* LIT-397/LIT-120 use top-level loadSession for load; sessionCapabilities.resume for resume.\n- **GEM-CL-SKILL-24 — yes.** *Section 1: session provisioning takes absolute cwd and a required mcpServers array; paths are absolute and lines are one-based.* LIT-395/LIT-397 directly support those requirements.\n- **GEM-CL-SKILL-25 — partly.** *Section 1: sending Resource content avoids disk reads and all agents stream thoughts/plans/compaction notices.* Embedded content is capability-dependent. Compaction requires a client capability (LIT-124/LIT-397); optional event support and fewer disk reads are not universal guarantees.\n- **GEM-CL-SKILL-26 — partly.** *Section 1: cancel or close immediately halts generation and tools and returns cancelled.* Cancellation behavior is specified, but close requires its own capability. A protocol obligation is not a zero-latency or successful OS-kill guarantee (LIT-397).\n- **GEM-CL-SKILL-81 — no.** *Sections 1/7: injecting the local MCP endpoint ensures all agent actions use its reviewed tool path.* ACP and MCP configure a path but do not disable native shell, filesystem, other MCP servers or inherited authority. LIT-397 defines no such containment guarantee.",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "InitializeRequest, AgentCapabilities, ClientCapabilities, LoadSessionRequest, CloseSession and compaction update definitions.",
  "evidence_scope": "InitializeRequest, AgentCapabilities, ClientCapabilities, LoadSessionRequest, CloseSession and compaction update definitions.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-397 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Agent Client Protocol contributors. *Schema - Agent Client Protocol*. Agent Client Protocol, v1 living schema; retrieved 2026-10-19. **Identity: verified. Source support: partly. Checked: 2026-10-19.** Working evidence URL: <https://agentclientprotocol.com/protocol/v1/schema>. Citation **21**.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The schema defines initialize, client filesystem/terminal capabilities and session methods. Load uses loadSession; resume and close use their own sessionCapabilities. Compaction notifications need the client’s advertised compaction support. These are negotiated protocol facts.

### Checks, version and read scope

InitializeRequest, AgentCapabilities, ClientCapabilities, LoadSessionRequest, CloseSession and compaction update definitions.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-18 — yes.** *Section 1: ACP client-to-agent direction differs from MCP host/client-to-tool-server direction.* Official ACP overview/schema and MCP tools support this separation; LIT-395, LIT-397 and LIT-066.
- **GEM-CL-SKILL-21 — yes.** *Section 1: initialize negotiates protocolVersion and client filesystem/terminal capabilities.* LIT-397 defines protocolVersion and clientCapabilities.fs.readTextFile/writeTextFile plus terminal. The dotted names in prose are not wire method spellings.
- **GEM-CL-SKILL-22 — no.** *Section 1: disabling client terminal/write callbacks prevents a CLI agent from bypassing connector isolation.* Those flags govern callbacks only. They do not remove an agent’s native shell/filesystem authority; LIT-397 and LIT-439 distinguish protocol from OS authority.
- **GEM-CL-SKILL-23 — no.** *Section 1: session/load and session/resume are both advertised under agentCapabilities.sessionCapabilities.* LIT-397/LIT-120 use top-level loadSession for load; sessionCapabilities.resume for resume.
- **GEM-CL-SKILL-24 — yes.** *Section 1: session provisioning takes absolute cwd and a required mcpServers array; paths are absolute and lines are one-based.* LIT-395/LIT-397 directly support those requirements.
- **GEM-CL-SKILL-25 — partly.** *Section 1: sending Resource content avoids disk reads and all agents stream thoughts/plans/compaction notices.* Embedded content is capability-dependent. Compaction requires a client capability (LIT-124/LIT-397); optional event support and fewer disk reads are not universal guarantees.
- **GEM-CL-SKILL-26 — partly.** *Section 1: cancel or close immediately halts generation and tools and returns cancelled.* Cancellation behavior is specified, but close requires its own capability. A protocol obligation is not a zero-latency or successful OS-kill guarantee (LIT-397).
- **GEM-CL-SKILL-81 — no.** *Sections 1/7: injecting the local MCP endpoint ensures all agent actions use its reviewed tool path.* ACP and MCP configure a path but do not disable native shell, filesystem, other MCP servers or inherited authority. LIT-397 defines no such containment guarantee.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is InitializeRequest, AgentCapabilities, ClientCapabilities, LoadSessionRequest, CloseSession and compaction update definitions.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Schema - Agent Client Protocol evidence within [[Skills MCP and sandboxing]]. These are negotiated protocol facts.

### Ours vs theirs

These are negotiated protocol facts. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? These are negotiated protocol facts.

Related source identities: [[mcp2026toolrevisions|LIT-066]], [[acp2026resume|LIT-120]], [[acp2026compaction|LIT-124]], [[gem395-overview-agent-client-protocol|LIT-395]], [[gem439-building-a-safe-effective-sandbox-to-enable-codex-on-windows|LIT-439]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## R9 intake attribution — 2026-10-27

R9:S47 reuses LIT-397; Existing ACP v1 overview/schema define session messages, plans, tool calls and permission requests. Official v2 migration text remains draft-scoped and changes prompt response from completion to acceptance. July announcement date is not independently checked; protocol plans are not a reusable workflow ontology.

Reading for this intake: bounded skim: Existing ACP v1 overview/schema define session messages, plans, tool calls and permission requests. Official v2 migration text remains draft-scoped and changes prompt response from completion to acceptance. July announcement date is not independently checked; protocol plans are not a reusable workflow ontology.. Earlier claims and reading status remain unchanged. See the [R9 audit](../../../literature/r9-workflow-tools-citation-audit-2026-10-27.md).
