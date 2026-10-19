---
key: mcp2026revision
aliases: ["LIT-065"]
lit_ids: ["LIT-065"]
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
# Specification / Versioning

**Model Context Protocol maintainers** · Model Context Protocol; exact revision retained in fullcitation · 2026

**Full citation:** Model Context Protocol maintainers. *Specification*, revision **2026-07-28**; *Versioning*. Model Context Protocol, 2026 revision plus living version guide; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://modelcontextprotocol.io/specification/2026-07-28) · [source 2](https://modelcontextprotocol.io/docs/2026-07-28/learn/versioning)

Stable key: `mcp2026revision` · LIT aliases: LIT-065 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-065 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-065--exact-mcp-2026-07-28-revision). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Model Context Protocol maintainers. *Specification*, revision **2026-07-28**; *Versioning*. Model Context Protocol, 2026 revision plus living version guide; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-011 — yes:** The report's claimed MCP revision **2026-07-28** is real and current in the opened official guide. It is not a suspected invented date.
- **C-SKILL-012 — yes:** Supplemental compatibility check: modern clients can use `server/discover`; protocol version and client capabilities travel per request. Earlier handshake-based revisions require a separate compatibility path.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The exact dated revision exists. The versioning guide explicitly identifies 2026-07-28 as current. Version labels record the last backward-incompatible change; compatible edits may continue under the same label. The revision uses self-contained requests and per-request metadata. Its existence does not mean DMW's older endpoint already implements it. [Specification](https://modelcontextprotocol.io/specification/2026-07-28), [Versioning](https://modelcontextprotocol.io/docs/2026-07-28/learn/versioning)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

Its existence does not mean DMW's older endpoint already implements it. [Specification](https://modelcontextprotocol.io/specification/2026-07-28), [Versioning](https://modelcontextprotocol.io/docs/2026-07-28/learn/versioning)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-05 · Protocol revision — design differs.** The report discusses current MCP 2026-07-28; the endpoint specifies 2025-11-25 and 2025-06-18. **Suggestion:** keep the configured revision explicit and test its actual request/result shapes before proposing an upgrade; adding a version string alone is insufficient. [MCP transport](../../../../components/mcp-endpoint.md#transport), [Configuration](../../../../components/mcp-endpoint.md#configuration), LIT-065 to LIT-070.

- **REC-SKILL-29 · Capability discovery — agrees with the design.** Runtime availability, native skills, extension support and model support are different facts. **Suggestion:** keep each fact sourced and dated, leave unknowns unknown and use explicit probes rather than hardcoded provider/model assumptions or a single scalar sandbox-strength label. [Capabilities CAP-1 to CAP-5](../../../../components/capabilities.md#cap-1--facts-come-from-five-places-each-named), [ADR-0017](../../../../adr/0017-capabilities-as-discovered-facts.md), LIT-065, LIT-076 and LIT-087.

## Open questions

Evidence gap: Its existence does not mean DMW's older endpoint already implements it. [Specification](https://modelcontextprotocol.io/specification/2026-07-28), [Versioning](https://modelcontextprotocol.io/docs/2026-07-28/learn/versioning)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
