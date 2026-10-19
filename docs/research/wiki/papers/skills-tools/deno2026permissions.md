---
key: deno2026permissions
aliases: ["LIT-071"]
lit_ids: ["LIT-071"]
status: skimmed
relevance: useful
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation
tags: ["skills-tools"]
---
<!-- meta -->
# Security and permissions

**Deno authors** · Official publisher material; see fullcitation · 2026

**Full citation:** Deno authors. *Security and permissions*. Deno Docs, living documentation, displayed update **17 June 2026**; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://docs.deno.com/runtime/fundamentals/security/)

Stable key: `deno2026permissions` · LIT aliases: LIT-071 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-071 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-071--deno-permissions-and-untrusted-code). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Deno authors. *Security and permissions*. Deno Docs, living documentation, displayed update **17 June 2026**; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-022 — yes:** Default denial, scoped permissions, and dangerous `allow-run`/`allow-ffi` grants are documented.
- **C-SKILL-023 — yes:** Static imports bypass ordinary I/O permission checks; dependencies must be controlled separately.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Deno documents restricted I/O, shared thread privileges, dangerous native/subprocess grants and a static-import exception. It recommends multiple defenses for untrusted code. This supports evaluation, not declaring Deno the best DMW runtime. [Deno security](https://docs.deno.com/runtime/fundamentals/security/)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

Deno documents restricted I/O, shared thread privileges, dangerous native/subprocess grants and a static-import exception. This supports evaluation, not declaring Deno the best DMW runtime. [Deno security](https://docs.deno.com/runtime/fundamentals/security/)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-10 · Deno default — design differs.** Deno is absent from the proposed MVP runtime choices. **Suggestion:** evaluate it as an optional runtime with recorded identity and denied subprocess/FFI authority; do not replace Node or commit to its superiority from this documentation audit. [P-4](../../../../components/processes.md#p-4--where-tools-run), LIT-071 to LIT-073.

- **REC-SKILL-23 · Review and abuse tests — agrees with the design; stronger testing is proposed.** Reviewed-only execution is already required, while unmerged trials await stronger isolation. **Suggestion:** define independent negative tests for file escape, sockets, FFI, subprocesses, malformed input, broker failure and resource limits before a new tier is accepted; do not run unreviewed native tools to obtain those tests. [P-5](../../../../components/processes.md#p-5--only-reviewed-tool-versions-run), [Testing](../../../../components/processes.md#testing), LIT-071, LIT-074 and LIT-088.

## Open questions

Evidence gap: Deno documents restricted I/O, shared thread privileges, dangerous native/subprocess grants and a static-import exception. This supports evaluation, not declaring Deno the best DMW runtime. [Deno security](https://docs.deno.com/runtime/fundamentals/security/)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-071 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Deno authors. Security and permissions. Living docs, retrieved 2026-10-19. [Source](https://docs.deno.com/runtime/fundamentals/security/)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Subprocess/FFI authority and import exceptions.

### Checks, version and read scope

Subprocess/FFI authority and import exceptions.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-31 — yes.** *Section 2: allowing native subprocesses does not propagate Node/Deno runtime API restrictions to arbitrary child binaries.* LIT-404 and LIT-071 support the boundary warning; OS isolation is separate.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Subprocess/FFI authority and import exceptions.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Security and permissions evidence within [[Skills MCP and sandboxing]]. Subprocess/FFI authority and import exceptions.

### Ours vs theirs

Subprocess/FFI authority and import exceptions. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Subprocess/FFI authority and import exceptions.

Related source identities: [[gem404-permissions-node-js-v21-7-1-documentation|LIT-404]].
