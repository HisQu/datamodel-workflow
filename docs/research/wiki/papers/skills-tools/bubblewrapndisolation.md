---
key: bubblewrapndisolation
aliases: ["LIT-078"]
lit_ids: ["LIT-078"]
status: skimmed
relevance: useful
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_documentation
tags: ["skills-tools"]
---
<!-- meta -->
# Bubblewrap

**bubblewrap contributors, containers project** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** bubblewrap contributors, containers project. *Bubblewrap*, README. Official GitHub repository, moving `main`, undated living source; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://github.com/containers/bubblewrap)

Stable key: `bubblewrapndisolation` · LIT aliases: LIT-078 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-078 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-078--bubblewrap). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** bubblewrap contributors, containers project. *Bubblewrap*, README. Official GitHub repository, moving `main`, undated living source; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-035 — yes:** The report's namespace features, argument-dependent security and D-Bus warning are supported.
- **C-SKILL-036 — yes:** Functional unprivileged user namespaces are a deployment prerequisite for the current mechanism. DMW must detect actual availability rather than infer it from the OS name.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

bubblewrap constructs a mount namespace and can add user, PID, IPC, network and UTS namespaces and supplied seccomp filters. Its authors explicitly leave policy to the caller. They warn that mounted sockets, such as D-Bus, can expose host operations. Current documentation says its former setuid fallback was removed. This supports Linux-specific layered isolation, not a ready-made safe policy. [bubblewrap README](https://github.com/containers/bubblewrap)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

This supports Linux-specific layered isolation, not a ready-made safe policy. [bubblewrap README](https://github.com/containers/bubblewrap)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-14 · Linux layer — new idea not yet covered in detail.** The report supplies a concrete namespace/Landlock/seccomp direction. **Suggestion:** detect user-namespace and Landlock ABI support, keep host sockets out, and define an explicit minimum control set with fail-closed behavior for that tier. [P-4](../../../../components/processes.md#p-4--where-tools-run), LIT-078, LIT-079 and LIT-088.

## Open questions

Evidence gap: This supports Linux-specific layered isolation, not a ready-made safe policy. [bubblewrap README](https://github.com/containers/bubblewrap)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-078 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** bubblewrap contributors. Bubblewrap README. Moving main, retrieved 2026-10-19. [Source](https://github.com/containers/bubblewrap)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Namespaces, caller policy and mounted IPC hazards; release 0.12 is separately LIT-449.

### Checks, version and read scope

Namespaces, caller policy and mounted IPC hazards; release 0.12 is separately LIT-449.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-36 — yes.** *Section 2: bubblewrap supplies namespaces, bind mounts and caller-selected seccomp, without a daemon.* LIT-078/LIT-428 document these building blocks and warn that the caller defines the policy.
- **GEM-CL-SKILL-40 — partly.** *Section 2: bubblewrap requires bwrap, socat and ripgrep.* Those are SRT Linux integration dependencies (LIT-389), not intrinsic dependencies of every bubblewrap use (LIT-078).

### Numbers and setup limits

Namespaces, caller policy and mounted IPC hazards; release 0.12 is separately LIT-449.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Bubblewrap evidence within [[Skills MCP and sandboxing]]. Namespaces, caller policy and mounted IPC hazards; release 0.12 is separately LIT-449.

### Ours vs theirs

Namespaces, caller policy and mounted IPC hazards; release 0.12 is separately LIT-449. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Namespaces, caller policy and mounted IPC hazards; release 0.12 is separately LIT-449.

Related source identities: [[gem389-github-anthropics-sandbox-runtime|LIT-389]], [[gem428-bwrap-man-linux-command-library|LIT-428]], [[gem449-release-0-12-0|LIT-449]].
