---
key: node2025permissions24
aliases: ["LIT-085"]
lit_ids: ["LIT-085"]
status: skimmed
relevance: core
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation
tags: ["skills-tools"]
---
<!-- meta -->
# Permissions

**Node.js contributors / OpenJS Foundation** · Official publisher material; see fullcitation · 2025

**Full citation:** Node.js contributors / OpenJS Foundation. *Permissions*. Node.js **v24.0.0** documentation, 2025 release documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source for DMW comparison.**

Primary evidence: [source 1](https://nodejs.org/download/release/v24.0.0/docs/api/permissions.html)

Stable key: `node2025permissions24` · LIT aliases: LIT-085 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-085 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-085--frozen-node-24-comparison). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Node.js contributors / OpenJS Foundation. *Permissions*. Node.js **v24.0.0** documentation, 2025 release documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source for DMW comparison.**

- **C-SKILL-045 — yes:** Supplemental check: DMW's permission-model socket warning is supported for v24.0.0. It should not be generalized to every later Node version or silently erased because v26 offers additional scopes.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

This exact release lists filesystem, subprocess, worker, addon, WASI and inspector restrictions, but no network scope. It also explicitly excludes malicious code from its guarantees. This explains DMW's historical Node 24 warning while avoiding the false inference that current Node has no network permissions. “Node 24” must eventually be narrowed to the actual shipped patch. [v24.0.0 permissions](https://nodejs.org/download/release/v24.0.0/docs/api/permissions.html)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

This exact release lists filesystem, subprocess, worker, addon, WASI and inspector restrictions, but no network scope. This explains DMW's historical Node 24 warning while avoiding the false inference that current Node has no network permissions.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-09 · Execution boundary — design differs.** The report recommends runtime plus OS isolation; ADR-0015 deliberately relies on reviewed Node code with restrictions. **Suggestion:** keep the honest reviewed-code threat model visible and ask Johannes to evaluate a separately scoped isolation tier before making hostile-code containment claims. [ADR-0015](../../../../adr/0015-tools-run-on-the-hosts-connector.md), [CN-8](../../../../components/connector.md#cn-8--permissions-and-isolation-on-the-pc), LIT-074 and LIT-085.

## Open questions

Evidence gap: This exact release lists filesystem, subprocess, worker, addon, WASI and inspector restrictions, but no network scope. This explains DMW's historical Node 24 warning while avoiding the false inference that current Node has no network permissions.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-085 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Node.js contributors / OpenJS Foundation. Permissions. Frozen v24.0.0, 2025, retrieved 2026-10-19. [Source](https://nodejs.org/download/release/v24.0.0/docs/api/permissions.html)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Prior audit comparison only: DMW’s Node 24 socket warning must be narrowed to its actual release. Exact page re-opened in this pass.

### Checks, version and read scope

Prior audit comparison only: DMW’s Node 24 socket warning must be narrowed to its actual release. Exact page re-opened in this pass.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

The source register attributes the following bounded claims; the linked report audit holds the complete independent claim ledger.

| LIT-085 | Node.js contributors / OpenJS Foundation. Permissions. Frozen v24.0.0, 2025, retrieved 2026-10-19. [Source](https://nodejs.org/download/release/v24.0.0/docs/api/permissions.html) | Prior audit comparison only: DMW’s Node 24 socket warning must be narrowed to its actual release. Exact page re-opened in this pass. | yes |

### Numbers and setup limits

Prior audit comparison only: DMW’s Node 24 socket warning must be narrowed to its actual release.

No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Permissions evidence within [[Skills MCP and sandboxing]]. Prior audit comparison only: DMW’s Node 24 socket warning must be narrowed to its actual release.

### Ours vs theirs

Prior audit comparison only: DMW’s Node 24 socket warning must be narrowed to its actual release. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Prior audit comparison only: DMW’s Node 24 socket warning must be narrowed to its actual release.

