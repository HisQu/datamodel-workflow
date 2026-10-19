---
key: "gem580-acp-v1-overview-and-transports"
aliases: ["LIT-580"]
lit_ids: ["LIT-580"]
status: "skimmed"
read: "Overview: methods and argument requirements; Transports: stdio and draft HTTP."
evidence_scope: "Overview: methods and argument requirements; Transports: stdio and draft HTTP.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "mixed_source_cluster"
tags: ["runtime"]
---
<!-- meta -->
# Overview; Transports

**Agent Client Protocol contributors** | ACP v1 specification | year not recorded

**Full citation:** Agent Client Protocol contributors. Overview; Transports. ACP v1 specification. Undated living documents; retrieved 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://agentclientprotocol.com/protocol/v1/overview | https://agentclientprotocol.com/protocol/v1/transports

Key: `gem580-acp-v1-overview-and-transports` | Area: `runtime` | Type: `mixed_source_cluster`

LIT IDs: LIT-580

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "ACP defines bidirectional JSON-RPC and capability negotiation. Its standard local transport is stdio. Streamable HTTP is still a draft. Custom transports are possible.",
  "claims": "| GEM-CL-SESSION-01 | ACP connects editors and agents; MCP connects agents to tools. August-2025 origin and co-governance are presented as one protocol fact. | LIT-580/605–607 support scope; exact founding/governance chronology was not independently resolved to an original announcement. | partly |\n| GEM-CL-SESSION-02 | initialize uses client fileSystem and permission requests arrive as ordinary session/update messages. | LIT-580 and v1 overview use fs.readTextFile/fs.writeTextFile; session/request_permission is a separate method. | no |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Overview: methods and argument requirements; Transports: stdio and draft HTTP.",
  "evidence_scope": "Overview: methods and argument requirements; Transports: stdio and draft HTTP.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-580 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Agent Client Protocol contributors. Overview; Transports. ACP v1 specification. Undated living documents; retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

ACP defines bidirectional JSON-RPC and capability negotiation. Its standard local transport is stdio. Streamable HTTP is still a draft. Custom transports are possible.

### Checks, version and read scope

Overview: methods and argument requirements; Transports: stdio and draft HTTP.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-01 | ACP connects editors and agents; MCP connects agents to tools. August-2025 origin and co-governance are presented as one protocol fact. | LIT-580/605–607 support scope; exact founding/governance chronology was not independently resolved to an original announcement. | partly |
| GEM-CL-SESSION-02 | initialize uses client fileSystem and permission requests arrive as ordinary session/update messages. | LIT-580 and v1 overview use fs.readTextFile/fs.writeTextFile; session/request_permission is a separate method. | no |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Overview: methods and argument requirements; Transports: stdio and draft HTTP.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Overview; Transports evidence within [[Sessions caching and compaction]]. ACP defines bidirectional JSON-RPC and capability negotiation.

### Ours vs theirs

Custom transports are possible. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Custom transports are possible.

Related source identities: [[gem483-agent-client-protocol-acp-agentic-ai-knowledge-base|LIT-605]], [[gem524-introduction-agent-client-protocol|LIT-606]], [[gem607-acp-and-mcp-distinction|LIT-607]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
