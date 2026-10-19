---
key: mcp2026toolrevisions
aliases: ["LIT-066"]
lit_ids: ["LIT-066"]
status: skimmed
relevance: core
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard_cluster
tags: ["skills-tools"]
---
<!-- meta -->
# Tools

**Model Context Protocol maintainers** · Model Context Protocol; exact revision retained in fullcitation · 2026

**Full citation:** Model Context Protocol maintainers. *Tools*. MCP specification revisions **2026-07-28** and **2025-11-25**. Model Context Protocol, 2026 and 2025; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) · [source 2](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)

Stable key: `mcp2026toolrevisions` · LIT aliases: LIT-066 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-066 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-066--mcp-tool-schemas-results-and-controls). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Model Context Protocol maintainers. *Tools*. MCP specification revisions **2026-07-28** and **2025-11-25**. Model Context Protocol, 2026 and 2025; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-013 — yes:** The report correctly identifies `inputSchema`, optional `outputSchema`, `structuredContent`, and the 2020-12 default.
- **C-SKILL-014 — yes:** Non-object structured results are allowed in the cited 2026 revision. Object envelopes are a sensible compatibility choice for DMW's documented 2025 endpoint.
- **C-SKILL-015 — yes:** Server input validation, access control, rate limiting and output sanitization are MUSTs. Sensitive-operation confirmation, result validation, timeouts and audit logging are client SHOULDs.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Both revisions define schema-based inputs and optional output schemas. The newer text permits any JSON value as structured content; the older text requires an object. Both require conforming structured results when an output schema exists and recommend client validation. Tool annotations are untrusted unless their server is trusted. The specification assigns concrete obligations to servers and recommendations to clients; it does not supply a sandbox implementation. [2026 tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), [2025 tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

The specification assigns concrete obligations to servers and recommendations to clients; it does not supply a sandbox implementation. [2026 tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), [2025 tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-04 · Internal tool contract — design differs.** The report proposes `tool.json`, JSON Schema and multi-file artifacts; P-2 specifies one script with a TOML header and closed value kinds. **Suggestion:** derive any MCP schemas from the approved DMW interface first; treat a new manifest or multi-file item format as a separate proposal for Johannes. [P-2](../../../../components/processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface), [Content D-3](../../../../components/content.md#d-3--items-files-and-stable-ids), LIT-066 and LIT-068.

- **REC-SKILL-06 · Output envelopes — agrees with the design.** DMW emits structured objects plus serialized text, which suits its older protocol target and the report's compatibility preference. **Suggestion:** retain bounded object envelopes and validate successful results and errors against their respective contracts. [MCP tools](../../../../components/mcp-endpoint.md#tools), [Errors](../../../../components/mcp-endpoint.md#errors), LIT-066.

## Open questions

Evidence gap: The specification assigns concrete obligations to servers and recommendations to clients; it does not supply a sandbox implementation. [2026 tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), [2025 tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-066 · Ontology lookup

[[Gemini Ontology lookup]] · [Completed source audit](../../../literature/gemini/ontology-lookup.md) · [Captured report](../../../2026-10-20-gemini/agentic-ontology-lookup.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Reuse LIT-066 in ../agent-skills-mcp-and-sandboxing.md: Model Context Protocol maintainers. Tools, revisions 2026-07-28 and 2025-11-25. Official versioned specifications, retrieved 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The revision exists. Naming rules use SHOULD and do not require onto_ or snake_case. Uniqueness is server-scoped, so a common prefix cannot ensure cross-server disambiguation. Protocol support for structured results does not define ontology semantics or DMW’s tool count.

### Checks, version and read scope

Exact cited revision reopened; tool-name and structured-result sections read.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Verdict | Correction / evidence limit | Sources |
|---|---|---|---|
| <a id="gem-cl-onto-057"></a>GEM-CL-ONTO-057 | **not verifiable** | Seven tools, an onto_ namespace and every listed field/default/cap are design proposals, not an empirically optimal suite. | [LIT-180](https://openreview.net/pdf?id=7MVoH9Y3mi), [LIT-205](https://www.reddit.com/r/mcp/comments/1ooqeqy/mcp_tool_descriptions_best_practices/), [LIT-066](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) |
| <a id="gem-cl-onto-091"></a>GEM-CL-ONTO-091 | **partly** | MCP naming advice says SHOULD, allows several ASCII punctuation characters, and scopes uniqueness to a server. It does not require snake_case or collision-proof onto_ prefixes. | [LIT-066](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) |
| <a id="gem-cl-onto-092"></a>GEM-CL-ONTO-092 | **yes** | The cited MCP revision supports declared input schemas, optional output schemas and structured results. DMW separately requires both schemas under its older protocol. | [LIT-066](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) |
| <a id="gem-cl-onto-097"></a>GEM-CL-ONTO-097 | **not verifiable** | A verification-token commit lock and queue behavior are proposed server contracts, not existing DMW behavior demonstrated by MCP or these projects. | [LIT-066](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), [LIT-228](https://github.com/fabio-rovai/open-ontologies) |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Exact cited revision reopened; tool-name and structured-result sections read.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Tools evidence within [[Ontology lookup]]. Protocol support for structured results does not define ontology semantics or DMW’s tool count.

### Ours vs theirs

Naming rules use SHOULD and do not require onto_ or snake_case. Uniqueness is server-scoped, so a common prefix cannot ensure cross-server disambiguation. Protocol support for structured results does not define ontology semantics or DMW’s tool count. The report-level comparison and advisory recommendations are in [[Gemini Ontology lookup]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Naming rules use SHOULD and do not require onto_ or snake_case. Uniqueness is server-scoped, so a common prefix cannot ensure cross-server disambiguation. Protocol support for structured results does not define ontology semantics or DMW’s tool count.

Related source identities: [[gem180-agentic-tool-knowledge-graphs|LIT-180]], [[gem205-tool-description-forum-post|LIT-205]], [[gem228-open-ontologies-official-implementation|LIT-228]].

## Gemini report attribution: LIT-066 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** MCP maintainers. Tools. Revision 2025-11-25, retrieved 2026-10-19. [Source](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Input/output schemas and advisory annotations for DMW’s stated revision.

### Checks, version and read scope

Input/output schemas and advisory annotations for DMW’s stated revision.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-18 — yes.** *Section 1: ACP client-to-agent direction differs from MCP host/client-to-tool-server direction.* Official ACP overview/schema and MCP tools support this separation; LIT-395, LIT-397 and LIT-066.
- **GEM-CL-SKILL-58 — yes.** *Section 3: MCP tools have schema inputs, optional output schemas and advisory annotations.* LIT-066 verifies these fields for DMW’s 2025-11-25 revision. It does not make annotations enforced OS policy.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Input/output schemas and advisory annotations for DMW’s stated revision.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Tools evidence within [[Skills MCP and sandboxing]]. Input/output schemas and advisory annotations for DMW’s stated revision.

### Ours vs theirs

Input/output schemas and advisory annotations for DMW’s stated revision. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Input/output schemas and advisory annotations for DMW’s stated revision.

Related source identities: [[gem395-overview-agent-client-protocol|LIT-395]], [[gem397-schema-agent-client-protocol|LIT-397]].
