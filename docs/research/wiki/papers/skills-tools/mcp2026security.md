---
key: mcp2026security
aliases: ["LIT-067"]
lit_ids: ["LIT-067"]
status: skimmed
relevance: useful
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard_cluster
tags: ["skills-tools"]
---
<!-- meta -->
# Overview / Transports: Overview / Security Best Practices

**Model Context Protocol maintainers** · Model Context Protocol; exact revision retained in fullcitation · 2026

**Full citation:** Model Context Protocol maintainers. *Overview* (base protocol), *Transports: Overview* and *Security Best Practices*. MCP revision 2026-07-28 and its security tutorial, 2026; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

Primary evidence: [source 1](https://modelcontextprotocol.io/specification/2026-07-28/basic) · [source 2](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports) · [source 3](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices)

Stable key: `mcp2026security` · LIT aliases: LIT-067 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-067 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-067--mcp-transport-authorization-and-schema-security-cluster). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Model Context Protocol maintainers. *Overview* (base protocol), *Transports: Overview* and *Security Best Practices*. MCP revision 2026-07-28 and its security tutorial, 2026; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

- **C-SKILL-016 — yes:** The report's redirect revalidation and separate credentials are consistent with official security guidance. The same destination policy should cover resolved addresses, not just host strings.
- **C-SKILL-017 — partly:** The assertion that a prompt-injected tool remains confined to its declared broker operation requires a correctly enforced operation, input, destination, data and budget policy. Protocol compliance alone does not establish it.
- **C-SKILL-018 — yes:** Supplemental check: unresolved external schema references must not silently become permissive validation; remote `$ref` fetching is disabled by default.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The protocol distinguishes transport framing from authorization and execution. Its schema rules prohibit automatic network dereferencing of `$ref` by default and advise validation budgets. Security guidance addresses token audience, confused-deputy risks, redirects and DNS rebinding. These support broker validation but do not prove that keeping credentials outside a tool prevents unauthorized requests or data disclosure through the broker. [Base protocol](https://modelcontextprotocol.io/specification/2026-07-28/basic), [Security guidance](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

These support broker validation but do not prove that keeping credentials outside a tool prevents unauthorized requests or data disclosure through the broker. [Base protocol](https://modelcontextprotocol.io/specification/2026-07-28/basic), [Security guidance](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-19 · Brokered credentials — agrees with the design; general HTTP is new.** P-6 already brokers embeddings and withholds provider keys; the report adds HTTP and broader LLM operations. **Suggestion:** retain the narrow embedding broker; propose additional operations with per-run authentication, method/destination/data budgets and redirect/address checks, while keeping completion generation in agent steps under current P-2. [P-2](../../../../components/processes.md#p-2--tools-are-versioned-items-one-script-with-a-declared-interface), [P-6](../../../../components/processes.md#p-6--the-tool-run), [CN-9](../../../../components/connector.md#cn-9--keys-stay-on-the-pc-by-default-fr-conn-4), LIT-067.

- **REC-SKILL-20 · Schema and output safety — agrees with the design, with added controls.** DMW specifies schemas and bounded outputs. **Suggestion:** reject unresolved network `$ref`s by default, bound validation complexity and stdout/stderr, and render control characters inert before terminal or UI display. [MCP quality](../../../../components/mcp-endpoint.md#quality), [P-6](../../../../components/processes.md#p-6--the-tool-run), LIT-067, LIT-068 and LIT-075.

## Open questions

Evidence gap: These support broker validation but do not prove that keeping credentials outside a tool prevents unauthorized requests or data disclosure through the broker. [Base protocol](https://modelcontextprotocol.io/specification/2026-07-28/basic), [Security guidance](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
