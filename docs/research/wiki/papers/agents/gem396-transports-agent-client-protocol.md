---
key: "gem396-transports-agent-client-protocol"
aliases: ["LIT-396"]
lit_ids: ["LIT-396"]
status: "skimmed"
read: "stdio transport requirements read."
evidence_scope: "stdio transport requirements read.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["agents"]
---
<!-- meta -->
# Transports - Agent Client Protocol

**Agent Client Protocol contributors** | Agent Client Protocol, v1 living specification | year not recorded

**Full citation:** Agent Client Protocol contributors. *Transports - Agent Client Protocol*. Agent Client Protocol, v1 living specification; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://agentclientprotocol.com/protocol/v1/transports>. Citation **20**.

No local open-access PDF recorded; this may be a document or software source. | https://agentclientprotocol.com/protocol/v1/transports

Key: `gem396-transports-agent-client-protocol` | Area: `agents` | Type: `document`

LIT IDs: LIT-396

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The transport specification requires UTF-8 JSON-RPC messages separated by newlines and reserves stdout for protocol traffic. Logging can use stderr. Escaped newline characters inside JSON strings are distinct from raw newline framing.",
  "claims": "- **GEM-CL-SKILL-20 — yes.** *Section 1: ACP stdio is UTF-8 newline-delimited JSON-RPC with diagnostics on stderr.* LIT-396 directly specifies this framing. Embedded newlines refers to raw framing, not escaped JSON string content.",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "stdio transport requirements read.",
  "evidence_scope": "stdio transport requirements read.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-396 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Agent Client Protocol contributors. *Transports - Agent Client Protocol*. Agent Client Protocol, v1 living specification; retrieved 2026-10-19. **Identity: verified. Source support: yes. Checked: 2026-10-19.** Working evidence URL: <https://agentclientprotocol.com/protocol/v1/transports>. Citation **20**.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The transport specification requires UTF-8 JSON-RPC messages separated by newlines and reserves stdout for protocol traffic. Logging can use stderr. Escaped newline characters inside JSON strings are distinct from raw newline framing.

### Checks, version and read scope

stdio transport requirements read.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-20 — yes.** *Section 1: ACP stdio is UTF-8 newline-delimited JSON-RPC with diagnostics on stderr.* LIT-396 directly specifies this framing. Embedded newlines refers to raw framing, not escaped JSON string content.

### Numbers and setup limits

The transport specification requires UTF-8 JSON-RPC messages separated by newlines and reserves stdout for protocol traffic.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Transports - Agent Client Protocol evidence within [[Skills MCP and sandboxing]]. The transport specification requires UTF-8 JSON-RPC messages separated by newlines and reserves stdout for protocol traffic.

### Ours vs theirs

The transport specification requires UTF-8 JSON-RPC messages separated by newlines and reserves stdout for protocol traffic. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The transport specification requires UTF-8 JSON-RPC messages separated by newlines and reserves stdout for protocol traffic.


[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
