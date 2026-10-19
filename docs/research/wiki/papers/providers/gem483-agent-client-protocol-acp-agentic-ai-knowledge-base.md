---
key: "gem483-agent-client-protocol-acp-agentic-ai-knowledge-base"
aliases: ["LIT-483", "LIT-605"]
lit_ids: ["LIT-483", "LIT-605"]
status: "skimmed"
read: "Overview, architecture, lifecycle, content and MCP comparison. Primary resolution: LIT-109, LIT-120, LIT-547."
evidence_scope: "Overview, architecture, lifecycle, content and MCP comparison. Primary resolution: LIT-109, LIT-120, LIT-547.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Agent Client Protocol (ACP) - Agentic AI Knowledge Base

**Ankur Kumar** | agentic-ai.readthedocs.io | year not recorded

**Full citation:** Ankur Kumar. *Agent Client Protocol (ACP) - Agentic AI Knowledge Base*. Publisher/platform: agentic-ai.readthedocs.io. Undated living knowledge-base documentation. Retrieved/checked 2026-10-19. Citation IDs: 4.

No local open-access PDF recorded; this may be a document or software source. | https://agentic-ai.readthedocs.io/en/latest/Standards/agent-client-protocol/

Key: `gem483-agent-client-protocol-acp-agentic-ai-knowledge-base` | Area: `providers` | Type: `document`

LIT IDs: LIT-483, LIT-605

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "This overview separates ACP editor communication from MCP tool discovery. It describes stdio, sessions, permission requests and content updates. It is a secondary overview, not a normative source for remote transport stability, model-context introspection or guaranteed structured-output callbacks.",
  "claims": "| GEM-CL-CAP-28 | ACP currently negotiates stable wire protocol 1, independently of schema/package release versions. | yes | LIT-516, LIT-109, LIT-517. README and v1 schema verify the distinction; unstable/v2 work is separately labelled. |\n| GEM-CL-CAP-31 | ACP universally standardizes remote /acp POST/GET/DELETE, SSE and WebSockets today. | partly | LIT-514, LIT-515, LIT-524, LIT-547. Real proposal and implementations exist; remote work is still qualified. Copilot documents NDJSON TCP. |\n| GEM-CL-CAP-71 | Direct API client tool loops and ACP-agent MCP attachment occupy different layers. | yes | LIT-503, LIT-109, LIT-120, LIT-550, LIT-111. The distinction is supported. Capability discovery does not itself grant tool execution rights. |\n| GEM-CL-CAP-77 | An attached MCP submit tool can capture schema-validated structured output from an ACP agent. | partly | LIT-120, LIT-524, LIT-520, LIT-550. Feasible design inference. Validation protects accepted payloads, not invocation/completion; missing or repeated submission and authorization require explicit state. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Overview, architecture, lifecycle, content and MCP comparison. Primary resolution: LIT-109, LIT-120, LIT-547.",
  "evidence_scope": "Overview, architecture, lifecycle, content and MCP comparison. Primary resolution: LIT-109, LIT-120, LIT-547.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-483 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Ankur Kumar. *Agent Client Protocol (ACP) - Agentic AI Knowledge Base*. Publisher/platform: agentic-ai.readthedocs.io. Undated living knowledge-base documentation. Retrieved/checked 2026-10-19. Citation IDs: 4.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

This overview separates ACP editor communication from MCP tool discovery. It describes stdio, sessions, permission requests and content updates. It is a secondary overview, not a normative source for remote transport stability, model-context introspection or guaranteed structured-output callbacks.

### Checks, version and read scope

Overview, architecture, lifecycle, content and MCP comparison. Primary resolution: LIT-109, LIT-120, LIT-547.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-28 | ACP currently negotiates stable wire protocol 1, independently of schema/package release versions. | yes | LIT-516, LIT-109, LIT-517. README and v1 schema verify the distinction; unstable/v2 work is separately labelled. |
| GEM-CL-CAP-31 | ACP universally standardizes remote /acp POST/GET/DELETE, SSE and WebSockets today. | partly | LIT-514, LIT-515, LIT-524, LIT-547. Real proposal and implementations exist; remote work is still qualified. Copilot documents NDJSON TCP. |
| GEM-CL-CAP-71 | Direct API client tool loops and ACP-agent MCP attachment occupy different layers. | yes | LIT-503, LIT-109, LIT-120, LIT-550, LIT-111. The distinction is supported. Capability discovery does not itself grant tool execution rights. |
| GEM-CL-CAP-77 | An attached MCP submit tool can capture schema-validated structured output from an ACP agent. | partly | LIT-120, LIT-524, LIT-520, LIT-550. Feasible design inference. Validation protects accepted payloads, not invocation/completion; missing or repeated submission and authorization require explicit state. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Overview, architecture, lifecycle, content and MCP comparison. Primary resolution: LIT-109, LIT-120, LIT-547.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Agent Client Protocol (ACP) - Agentic AI Knowledge Base evidence within [[Provider capabilities]]. This overview separates ACP editor communication from MCP tool discovery.

### Ours vs theirs

It is a secondary overview, not a normative source for remote transport stability, model-context introspection or guaranteed structured-output callbacks. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It is a secondary overview, not a normative source for remote transport stability, model-context introspection or guaranteed structured-output callbacks.

Related source identities: [[acpndinitialization|LIT-109]], [[mcp2026discovery|LIT-111]], [[acp2026resume|LIT-120]], [[gem503-coco-ai-academic-cloud|LIT-503]], [[gem514-copilot-cli-acp-server-github-docs|LIT-514]], [[gem515-tracking-serve-acp-streamable-http-transport-implementation-statu|LIT-515]], [[gem516-github-agentclientprotocol-agent-client-protocol-a-protocol-for-c|LIT-516]], [[gem517-agent-client-protocol-changelog-md-at-main-agentclientprotocol-ag|LIT-517]], [[gem520-calum-murray|LIT-520]], [[gem524-introduction-agent-client-protocol|LIT-524]], [[gem547-streamable-http-websocket-transport|LIT-547]], [[gem550-lifecycle-mcp-revision-2025-11-25|LIT-550]].

## Gemini report attribution: LIT-605 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Ankur Kumar. Agent Client Protocol (ACP). Agentic AI Knowledge Base / Read the Docs. Undated living page; retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The overview describes ACP history and lifecycle in secondary form. Some capability examples differ from current normative names. The official versioned specification takes precedence.

### Checks, version and read scope

Overview, architecture and capability examples; compared with ACP v1.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-01 | ACP connects editors and agents; MCP connects agents to tools. August-2025 origin and co-governance are presented as one protocol fact. | LIT-580/605–607 support scope; exact founding/governance chronology was not independently resolved to an original announcement. | partly |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Overview, architecture and capability examples; compared with ACP v1.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Agent Client Protocol (ACP) - Agentic AI Knowledge Base evidence within [[Sessions caching and compaction]]. The official versioned specification takes precedence.

### Ours vs theirs

The official versioned specification takes precedence. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The official versioned specification takes precedence.

Related source identities: [[gem580-acp-v1-overview-and-transports|LIT-580]], [[gem524-introduction-agent-client-protocol|LIT-606]], [[gem607-acp-and-mcp-distinction|LIT-607]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
