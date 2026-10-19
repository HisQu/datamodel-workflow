---
key: "gem524-introduction-agent-client-protocol"
aliases: ["LIT-524", "LIT-606"]
lit_ids: ["LIT-524", "LIT-606"]
status: "skimmed"
read: "Overview, local/remote scenarios and text representation. Primary resolution: LIT-109, LIT-547."
evidence_scope: "Overview, local/remote scenarios and text representation. Primary resolution: LIT-109, LIT-547.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Introduction - Agent Client Protocol

**Agent Client Protocol contributors** | agentclientprotocol.com | year not recorded

**Full citation:** Agent Client Protocol contributors. *Introduction - Agent Client Protocol*. Publisher/platform: agentclientprotocol.com. Undated living Introduction. Retrieved/checked 2026-10-19. Citation IDs: 50.

No local open-access PDF recorded; this may be a document or software source. | https://agentclientprotocol.com/get-started/introduction

Key: `gem524-introduction-agent-client-protocol` | Area: `providers` | Type: `document`

LIT IDs: LIT-524, LIT-606

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The official introduction defines ACP's editor-agent role and Markdown-readable content. It says complete remote-agent support remains work in progress. It does not say every session edits a codebase or define a native structured-output callback contract.",
  "claims": "| GEM-CL-CAP-28 | ACP currently negotiates stable wire protocol 1, independently of schema/package release versions. | yes | LIT-516, LIT-109, LIT-517. README and v1 schema verify the distinction; unstable/v2 work is separately labelled. |\n| GEM-CL-CAP-31 | ACP universally standardizes remote /acp POST/GET/DELETE, SSE and WebSockets today. | partly | LIT-514, LIT-515, LIT-524, LIT-547. Real proposal and implementations exist; remote work is still qualified. Copilot documents NDJSON TCP. |\n| GEM-CL-CAP-77 | An attached MCP submit tool can capture schema-validated structured output from an ACP agent. | partly | LIT-120, LIT-524, LIT-520, LIT-550. Feasible design inference. Validation protects accepted payloads, not invocation/completion; missing or repeated submission and authorization require explicit state. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Overview, local/remote scenarios and text representation. Primary resolution: LIT-109, LIT-547.",
  "evidence_scope": "Overview, local/remote scenarios and text representation. Primary resolution: LIT-109, LIT-547.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-524 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Agent Client Protocol contributors. *Introduction - Agent Client Protocol*. Publisher/platform: agentclientprotocol.com. Undated living Introduction. Retrieved/checked 2026-10-19. Citation IDs: 50.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The official introduction defines ACP's editor-agent role and Markdown-readable content. It says complete remote-agent support remains work in progress. It does not say every session edits a codebase or define a native structured-output callback contract.

### Checks, version and read scope

Overview, local/remote scenarios and text representation. Primary resolution: LIT-109, LIT-547.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-28 | ACP currently negotiates stable wire protocol 1, independently of schema/package release versions. | yes | LIT-516, LIT-109, LIT-517. README and v1 schema verify the distinction; unstable/v2 work is separately labelled. |
| GEM-CL-CAP-31 | ACP universally standardizes remote /acp POST/GET/DELETE, SSE and WebSockets today. | partly | LIT-514, LIT-515, LIT-524, LIT-547. Real proposal and implementations exist; remote work is still qualified. Copilot documents NDJSON TCP. |
| GEM-CL-CAP-77 | An attached MCP submit tool can capture schema-validated structured output from an ACP agent. | partly | LIT-120, LIT-524, LIT-520, LIT-550. Feasible design inference. Validation protects accepted payloads, not invocation/completion; missing or repeated submission and authorization require explicit state. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Overview, local/remote scenarios and text representation. Primary resolution: LIT-109, LIT-547.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Introduction - Agent Client Protocol evidence within [[Provider capabilities]]. The official introduction defines ACP's editor-agent role and Markdown-readable content.

### Ours vs theirs

It does not say every session edits a codebase or define a native structured-output callback contract. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not say every session edits a codebase or define a native structured-output callback contract.

Related source identities: [[acpndinitialization|LIT-109]], [[acp2026resume|LIT-120]], [[gem514-copilot-cli-acp-server-github-docs|LIT-514]], [[gem515-tracking-serve-acp-streamable-http-transport-implementation-statu|LIT-515]], [[gem516-github-agentclientprotocol-agent-client-protocol-a-protocol-for-c|LIT-516]], [[gem517-agent-client-protocol-changelog-md-at-main-agentclientprotocol-ag|LIT-517]], [[gem520-calum-murray|LIT-520]], [[gem547-streamable-http-websocket-transport|LIT-547]], [[gem550-lifecycle-mcp-revision-2025-11-25|LIT-550]].

## Gemini report attribution: LIT-606 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Agent Client Protocol contributors. Introduction. Official ACP documentation. Undated living page; retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

ACP connects coding agents to editors and is suitable for local or remote integration. This broad scope does not turn every remote transport into a standardized v1 transport.

### Checks, version and read scope

Introduction and Why ACP sections.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-01 | ACP connects editors and agents; MCP connects agents to tools. August-2025 origin and co-governance are presented as one protocol fact. | LIT-580/605–607 support scope; exact founding/governance chronology was not independently resolved to an original announcement. | partly |

### Numbers and setup limits

This broad scope does not turn every remote transport into a standardized v1 transport.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Introduction - Agent Client Protocol evidence within [[Sessions caching and compaction]]. ACP connects coding agents to editors and is suitable for local or remote integration.

### Ours vs theirs

This broad scope does not turn every remote transport into a standardized v1 transport. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? This broad scope does not turn every remote transport into a standardized v1 transport.

Related source identities: [[gem580-acp-v1-overview-and-transports|LIT-580]], [[gem483-agent-client-protocol-acp-agentic-ai-knowledge-base|LIT-605]], [[gem607-acp-and-mcp-distinction|LIT-607]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
