---
key: nodendpermissions26
aliases: ["LIT-074"]
lit_ids: ["LIT-074"]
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

**Node.js contributors / OpenJS Foundation** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Node.js contributors / OpenJS Foundation. *Permissions*. Node.js **v26.12.0** documentation as served by `/api/permissions.html`; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://nodejs.org/api/permissions.html)

Stable key: `nodendpermissions26` · LIT aliases: LIT-074 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-074 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-074--current-node-permission-model). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Node.js contributors / OpenJS Foundation. *Permissions*. Node.js **v26.12.0** documentation as served by `/api/permissions.html`; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-027 — yes:** The report correctly rejects Node Permissions as the sole boundary against hostile tools.
- **C-SKILL-028 — yes:** Current network permissions and documented exceptions are real. This does not make the same features available in Node 24.0.0; see LIT-085.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Node expressly excludes malicious code from the Permission Model's security guarantees. The opened version includes network restrictions and warns about pre-initialization reads, file descriptors, symlinks and same-user process interactions. Restricting APIs reduces accidental access but does not make generated code safe. Version-specific grants and bypasses must be checked against the shipped runtime. [Node permissions](https://nodejs.org/api/permissions.html)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

Restricting APIs reduces accidental access but does not make generated code safe.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-09 · Execution boundary — design differs.** The report recommends runtime plus OS isolation; ADR-0015 deliberately relies on reviewed Node code with restrictions. **Suggestion:** keep the honest reviewed-code threat model visible and ask Johannes to evaluate a separately scoped isolation tier before making hostile-code containment claims. [ADR-0015](../../../../adr/0015-tools-run-on-the-hosts-connector.md), [CN-8](../../../../components/connector.md#cn-8--permissions-and-isolation-on-the-pc), LIT-074 and LIT-085.

- **REC-SKILL-18 · Staging and folder consent — agrees with the design.** P-6 uses a fresh run folder; Johannes asks for folder opt-in and a usable fallback. **Suggestion:** stage explicitly authorized files behind opaque handles, validate paths and extracted artifacts, and keep a private-workspace mode when folder access is denied. [P-6](../../../../components/processes.md#p-6--the-tool-run), [Johannes Q-81](../../../../sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim), LIT-074 and LIT-080.

- **REC-SKILL-23 · Review and abuse tests — agrees with the design; stronger testing is proposed.** Reviewed-only execution is already required, while unmerged trials await stronger isolation. **Suggestion:** define independent negative tests for file escape, sockets, FFI, subprocesses, malformed input, broker failure and resource limits before a new tier is accepted; do not run unreviewed native tools to obtain those tests. [P-5](../../../../components/processes.md#p-5--only-reviewed-tool-versions-run), [Testing](../../../../components/processes.md#testing), LIT-071, LIT-074 and LIT-088.

## Open questions

Evidence gap: Restricting APIs reduces accidental access but does not make generated code safe.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-074 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Node.js contributors / OpenJS Foundation. Permissions. Served as v26.12.0, retrieved 2026-10-19. [Source](https://nodejs.org/api/permissions.html)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Not a malicious-code boundary; current permissions differ from frozen Node 24.

### Checks, version and read scope

Not a malicious-code boundary; current permissions differ from frozen Node 24.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-28 — yes.** *Section 2: Node permissions alone are not a malicious-code boundary.* LIT-074 and the frozen LIT-404/LIT-448 document runtime limitations.

### Numbers and setup limits

Not a malicious-code boundary; current permissions differ from frozen Node 24.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Permissions evidence within [[Skills MCP and sandboxing]]. Not a malicious-code boundary; current permissions differ from frozen Node 24.

### Ours vs theirs

Not a malicious-code boundary; current permissions differ from frozen Node 24. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Not a malicious-code boundary; current permissions differ from frozen Node 24.

Related source identities: [[gem404-permissions-node-js-v21-7-1-documentation|LIT-404]], [[gem448-permissions-node-js-v22-12-0|LIT-448]].
