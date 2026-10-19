---
key: "gem520-calum-murray"
aliases: ["LIT-520"]
lit_ids: ["LIT-520"]
status: "skimmed"
read: "Introduction and ACP architecture. Primary resolution: LIT-480, LIT-109."
evidence_scope: "Introduction and ACP architecture. Primary resolution: LIT-480, LIT-109.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# Calum Murray

**Calum Murray** | www.calummurray.ca | 2026

**Full citation:** Calum Murray. *Calum Murray*. Publisher/platform: www.calummurray.ca. A Developer's Intro to the Agent Client Protocol (ACP), personal technical blog, 2026-02-05. Retrieved/checked 2026-10-19. Citation IDs: 46.

No local open-access PDF recorded; this may be a document or software source. | https://www.calummurray.ca/blog/intro-to-acp

Key: `gem520-calum-murray` | Area: `providers` | Type: `document`

LIT IDs: LIT-520

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "version_date": "2026-02-05",
  "identity_verified": true,
  "summary": "The article explains the many-client/many-agent integration problem and ACP's layer relative to MCP and A2A. It is an introduction. It does not define the report's output callback protocol or prove an injected submit tool will be invoked. Its September launch description differs from Zed's August news.",
  "claims": "| GEM-CL-CAP-28 | ACP currently negotiates stable wire protocol 1, independently of schema/package release versions. | yes | LIT-516, LIT-109, LIT-517. README and v1 schema verify the distinction; unstable/v2 work is separately labelled. |\n| GEM-CL-CAP-71 | Direct API client tool loops and ACP-agent MCP attachment occupy different layers. | yes | LIT-503, LIT-109, LIT-120, LIT-550, LIT-111. The distinction is supported. Capability discovery does not itself grant tool execution rights. |\n| GEM-CL-CAP-77 | An attached MCP submit tool can capture schema-validated structured output from an ACP agent. | partly | LIT-120, LIT-524, LIT-520, LIT-550. Feasible design inference. Validation protects accepted payloads, not invocation/completion; missing or repeated submission and authorization require explicit state. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "Introduction and ACP architecture. Primary resolution: LIT-480, LIT-109.",
  "evidence_scope": "Introduction and ACP architecture. Primary resolution: LIT-480, LIT-109.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-520 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Calum Murray. *Calum Murray*. Publisher/platform: www.calummurray.ca. A Developer's Intro to the Agent Client Protocol (ACP), personal technical blog, 2026-02-05. Retrieved/checked 2026-10-19. Citation IDs: 46.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The article explains the many-client/many-agent integration problem and ACP's layer relative to MCP and A2A. It is an introduction. It does not define the report's output callback protocol or prove an injected submit tool will be invoked. Its September launch description differs from Zed's August news.

### Checks, version and read scope

Introduction and ACP architecture. Primary resolution: LIT-480, LIT-109.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-28 | ACP currently negotiates stable wire protocol 1, independently of schema/package release versions. | yes | LIT-516, LIT-109, LIT-517. README and v1 schema verify the distinction; unstable/v2 work is separately labelled. |
| GEM-CL-CAP-71 | Direct API client tool loops and ACP-agent MCP attachment occupy different layers. | yes | LIT-503, LIT-109, LIT-120, LIT-550, LIT-111. The distinction is supported. Capability discovery does not itself grant tool execution rights. |
| GEM-CL-CAP-77 | An attached MCP submit tool can capture schema-validated structured output from an ACP agent. | partly | LIT-120, LIT-524, LIT-520, LIT-550. Feasible design inference. Validation protects accepted payloads, not invocation/completion; missing or repeated submission and authorization require explicit state. |

### Numbers and setup limits

The article explains the many-client/many-agent integration problem and ACP's layer relative to MCP and A2A.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Calum Murray evidence within [[Provider capabilities]]. It does not define the report's output callback protocol or prove an injected submit tool will be invoked.

### Ours vs theirs

It does not define the report's output callback protocol or prove an injected submit tool will be invoked. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not define the report's output callback protocol or prove an injected submit tool will be invoked.

Related source identities: [[acpndinitialization|LIT-109]], [[mcp2026discovery|LIT-111]], [[acp2026resume|LIT-120]], [[gem480-zed-agent-client-protocol|LIT-480]], [[gem503-coco-ai-academic-cloud|LIT-503]], [[gem516-github-agentclientprotocol-agent-client-protocol-a-protocol-for-c|LIT-516]], [[gem517-agent-client-protocol-changelog-md-at-main-agentclientprotocol-ag|LIT-517]], [[gem524-introduction-agent-client-protocol|LIT-524]], [[gem550-lifecycle-mcp-revision-2025-11-25|LIT-550]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
