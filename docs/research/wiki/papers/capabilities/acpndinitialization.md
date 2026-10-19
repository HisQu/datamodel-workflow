---
key: acpndinitialization
aliases: ["LIT-109"]
lit_ids: ["LIT-109"]
status: skimmed
relevance: core
dmw: ["CAP-1", "CAP-2", "CAP-3", "CAP-4", "CAP-5"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard
tags: ["capabilities"]
---
<!-- meta -->
# Initialization

**Agent Client Protocol contributors** · Agent Client Protocol; exact draft/completed status retained in fullcitation · undated / unknown

**Full citation:** Agent Client Protocol contributors. *Initialization*. Agent Client Protocol specification, v1 living documentation, retrieved 2026-10-19. No independent publication date established.

Primary evidence: [source 1](https://agentclientprotocol.com/protocol/v1/initialization)

Stable key: `acpndinitialization` · LIT aliases: LIT-109 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-109 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-109--acp-initialization-and-capability-defaults). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Agent Client Protocol contributors. *Initialization*. Agent Client Protocol specification, v1 living documentation, retrieved 2026-10-19. No independent publication date established.

**C-109, attributed report claims:** The ACP subsection correctly describes image/audio/embedded-context prompts and MCP transport reporting. The opening/schema sections also say an absent field must never mean false. **Support: partly. Identity/URL: verified. Checked: 2026-10-19.** The advertised features are supported. The unconditional absence rule conflicts with ACP's explicit unsupported default. Apply “unknown” where the source contract leaves a fact unspecified, not where that contract defines a default.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Initialization advertises agent identity, prompt types and MCP transports, rather than a full base-model catalogue. It supports extension metadata. The specification explicitly defines omitted initialize-request capabilities as unsupported. SSE transport is marked deprecated. These protocol defaults are semantic evidence and must survive normalization; lack of generic model metadata has a different meaning.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

Initialization advertises agent identity, prompt types and MCP transports, rather than a full base-model catalogue. These protocol defaults are semantic evidence and must survive normalization; lack of generic model metadata has a different meaning.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-05 — Missing values and protocol defaults. Agrees with the design, with a report correction.** Unknown model facts must stay unknown, but ACP defines some omitted capabilities as unsupported and Gemini defines omitted-field behavior. Suggestion: let each versioned adapter apply documented defaults with evidence; never apply a blanket absent-to-false or absent-to-unknown conversion. Evidence: LIT-096, LIT-109.

- **REC-CAP-07 — Richer feature semantics. Design differs (how).** CAP-5 uses scalar equality/minimum requirements, and its generic `tools` rule does not express provider tools, native schema guarantees, parallel calls, reasoning control or conditional API support. Suggestion: add only the namespaced distinctions needed by real steps, preserving operation and constraints rather than adopting the report's entire nested schema at once. Evidence: LIT-092, LIT-094, LIT-106–LIT-110.

- **REC-CAP-17 — Agent skills and MCP tools. Agrees with the design.** P-8–P-10 and ADR-0016 already version skill instructions separately from tools and native delivery. Suggestion: retain that separation; use real ACP/config evidence for agent controls and DMW's allowed skill set for skill availability, rather than inventing a universal model `skills[]` contract. Evidence: LIT-109–LIT-111.

## Open questions

Evidence gap: Initialization advertises agent identity, prompt types and MCP transports, rather than a full base-model catalogue. These protocol defaults are semantic evidence and must survive normalization; lack of generic model metadata has a different meaning.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-109 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Agent Client Protocol contributors. *Initialization, ACP v1*. Publisher/platform: agentclientprotocol.com. Undated living v1 specification; reused original source. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The handshake negotiates protocol version, identity, capabilities and authentication. Capability omissions have specified defaults. MCP stdio support is baseline; optional transports must be advertised. This directly limits the report's rule that absence can never be negative evidence.

### Checks, version and read scope

** Version negotiation, capability defaults and MCP capabilities.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-28 | ACP currently negotiates stable wire protocol 1, independently of schema/package release versions. | yes | LIT-516, LIT-109, LIT-517. README and v1 schema verify the distinction; unstable/v2 work is separately labelled. |
| GEM-CL-CAP-30 | ACP baseline MCP stdio differs from optional HTTP/SSE support, and MCP lifecycle is revision-specific. | yes | LIT-109, LIT-120, LIT-550, LIT-111. Baseline/optional transports confirmed. DMW uses MCP 2025-11-25; modern 2026-07-28 uses different discovery. |
| GEM-CL-CAP-53 | Absence of evidence can never mean unsupported in a resolver. | no | LIT-109, LIT-516, LIT-096. ACP defines omission defaults; Gemini defines absent topK behavior. Source-specific rules take precedence over a slogan. |
| GEM-CL-CAP-71 | Direct API client tool loops and ACP-agent MCP attachment occupy different layers. | yes | LIT-503, LIT-109, LIT-120, LIT-550, LIT-111. The distinction is supported. Capability discovery does not itself grant tool execution rights. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is ** Version negotiation, capability defaults and MCP capabilities.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Initialization evidence within [[Provider capabilities]]. The handshake negotiates protocol version, identity, capabilities and authentication.

### Ours vs theirs

MCP stdio support is baseline; optional transports must be advertised. This directly limits the report's rule that absence can never be negative evidence. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? MCP stdio support is baseline; optional transports must be advertised. This directly limits the report's rule that absence can never be negative evidence.

Related source identities: [[google2026models|LIT-096]], [[mcp2026discovery|LIT-111]], [[acp2026resume|LIT-120]], [[gem503-coco-ai-academic-cloud|LIT-503]], [[gem516-github-agentclientprotocol-agent-client-protocol-a-protocol-for-c|LIT-516]], [[gem517-agent-client-protocol-changelog-md-at-main-agentclientprotocol-ag|LIT-517]], [[gem550-lifecycle-mcp-revision-2025-11-25|LIT-550]].
