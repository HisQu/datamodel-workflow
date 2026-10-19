---
key: denondrun
aliases: ["LIT-073"]
lit_ids: ["LIT-073"]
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
# deno run

**Deno authors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Deno authors. *deno run*. Deno CLI reference, undated living documentation retrieved 2026-10-19; no exact runtime release pinned. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://docs.deno.com/runtime/reference/cli/run/)

Stable key: `denondrun` · LIT aliases: LIT-073 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-073 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-073--deno-dependency-and-execution-controls). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Deno authors. *deno run*. Deno CLI reference, undated living documentation retrieved 2026-10-19; no exact runtime release pinned. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-026 — yes:** Cached-only execution and refusing an out-of-date lockfile are documented controls. DMW still needs a platform-specific, reviewed runtime and dependency closure; “frozen” alone does not mean all network access is disabled.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The CLI reference documents cached-only dependency loading and frozen-lockfile checking as separate controls. They support the report's build-first, run-offline recommendation. They do not attest that a reviewed dependency closure is safe, or constrain arbitrary native code after FFI or subprocess authority is granted. [deno run](https://docs.deno.com/runtime/reference/cli/run/)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

They do not attest that a reviewed dependency closure is safe, or constrain arbitrary native code after FFI or subprocess authority is granted. [deno run](https://docs.deno.com/runtime/reference/cli/run/)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-10 · Deno default — design differs.** Deno is absent from the proposed MVP runtime choices. **Suggestion:** evaluate it as an optional runtime with recorded identity and denied subprocess/FFI authority; do not replace Node or commit to its superiority from this documentation audit. [P-4](../../../../components/processes.md#p-4--where-tools-run), LIT-071 to LIT-073.

- **REC-SKILL-24 · Runtime and dependency identity — agrees with the reproducibility goal; design is less detailed.** P-6 records runtime and SDK versions; the report additionally hashes runtime/dependency artifacts and platform ABI. **Suggestion:** record enough local runtime, dependency and model-checkpoint identity to distinguish native executions; resolve dependencies before user runs and retain verified offline artifacts where feasible. [P-6](../../../../components/processes.md#p-6--the-tool-run), [ADR-0018](../../../../adr/0018-curated-artifacts-and-local-derived-data.md), LIT-073 and LIT-083.

## Open questions

Evidence gap: They do not attest that a reviewed dependency closure is safe, or constrain arbitrary native code after FFI or subprocess authority is granted. [deno run](https://docs.deno.com/runtime/reference/cli/run/)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
