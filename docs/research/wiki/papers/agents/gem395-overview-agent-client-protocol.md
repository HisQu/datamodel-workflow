---
key: "gem395-overview-agent-client-protocol"
aliases: ["LIT-395"]
lit_ids: ["LIT-395"]
status: "skimmed"
read: "Argument requirements, protocol overview and error handling."
evidence_scope: "Argument requirements, protocol overview and error handling.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["agents"]
---
<!-- meta -->
# Overview - Agent Client Protocol

**Agent Client Protocol contributors** | Agent Client Protocol, v1 living specification | year not recorded

**Full citation:** Agent Client Protocol contributors. *Overview - Agent Client Protocol*. Agent Client Protocol, v1 living specification; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://agentclientprotocol.com/protocol/v1/overview>. Citation **19**.

No local open-access PDF recorded; this may be a document or software source. | https://agentclientprotocol.com/protocol/v1/overview

Key: `gem395-overview-agent-client-protocol` | Area: `agents` | Type: `document`

LIT IDs: LIT-395

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The overview defines bidirectional agent/client methods and notifications. File paths are absolute and line numbers start at one. It describes communication responsibilities, without restricting what an agent subprocess can do through its own OS authority.",
  "claims": "- **GEM-CL-SKILL-18 — yes.** *Section 1: ACP client-to-agent direction differs from MCP host/client-to-tool-server direction.* Official ACP overview/schema and MCP tools support this separation; LIT-395, LIT-397 and LIT-066.\n- **GEM-CL-SKILL-24 — yes.** *Section 1: session provisioning takes absolute cwd and a required mcpServers array; paths are absolute and lines are one-based.* LIT-395/LIT-397 directly support those requirements.",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Argument requirements, protocol overview and error handling.",
  "evidence_scope": "Argument requirements, protocol overview and error handling.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-395 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Agent Client Protocol contributors. *Overview - Agent Client Protocol*. Agent Client Protocol, v1 living specification; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://agentclientprotocol.com/protocol/v1/overview>. Citation **19**.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The overview defines bidirectional agent/client methods and notifications. File paths are absolute and line numbers start at one. It describes communication responsibilities, without restricting what an agent subprocess can do through its own OS authority.

### Checks, version and read scope

Argument requirements, protocol overview and error handling.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-18 — yes.** *Section 1: ACP client-to-agent direction differs from MCP host/client-to-tool-server direction.* Official ACP overview/schema and MCP tools support this separation; LIT-395, LIT-397 and LIT-066.
- **GEM-CL-SKILL-24 — yes.** *Section 1: session provisioning takes absolute cwd and a required mcpServers array; paths are absolute and lines are one-based.* LIT-395/LIT-397 directly support those requirements.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Argument requirements, protocol overview and error handling.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Overview - Agent Client Protocol evidence within [[Skills MCP and sandboxing]]. The overview defines bidirectional agent/client methods and notifications.

### Ours vs theirs

It describes communication responsibilities, without restricting what an agent subprocess can do through its own OS authority. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It describes communication responsibilities, without restricting what an agent subprocess can do through its own OS authority.

Related source identities: [[mcp2026toolrevisions|LIT-066]], [[gem397-schema-agent-client-protocol|LIT-397]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## R9 intake attribution — 2026-10-27

R9:S47 reuses LIT-395; Existing ACP v1 overview/schema define session messages, plans, tool calls and permission requests. Official v2 migration text remains draft-scoped and changes prompt response from completion to acceptance. July announcement date is not independently checked; protocol plans are not a reusable workflow ontology.

Reading for this intake: bounded skim: Existing ACP v1 overview/schema define session messages, plans, tool calls and permission requests. Official v2 migration text remains draft-scoped and changes prompt response from completion to acceptance. July announcement date is not independently checked; protocol plans are not a reusable workflow ontology.. Earlier claims and reading status remain unchanged. See the [R9 audit](../../../literature/r9-workflow-tools-citation-audit-2026-10-27.md).
