---
key: mcp2026discovery
aliases: ["LIT-111"]
lit_ids: ["LIT-111"]
status: skimmed
relevance: useful
dmw: ["CAP-1", "CAP-2", "CAP-3", "CAP-4", "CAP-5"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard_cluster
tags: ["capabilities"]
---
<!-- meta -->
# Tools / Versioning and Compatibility

**Model Context Protocol contributors** · Model Context Protocol; exact revision retained in fullcitation · 2026

**Full citation:** Model Context Protocol contributors. *Tools*; *Versioning and Compatibility*. Model Context Protocol specification, revision 2026-07-28, retrieved 2026-10-19.

Primary evidence: [source 1](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) · [source 2](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning)

Stable key: `mcp2026discovery` · LIT aliases: LIT-111 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-111 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-111--mcp-tool-discovery-versioned). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **no**. Audit checked: **2026-10-19**.

**Audit citation:** Model Context Protocol contributors. *Tools*; *Versioning and Compatibility*. Model Context Protocol specification, revision 2026-07-28, retrieved 2026-10-19.

**C-111, attributed report claims:** The official comparison describes MCP discovery as “Initialize/Capabilities” while calling 2026-07-28 current elsewhere. **Support: no for that current-version discovery description. Identity/URL: verified. Checked: 2026-10-19.** `tools/list` and its schemas are real; combining the old handshake with the new revision is the error. This is not a request to upgrade DMW automatically.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Tool listing supplies available external actions and JSON Schemas. It does not report the native function-calling ability of the model behind an agent. In this protocol revision discovery uses `server/discover` and per-request version/capability metadata; the initialize handshake has been removed. Earlier revisions have different lifecycle rules. DMW's supplied MCP component document explicitly uses 2025-11-25.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

It does not report the native function-calling ability of the model behind an agent. Earlier revisions have different lifecycle rules. DMW's supplied MCP component document explicitly uses 2025-11-25.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-17 — Agent skills and MCP tools. Agrees with the design.** P-8–P-10 and ADR-0016 already version skill instructions separately from tools and native delivery. Suggestion: retain that separation; use real ACP/config evidence for agent controls and DMW's allowed skill set for skill availability, rather than inventing a universal model `skills[]` contract. Evidence: LIT-109–LIT-111.

- **REC-CAP-18 — Pin protocol semantics. Agrees with the design's version pin; correct the report.** The MCP component specifies 2025-11-25; the report mixes its handshake with 2026-07-28 changes. Suggestion: document the selected revision per adapter and assess any upgrade separately, including `server/discover`, before changing endpoint behavior. Evidence: LIT-111–LIT-112. Sampling deprecation does not require changing DMW's already sampling-free MVP.

## Open questions

Evidence gap: It does not report the native function-calling ability of the model behind an agent. Earlier revisions have different lifecycle rules. DMW's supplied MCP component document explicitly uses 2025-11-25.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-111 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Model Context Protocol contributors. *Versioning and Compatibility, MCP 2026-07-28*. Publisher/platform: modelcontextprotocol.io. Versioned specification 2026-07-28; reused original source cluster. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The revision describes modern per-request protocol metadata and server/discover, and separately describes legacy initialization. This is a comparison source. It does not authorize upgrading DMW's pinned 2025-11-25 endpoint.

### Checks, version and read scope

** Modern/legacy distinction and negotiation.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-30 | ACP baseline MCP stdio differs from optional HTTP/SSE support, and MCP lifecycle is revision-specific. | yes | LIT-109, LIT-120, LIT-550, LIT-111. Baseline/optional transports confirmed. DMW uses MCP 2025-11-25; modern 2026-07-28 uses different discovery. |
| GEM-CL-CAP-71 | Direct API client tool loops and ACP-agent MCP attachment occupy different layers. | yes | LIT-503, LIT-109, LIT-120, LIT-550, LIT-111. The distinction is supported. Capability discovery does not itself grant tool execution rights. |

### Numbers and setup limits

It does not authorize upgrading DMW's pinned 2025-11-25 endpoint.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Tools / Versioning and Compatibility evidence within [[Provider capabilities]]. The revision describes modern per-request protocol metadata and server/discover, and separately describes legacy initialization. It does not authorize upgrading DMW's pinned 2025-11-25 endpoint.

### Ours vs theirs

It does not authorize upgrading DMW's pinned 2025-11-25 endpoint. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not authorize upgrading DMW's pinned 2025-11-25 endpoint.

Related source identities: [[acpndinitialization|LIT-109]], [[acp2026resume|LIT-120]], [[gem503-coco-ai-academic-cloud|LIT-503]], [[gem550-lifecycle-mcp-revision-2025-11-25|LIT-550]].
