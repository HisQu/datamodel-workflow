---
key: "gem516-github-agentclientprotocol-agent-client-protocol-a-protocol-for-c"
aliases: ["LIT-516"]
lit_ids: ["LIT-516"]
status: "skimmed"
read: "README versioning and schema definitions AgentCapabilities, SessionCapabilities, McpCapabilities, SessionUpdate, UsageUpdate and NewSessionRequest."
evidence_scope: "README versioning and schema definitions AgentCapabilities, SessionCapabilities, McpCapabilities, SessionUpdate, UsageUpdate and NewSessionRequest.; imported from the completed Gemini audit; no new primary reading by this integration."
relevance: "useful"
dmw: []
checked_date: "2026-10-19"
identity_verified: true
source_type: "document"
tags: ["providers"]
---
<!-- meta -->
# GitHub - agentclientprotocol/agent-client-protocol: A protocol for connecting any editor to any agent · GitHub

**Agent Client Protocol contributors** | github.com | year not recorded

**Full citation:** Agent Client Protocol contributors. *GitHub - agentclientprotocol/agent-client-protocol: A protocol for connecting any editor to any agent · GitHub*. Publisher/platform: github.com. GitHub main README and schema/v1/schema.json; undated moving artifacts; stable wire protocol 1. Retrieved/checked 2026-10-19. Citation IDs: 41.

No local open-access PDF recorded; this may be a document or software source. | https://github.com/agentclientprotocol/agent-client-protocol | https://raw.githubusercontent.com/agentclientprotocol/agent-client-protocol/main/schema/v1/schema.json

Key: `gem516-github-agentclientprotocol-agent-client-protocol-a-protocol-for-c` | Area: `providers` | Type: `document`

LIT IDs: LIT-516

Metadata checked: 2026-10-19 (not a reading status).

Recorded source review (copied as recorded; does not change note reading status):

```json
{
  "identity_verified": true,
  "summary": "The repository separates artifact releases from negotiated wire versions. Its current v1 schema defines capability defaults, optional session lifecycle objects and usage_update with used and size. Reading this schema directly corrects blanket unknown semantics, category assumptions and the claim that context size requires a model ID.",
  "claims": "| GEM-CL-CAP-28 | ACP currently negotiates stable wire protocol 1, independently of schema/package release versions. | yes | LIT-516, LIT-109, LIT-517. README and v1 schema verify the distinction; unstable/v2 work is separately labelled. |\n| GEM-CL-CAP-29 | ACP v1 load, resume, close and additional roots have distinct capability-gated semantics. | yes | LIT-120, LIT-516. Load replays; resume restores without that replay; close cancels/frees resources. Optional capability objects are not plain booleans. |\n| GEM-CL-CAP-30 | ACP baseline MCP stdio differs from optional HTTP/SSE support, and MCP lifecycle is revision-specific. | yes | LIT-109, LIT-120, LIT-550, LIT-111. Baseline/optional transports confirmed. DMW uses MCP 2025-11-25; modern 2026-07-28 uses different discovery. |\n| GEM-CL-CAP-33 | The report's update list is complete/current and suffices for a client. | partly | LIT-516, LIT-519, LIT-512. Core variants are real. The historical five-versus-eleven issue was fixed; current schema includes further variants. |\n| GEM-CL-CAP-38 | ACP cannot expose context capacity unless it exposes a model ID. | no | LIT-516. Optional usage_update directly supplies size and used. Neither model ID nor a model-name lookup is necessary for that evidence. |\n| GEM-CL-CAP-53 | Absence of evidence can never mean unsupported in a resolver. | no | LIT-109, LIT-516, LIT-096. ACP defines omission defaults; Gemini defines absent topK behavior. Source-specific rules take precedence over a slogan. |\n| GEM-CL-CAP-78 | Thinking chunks should be persisted as a step artifact by default. | not verifiable | LIT-516, LIT-545, LIT-542. This is policy advice without demonstrated DMW need; CN-5 currently drops thought chunks. |\n| GEM-CL-CAP-79 | The design guarantees self-healing operation for five years without code modifications. | not verifiable | LIT-488, LIT-525, LIT-516. Untested DMW prediction. New protocols, auth, shapes and semantics may need code changes. |",
  "support": "partly",
  "date_status": "Source dates and missing metadata remain exactly bounded by fullcitation; checked_date is retrieval/audit date, never publication date.",
  "status": "skimmed",
  "read": "README versioning and schema definitions AgentCapabilities, SessionCapabilities, McpCapabilities, SessionUpdate, UsageUpdate and NewSessionRequest.",
  "evidence_scope": "README versioning and schema definitions AgentCapabilities, SessionCapabilities, McpCapabilities, SessionUpdate, UsageUpdate and NewSessionRequest.; imported from the completed Gemini audit; no new primary reading by this integration."
}
```
<!-- /meta -->

## Gemini report attribution: LIT-516 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Agent Client Protocol contributors. *GitHub - agentclientprotocol/agent-client-protocol: A protocol for connecting any editor to any agent · GitHub*. Publisher/platform: github.com. GitHub main README and schema/v1/schema.json; undated moving artifacts; stable wire protocol 1. Retrieved/checked 2026-10-19. Citation IDs: 41.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The repository separates artifact releases from negotiated wire versions. Its current v1 schema defines capability defaults, optional session lifecycle objects and usage_update with used and size. Reading this schema directly corrects blanket unknown semantics, category assumptions and the claim that context size requires a model ID.

### Checks, version and read scope

README versioning and schema definitions AgentCapabilities, SessionCapabilities, McpCapabilities, SessionUpdate, UsageUpdate and NewSessionRequest.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-28 | ACP currently negotiates stable wire protocol 1, independently of schema/package release versions. | yes | LIT-516, LIT-109, LIT-517. README and v1 schema verify the distinction; unstable/v2 work is separately labelled. |
| GEM-CL-CAP-29 | ACP v1 load, resume, close and additional roots have distinct capability-gated semantics. | yes | LIT-120, LIT-516. Load replays; resume restores without that replay; close cancels/frees resources. Optional capability objects are not plain booleans. |
| GEM-CL-CAP-30 | ACP baseline MCP stdio differs from optional HTTP/SSE support, and MCP lifecycle is revision-specific. | yes | LIT-109, LIT-120, LIT-550, LIT-111. Baseline/optional transports confirmed. DMW uses MCP 2025-11-25; modern 2026-07-28 uses different discovery. |
| GEM-CL-CAP-33 | The report's update list is complete/current and suffices for a client. | partly | LIT-516, LIT-519, LIT-512. Core variants are real. The historical five-versus-eleven issue was fixed; current schema includes further variants. |
| GEM-CL-CAP-38 | ACP cannot expose context capacity unless it exposes a model ID. | no | LIT-516. Optional usage_update directly supplies size and used. Neither model ID nor a model-name lookup is necessary for that evidence. |
| GEM-CL-CAP-53 | Absence of evidence can never mean unsupported in a resolver. | no | LIT-109, LIT-516, LIT-096. ACP defines omission defaults; Gemini defines absent topK behavior. Source-specific rules take precedence over a slogan. |
| GEM-CL-CAP-78 | Thinking chunks should be persisted as a step artifact by default. | not verifiable | LIT-516, LIT-545, LIT-542. This is policy advice without demonstrated DMW need; CN-5 currently drops thought chunks. |
| GEM-CL-CAP-79 | The design guarantees self-healing operation for five years without code modifications. | not verifiable | LIT-488, LIT-525, LIT-516. Untested DMW prediction. New protocols, auth, shapes and semantics may need code changes. |

### Numbers and setup limits

Its current v1 schema defines capability defaults, optional session lifecycle objects and usage_update with used and size.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for GitHub - agentclientprotocol/agent-client-protocol: A protocol for connecting any editor to any agent · GitHub evidence within [[Provider capabilities]]. The repository separates artifact releases from negotiated wire versions.

### Ours vs theirs

Reading this schema directly corrects blanket unknown semantics, category assumptions and the claim that context size requires a model ID. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Reading this schema directly corrects blanket unknown semantics, category assumptions and the claim that context size requires a model ID.

Related source identities: [[google2026models|LIT-096]], [[acpndinitialization|LIT-109]], [[mcp2026discovery|LIT-111]], [[acp2026resume|LIT-120]], [[gem488-models-dev-api-routing-pricing-and-capability-checks-wavespeed-bl|LIT-488]], [[gem512-the-agent-client-protocol-overview|LIT-512]], [[gem517-agent-client-protocol-changelog-md-at-main-agentclientprotocol-ag|LIT-517]], [[gem519-docs-prompt-turn-page-lists-5-sessionupdate-variants-schema-v1-de|LIT-519]], [[gem525-auto-sync-new-models-day-0-launches-litellm|LIT-525]], [[gem542-thinking-controls-manual-budgets-and-migration|LIT-542]], [[gem545-gemini-thinking|LIT-545]], [[gem550-lifecycle-mcp-revision-2025-11-25|LIT-550]].

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
