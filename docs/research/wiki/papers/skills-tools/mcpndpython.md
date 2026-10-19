---
key: mcpndpython
aliases: ["LIT-070"]
lit_ids: ["LIT-070"]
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
# MCP Python SDK / Protocol versions

**Model Context Protocol Python SDK contributors** · Model Context Protocol; exact revision retained in fullcitation · undated / unknown

**Full citation:** Model Context Protocol Python SDK contributors. *MCP Python SDK* and *Protocol versions*. Official repository and documentation, **v2 stable line**, undated living documentation retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source.**

Primary evidence: [source 1](https://github.com/modelcontextprotocol/python-sdk) · [source 2](https://py.sdk.modelcontextprotocol.io/) · [source 3](https://py.sdk.modelcontextprotocol.io/protocol-versions/)

Stable key: `mcpndpython` · LIT aliases: LIT-070 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-070 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-070--official-mcp-python-sdk). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Model Context Protocol Python SDK contributors. *MCP Python SDK* and *Protocol versions*. Official repository and documentation, **v2 stable line**, undated living documentation retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source.**

- **C-SKILL-021 — yes:** Supplemental check: the official Python SDK distinguishes modern MCP 2026-07-28 from handshake-era 2025-11-25 behavior. Exact SDK patch compatibility with DMW remains untested.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The documentation identifies v2 as stable, with Python 3.11+ requirements. Its client can probe modern `server/discover` and fall back to the legacy initialize handshake. Explicit legacy and modern modes differ. A pinned modern mode does not itself discover server identity. These are useful interoperability test paths, not evidence that DMW must replace its hand-written endpoint. [SDK](https://py.sdk.modelcontextprotocol.io/), [Protocol modes](https://py.sdk.modelcontextprotocol.io/protocol-versions/)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

A pinned modern mode does not itself discover server identity. These are useful interoperability test paths, not evidence that DMW must replace its hand-written endpoint. [SDK](https://py.sdk.modelcontextprotocol.io/), [Protocol modes](https://py.sdk.modelcontextprotocol.io/protocol-versions/)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-05 · Protocol revision — design differs.** The report discusses current MCP 2026-07-28; the endpoint specifies 2025-11-25 and 2025-06-18. **Suggestion:** keep the configured revision explicit and test its actual request/result shapes before proposing an upgrade; adding a version string alone is insufficient. [MCP transport](../../../../components/mcp-endpoint.md#transport), [Configuration](../../../../components/mcp-endpoint.md#configuration), LIT-065 to LIT-070.

- **REC-SKILL-07 · SDK selection — new idea not yet covered at this version detail.** DMW's server intentionally uses no MCP library; its connector/tests use an SDK. **Suggestion:** pin and record the exact SDK major/patch and negotiated protocol in interoperability tests; use official SDK clients without assuming that newest SDK means unchanged wire behavior. [As built in M3](../../../../components/mcp-endpoint.md#as-built-in-m3), [Connector CN-7](../../../../components/connector.md#cn-7--dmws-tools-for-the-agent-scoped-to-one-thread), LIT-069 and LIT-070.

## Open questions

Evidence gap: A pinned modern mode does not itself discover server identity. These are useful interoperability test paths, not evidence that DMW must replace its hand-written endpoint. [SDK](https://py.sdk.modelcontextprotocol.io/), [Protocol modes](https://py.sdk.modelcontextprotocol.io/protocol-versions/)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
