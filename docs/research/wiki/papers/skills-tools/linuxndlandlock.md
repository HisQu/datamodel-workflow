---
key: linuxndlandlock
aliases: ["LIT-079"]
lit_ids: ["LIT-079"]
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
# Landlock: unprivileged access control

**Linux kernel Landlock maintainers** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Linux kernel Landlock maintainers. *Landlock: unprivileged access control*. Linux kernel documentation, undated living documentation; retrieved 2026-10-19. ABI-dependent features are described; no DMW minimum ABI is specified. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://docs.kernel.org/userspace-api/landlock.html)

Stable key: `linuxndlandlock` · LIT aliases: LIT-079 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-079 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-079--linux-landlock). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Linux kernel Landlock maintainers. *Landlock: unprivileged access control*. Linux kernel documentation, undated living documentation; retrieved 2026-10-19. ABI-dependent features are described; no DMW minimum ABI is specified. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-037 — yes:** The report's self-restriction, non-escalation and kernel-support qualifications are supported. Its choice to combine Landlock with namespaces is proposed engineering, not a kernel-mandated recipe.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Landlock lets unprivileged processes restrict ambient rights for themselves and descendants. It stacks with existing access controls and exposes runtime ABI discovery. Protection differs across kernel configurations and supported rights; it is not a portable policy language for all three desktop platforms. [Landlock documentation](https://docs.kernel.org/userspace-api/landlock.html)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

Protection differs across kernel configurations and supported rights; it is not a portable policy language for all three desktop platforms. [Landlock documentation](https://docs.kernel.org/userspace-api/landlock.html)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-14 · Linux layer — new idea not yet covered in detail.** The report supplies a concrete namespace/Landlock/seccomp direction. **Suggestion:** detect user-namespace and Landlock ABI support, keep host sockets out, and define an explicit minimum control set with fail-closed behavior for that tier. [P-4](../../../../components/processes.md#p-4--where-tools-run), LIT-078, LIT-079 and LIT-088.

## Open questions

Evidence gap: Protection differs across kernel configurations and supported rights; it is not a portable policy language for all three desktop platforms. [Landlock documentation](https://docs.kernel.org/userspace-api/landlock.html)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-079 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Linux kernel Landlock maintainers. Landlock: unprivileged access control. Living docs, retrieved 2026-10-19. [Source](https://docs.kernel.org/userspace-api/landlock.html)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

ABI-dependent filesystem/network/IPC rights, audit from ABI 7 and tracepoints.

### Checks, version and read scope

ABI-dependent filesystem/network/IPC rights, audit from ABI 7 and tracepoints.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-41 — yes.** *Section 2: Landlock lets unprivileged processes restrict themselves and descendants with ABI-dependent rights.* LIT-079 supports self-restriction and runtime ABI discovery. This does not implement a portable DMW fallback automatically.
- **GEM-CL-SKILL-42 — no.** *Section 2: Landlock has no built-in audit records and denials are necessarily silent.* Current LIT-079 documents Landlock audit controls from ABI 7 and tracepoints. Older deployments differ.

### Numbers and setup limits

ABI-dependent filesystem/network/IPC rights, audit from ABI 7 and tracepoints.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Landlock: unprivileged access control evidence within [[Skills MCP and sandboxing]]. ABI-dependent filesystem/network/IPC rights, audit from ABI 7 and tracepoints.

### Ours vs theirs

ABI-dependent filesystem/network/IPC rights, audit from ABI 7 and tracepoints. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? ABI-dependent filesystem/network/IPC rights, audit from ABI 7 and tracepoints.

