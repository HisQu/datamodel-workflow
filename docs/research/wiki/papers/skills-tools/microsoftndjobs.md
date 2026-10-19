---
key: microsoftndjobs
aliases: ["LIT-081"]
lit_ids: ["LIT-081"]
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
# Job Objects / JOBOBJECT_BASIC_LIMIT_INFORMATION / JOBOBJECT_EXTENDED_LIMIT_INFORMATION

**Microsoft** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Microsoft. *Job Objects*, *JOBOBJECT_BASIC_LIMIT_INFORMATION* and *JOBOBJECT_EXTENDED_LIMIT_INFORMATION*. Microsoft Learn, Win32 API documentation, living pages; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) · [source 2](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information) · [source 3](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information)

Stable key: `microsoftndjobs` · LIT aliases: LIT-081 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-081 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-081--windows-job-objects). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Microsoft. *Job Objects*, *JOBOBJECT_BASIC_LIMIT_INFORMATION* and *JOBOBJECT_EXTENDED_LIMIT_INFORMATION*. Microsoft Learn, Win32 API documentation, living pages; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-040 — yes:** The report correctly distinguishes resource/process management from file/network access isolation and correctly names kill-on-close.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Jobs group processes for accounting, limits and termination. `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` terminates associated processes when the last job handle closes. Child association and breakaway have exceptions. Job limits complement access restrictions; they do not replace AppContainer or process security. [Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects), [Basic limits](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

Job limits complement access restrictions; they do not replace AppContainer or process security. [Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects), [Basic limits](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-15 · Windows layer — new idea not yet covered in detail.** AppContainer plus Job Objects is stronger than a plain restricted process but needs native launch and ACL integration. **Suggestion:** prototype staged files, local IPC, runtime loading, process-tree kill and resource limits with fictional fixtures; distinguish regular AppContainer from LPAC. [ADR-0015](../../../../adr/0015-tools-run-on-the-hosts-connector.md), LIT-080 and LIT-081.

## Open questions

Evidence gap: Job limits complement access restrictions; they do not replace AppContainer or process security. [Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects), [Basic limits](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-081 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Microsoft. Job Objects. Updated 14 July 2025, retrieved 2026-10-19. [Source](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Resource/process grouping and kill-on-close; not a filesystem/network boundary.

### Checks, version and read scope

Resource/process grouping and kill-on-close; not a filesystem/network boundary.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-48 — yes.** *Section 2: write-restricted token access checks and Job Objects can limit writes and resources; private desktops reduce messaging exposure.* LIT-446 and LIT-081 support these distinct controls. WRITE_RESTRICTED must actually be selected.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Resource/process grouping and kill-on-close; not a filesystem/network boundary.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Job Objects / JOBOBJECT_BASIC_LIMIT_INFORMATION / JOBOBJECT_EXTENDED_LIMIT_INFORMATION evidence within [[Skills MCP and sandboxing]]. Resource/process grouping and kill-on-close; not a filesystem/network boundary.

### Ours vs theirs

Resource/process grouping and kill-on-close; not a filesystem/network boundary. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Resource/process grouping and kill-on-close; not a filesystem/network boundary.

Related source identities: [[gem446-createrestrictedtoken-function-securitybaseapi-h|LIT-446]].
