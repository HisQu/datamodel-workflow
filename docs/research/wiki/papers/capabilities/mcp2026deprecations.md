---
key: mcp2026deprecations
aliases: ["LIT-112"]
lit_ids: ["LIT-112"]
status: skimmed
relevance: useful
dmw: ["CAP-1", "CAP-2", "CAP-3", "CAP-4", "CAP-5"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard
tags: ["capabilities"]
---
<!-- meta -->
# Key Changes

**Model Context Protocol contributors** · Model Context Protocol; exact revision retained in fullcitation · 2026

**Full citation:** Model Context Protocol contributors. *Key Changes*. Model Context Protocol specification, revision 2026-07-28, retrieved 2026-10-19.

Primary evidence: [source 1](https://modelcontextprotocol.io/specification/2026-07-28/changelog)

Stable key: `mcp2026deprecations` · LIT aliases: LIT-112 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-112 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-112--mcp-deprecations). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Model Context Protocol contributors. *Key Changes*. Model Context Protocol specification, revision 2026-07-28, retrieved 2026-10-19.

**C-112, attributed report claims:** The MCP subsection says the July 2026 revision deprecated those three features and recommends provider APIs for sampling use cases. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** DMW already excludes sampling from its MVP endpoint; the report does not establish a reason to change its pinned protocol.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

This revision deprecates Roots, Sampling and Logging and recommends direct LLM-provider integration instead of Sampling. It states that deprecated features remain functional during their deprecation window. It also documents the changed discovery lifecycle. Deprecation is not immediate removal, and it does not turn MCP into a provider model registry.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

Deprecation is not immediate removal, and it does not turn MCP into a provider model registry.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-18 — Pin protocol semantics. Agrees with the design's version pin; correct the report.** The MCP component specifies 2025-11-25; the report mixes its handshake with 2026-07-28 changes. Suggestion: document the selected revision per adapter and assess any upgrade separately, including `server/discover`, before changing endpoint behavior. Evidence: LIT-111–LIT-112. Sampling deprecation does not require changing DMW's already sampling-free MVP.

## Open questions

Evidence gap: Deprecation is not immediate removal, and it does not turn MCP into a provider model registry.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
