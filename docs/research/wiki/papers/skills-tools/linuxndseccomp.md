---
key: linuxndseccomp
aliases: ["LIT-088"]
lit_ids: ["LIT-088"]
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
# Seccomp BPF (SECure COMPuting with filters)

**Linux kernel contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Linux kernel contributors. *Seccomp BPF (SECure COMPuting with filters)*. Linux kernel userspace API documentation, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://docs.kernel.org/userspace-api/seccomp_filter.html)

Stable key: `linuxndseccomp` · LIT aliases: LIT-088 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-088 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-088--linux-seccomp). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Linux kernel contributors. *Seccomp BPF (SECure COMPuting with filters)*. Linux kernel userspace API documentation, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-049 — yes:** Seccomp is an available complementary Linux mechanism. The report's complete Linux policy still needs implementation and negative tests.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Seccomp filters constrain syscalls and reduce exposed kernel surface. The kernel documentation explicitly says syscall filtering alone is not a sandbox. A filter needs architecture-aware rules and works alongside other access controls. This supplies primary evidence for the report's Linux layer and prevents treating a syscall allowlist as a complete file or information-flow policy. [Seccomp documentation](https://docs.kernel.org/userspace-api/seccomp_filter.html)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

The kernel documentation explicitly says syscall filtering alone is not a sandbox.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-14 · Linux layer — new idea not yet covered in detail.** The report supplies a concrete namespace/Landlock/seccomp direction. **Suggestion:** detect user-namespace and Landlock ABI support, keep host sockets out, and define an explicit minimum control set with fail-closed behavior for that tier. [P-4](../../../../components/processes.md#p-4--where-tools-run), LIT-078, LIT-079 and LIT-088.

- **REC-SKILL-23 · Review and abuse tests — agrees with the design; stronger testing is proposed.** Reviewed-only execution is already required, while unmerged trials await stronger isolation. **Suggestion:** define independent negative tests for file escape, sockets, FFI, subprocesses, malformed input, broker failure and resource limits before a new tier is accepted; do not run unreviewed native tools to obtain those tests. [P-5](../../../../components/processes.md#p-5--only-reviewed-tool-versions-run), [Testing](../../../../components/processes.md#testing), LIT-071, LIT-074 and LIT-088.

## Open questions

Evidence gap: The kernel documentation explicitly says syscall filtering alone is not a sandbox.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-088 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Linux kernel contributors. Seccomp BPF. Living docs, retrieved 2026-10-19. [Source](https://docs.kernel.org/userspace-api/seccomp_filter.html)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The kernel explicitly states that syscall filtering alone is not a sandbox.

### Checks, version and read scope

The kernel explicitly states that syscall filtering alone is not a sandbox.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

The source register attributes the following bounded claims; the linked report audit holds the complete independent claim ledger.

| LIT-088 | Linux kernel contributors. Seccomp BPF. Living docs, retrieved 2026-10-19. [Source](https://docs.kernel.org/userspace-api/seccomp_filter.html) | The kernel explicitly states that syscall filtering alone is not a sandbox. | yes |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is The kernel explicitly states that syscall filtering alone is not a sandbox.

No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Seccomp BPF (SECure COMPuting with filters) evidence within [[Skills MCP and sandboxing]]. The kernel explicitly states that syscall filtering alone is not a sandbox.

### Ours vs theirs

The kernel explicitly states that syscall filtering alone is not a sandbox. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The kernel explicitly states that syscall filtering alone is not a sandbox.

