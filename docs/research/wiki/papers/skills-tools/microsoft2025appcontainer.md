---
key: microsoft2025appcontainer
aliases: ["LIT-080"]
lit_ids: ["LIT-080"]
status: skimmed
relevance: useful
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation_cluster
tags: ["skills-tools"]
---
<!-- meta -->
# AppContainer isolation / Launch an AppContainer

**Microsoft** · Official publisher material; see fullcitation · 2025

**Full citation:** Microsoft. *AppContainer isolation* (**8 July 2025**) and *Launch an AppContainer* (**3 September 2025**). Microsoft Learn, Win32 documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

Primary evidence: [source 1](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation) · [source 2](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer)

Stable key: `microsoft2025appcontainer` · LIT aliases: LIT-080 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-080 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-080--windows-appcontainer). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Microsoft. *AppContainer isolation* (**8 July 2025**) and *Launch an AppContainer* (**3 September 2025**). Microsoft Learn, Win32 documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

- **C-SKILL-038 — yes:** AppContainer and Win32 launch support are real. File, registry, network and process isolation are documented.
- **C-SKILL-039 — partly:** The report's broad default-denial description is useful shorthand but overstates total isolation. A DMW runtime, staged files, pipe access and system-library access need an explicit tested policy.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

AppContainer controls access through user and package/capability identities. Microsoft documents launching ordinary processes with the required startup security attributes. Regular AppContainers can access some common system resources; LPAC is more restrictive. Microsoft also notes resources that remain available. Thus “only this run directory” is a DMW policy goal needing tested ACLs and capabilities, not a universal default. [Isolation](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation), [Launch](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

Thus “only this run directory” is a DMW policy goal needing tested ACLs and capabilities, not a universal default. [Isolation](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation), [Launch](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-15 · Windows layer — new idea not yet covered in detail.** AppContainer plus Job Objects is stronger than a plain restricted process but needs native launch and ACL integration. **Suggestion:** prototype staged files, local IPC, runtime loading, process-tree kill and resource limits with fictional fixtures; distinguish regular AppContainer from LPAC. [ADR-0015](../../../../adr/0015-tools-run-on-the-hosts-connector.md), LIT-080 and LIT-081.

- **REC-SKILL-18 · Staging and folder consent — agrees with the design.** P-6 uses a fresh run folder; Johannes asks for folder opt-in and a usable fallback. **Suggestion:** stage explicitly authorized files behind opaque handles, validate paths and extracted artifacts, and keep a private-workspace mode when folder access is denied. [P-6](../../../../components/processes.md#p-6--the-tool-run), [Johannes Q-81](../../../../sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim), LIT-074 and LIT-080.

## Open questions

Evidence gap: Thus “only this run directory” is a DMW policy goal needing tested ACLs and capabilities, not a universal default. [Isolation](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation), [Launch](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-080 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Microsoft. AppContainer isolation. 8 July 2025, retrieved 2026-10-19. [Source](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Native isolation exists; a narrow workload is different from a full developer shell.

### Checks, version and read scope

Native isolation exists; a narrow workload is different from a full developer shell.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-49 — partly.** *Section 2: AppContainer breaks standard Python/Git/compiler workloads and restricted tokens preserve full compatibility.* LIT-439 reports a mismatch for open-ended developer work. LIT-080 supports Win32 isolation. No DMW runtime-closure test proves either universal breakage or full compatibility.

### Numbers and setup limits

Native isolation exists; a narrow workload is different from a full developer shell.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for AppContainer isolation / Launch an AppContainer evidence within [[Skills MCP and sandboxing]]. Native isolation exists; a narrow workload is different from a full developer shell.

### Ours vs theirs

Native isolation exists; a narrow workload is different from a full developer shell. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Native isolation exists; a narrow workload is different from a full developer shell.

Related source identities: [[gem439-building-a-safe-effective-sandbox-to-enable-codex-on-windows|LIT-439]].
