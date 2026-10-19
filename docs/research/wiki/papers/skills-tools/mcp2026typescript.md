---
key: mcp2026typescript
aliases: ["LIT-069"]
lit_ids: ["LIT-069"]
status: skimmed
relevance: useful
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_documentation_cluster
tags: ["skills-tools"]
---
<!-- meta -->
# MCP TypeScript SDK

**Model Context Protocol TypeScript SDK contributors** · Model Context Protocol; exact revision retained in fullcitation · 2026

**Full citation:** Model Context Protocol TypeScript SDK contributors. *MCP TypeScript SDK*. Official GitHub repository and SDK documentation, **v2 stable line** and **v1 maintenance line**, living documentation retrieved 2026-10-19. The repository states v2 release date 2026-07-27. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source.**

Primary evidence: [source 1](https://github.com/modelcontextprotocol/typescript-sdk) · [source 2](https://ts.sdk.modelcontextprotocol.io/v2/) · [source 3](https://ts.sdk.modelcontextprotocol.io/)

Stable key: `mcp2026typescript` · LIT aliases: LIT-069 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-069 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-069--official-mcp-typescript-sdk). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Model Context Protocol TypeScript SDK contributors. *MCP TypeScript SDK*. Official GitHub repository and SDK documentation, **v2 stable line** and **v1 maintenance line**, living documentation retrieved 2026-10-19. The repository states v2 release date 2026-07-27. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source.**

- **C-SKILL-020 — yes:** Supplemental check: choosing an “official MCP SDK” without choosing its major version is insufficient for DMW interoperability. No exact latest patch release was claimed or verified here.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The official repository identifies v2 as the stable implementation of MCP 2026-07-28, with separate client and server packages. The v1 documentation identifies its supported specification as up to 2025-11-25 and says the newer revision will not be added to v1. SDK identity therefore needs both package version and protocol target. Neither SDK is a code sandbox. [Repository](https://github.com/modelcontextprotocol/typescript-sdk), [v1 docs](https://ts.sdk.modelcontextprotocol.io/)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

The v1 documentation identifies its supported specification as up to 2025-11-25 and says the newer revision will not be added to v1.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-07 · SDK selection — new idea not yet covered at this version detail.** DMW's server intentionally uses no MCP library; its connector/tests use an SDK. **Suggestion:** pin and record the exact SDK major/patch and negotiated protocol in interoperability tests; use official SDK clients without assuming that newest SDK means unchanged wire behavior. [As built in M3](../../../../components/mcp-endpoint.md#as-built-in-m3), [Connector CN-7](../../../../components/connector.md#cn-7--dmws-tools-for-the-agent-scoped-to-one-thread), LIT-069 and LIT-070.

## Open questions

Evidence gap: The v1 documentation identifies its supported specification as up to 2025-11-25 and says the newer revision will not be added to v1.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
