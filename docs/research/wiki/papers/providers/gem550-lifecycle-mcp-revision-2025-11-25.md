---
key: "gem550-lifecycle-mcp-revision-2025-11-25"
aliases: ["LIT-550"]
lit_ids: ["LIT-550"]
status: "skimmed"
read: "** Initialization and capability negotiation."
evidence_scope: "** Initialization and capability negotiation.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Lifecycle, MCP revision 2025-11-25

**Model Context Protocol contributors** | modelcontextprotocol.io | 2025

**Full citation:** Model Context Protocol contributors. *Lifecycle, MCP revision 2025-11-25*. Publisher/platform: modelcontextprotocol.io. Versioned specification revision 2025-11-25; retrieved 2026-10-19. Retrieved/checked 2026-10-19.

No local open-access PDF recorded; this may be a document or software source. | https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle

Key: `gem550-lifecycle-mcp-revision-2025-11-25` | Area: `providers` | Type: `document`

LIT IDs: LIT-550

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2025-11-25",
  "identity_verified": true,
  "summary": "The pinned legacy revision requires initialization and capability negotiation. DMW explicitly targets this revision. Later MCP discovery rules differ. The report must name the revision instead of treating ACP initialization and all MCP lifecycles as one current contract.",
  "claims": "| GEM-CL-CAP-30 | ACP baseline MCP stdio differs from optional HTTP/SSE support, and MCP lifecycle is revision-specific. | yes | LIT-109, LIT-120, LIT-550, LIT-111. Baseline/optional transports confirmed. DMW uses MCP 2025-11-25; modern 2026-07-28 uses different discovery. |\n| GEM-CL-CAP-71 | Direct API client tool loops and ACP-agent MCP attachment occupy different layers. | yes | LIT-503, LIT-109, LIT-120, LIT-550, LIT-111. The distinction is supported. Capability discovery does not itself grant tool execution rights. |\n| GEM-CL-CAP-77 | An attached MCP submit tool can capture schema-validated structured output from an ACP agent. | partly | LIT-120, LIT-524, LIT-520, LIT-550. Feasible design inference. Validation protects accepted payloads, not invocation/completion; missing or repeated submission and authorization require explicit state. |",
  "support": "yes",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "** Initialization and capability negotiation.",
  "evidence_scope": "** Initialization and capability negotiation.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-550 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Model Context Protocol contributors. *Lifecycle, MCP revision 2025-11-25*. Publisher/platform: modelcontextprotocol.io. Versioned specification revision 2025-11-25; retrieved 2026-10-19. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The pinned legacy revision requires initialization and capability negotiation. DMW explicitly targets this revision. Later MCP discovery rules differ. The report must name the revision instead of treating ACP initialization and all MCP lifecycles as one current contract.

### Checks, version and read scope

** Initialization and capability negotiation.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-30 | ACP baseline MCP stdio differs from optional HTTP/SSE support, and MCP lifecycle is revision-specific. | yes | LIT-109, LIT-120, LIT-550, LIT-111. Baseline/optional transports confirmed. DMW uses MCP 2025-11-25; modern 2026-07-28 uses different discovery. |
| GEM-CL-CAP-71 | Direct API client tool loops and ACP-agent MCP attachment occupy different layers. | yes | LIT-503, LIT-109, LIT-120, LIT-550, LIT-111. The distinction is supported. Capability discovery does not itself grant tool execution rights. |
| GEM-CL-CAP-77 | An attached MCP submit tool can capture schema-validated structured output from an ACP agent. | partly | LIT-120, LIT-524, LIT-520, LIT-550. Feasible design inference. Validation protects accepted payloads, not invocation/completion; missing or repeated submission and authorization require explicit state. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is ** Initialization and capability negotiation.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Lifecycle, MCP revision 2025-11-25 evidence within [[Provider capabilities]]. DMW explicitly targets this revision.

### Ours vs theirs

The pinned legacy revision requires initialization and capability negotiation. The report must name the revision instead of treating ACP initialization and all MCP lifecycles as one current contract. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The pinned legacy revision requires initialization and capability negotiation. The report must name the revision instead of treating ACP initialization and all MCP lifecycles as one current contract.

Related source identities: [[acpndinitialization|LIT-109]], [[mcp2026discovery|LIT-111]], [[acp2026resume|LIT-120]], [[gem503-coco-ai-academic-cloud|LIT-503]], [[gem520-calum-murray|LIT-520]], [[gem524-introduction-agent-client-protocol|LIT-524]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
