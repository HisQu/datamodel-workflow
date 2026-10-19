---
key: acp2026resume
aliases: ["LIT-120"]
lit_ids: ["LIT-120"]
status: skimmed
relevance: core
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard_cluster
tags: ["sessions"]
---
<!-- meta -->
# Resuming of existing sessions / Session Setup

**@josevalim, author, @benbrandt, champion, Agent Client Protocol contributors** · Agent Client Protocol; exact draft/completed status retained in fullcitation · 2026

**Full citation:** @josevalim, author; @benbrandt, champion; Agent Client Protocol contributors. *Resuming of existing sessions*. ACP RFD, completed 2026-04-22; capability revision 2026-04-14. Cluster includes *Session Setup*, ACP v1, undated living specification, retrieved 2026-10-19. **URLs:** [RFD](https://agentclientprotocol.com/rfds/session-resume), [v1 session setup](https://agentclientprotocol.com/protocol/v1/session-setup).

Primary evidence: [source 1](https://agentclientprotocol.com/rfds/session-resume) · [source 2](https://agentclientprotocol.com/protocol/v1/session-setup)

Stable key: `acp2026resume` · LIT aliases: LIT-120 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-120 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-120--acp-v1-session-resume-and-load). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** @josevalim, author; @benbrandt, champion; Agent Client Protocol contributors. *Resuming of existing sessions*. ACP RFD, completed 2026-04-22; capability revision 2026-04-14. Cluster includes *Session Setup*, ACP v1, undated living specification, retrieved 2026-10-19. **URLs:** [RFD](https://agentclientprotocol.com/rfds/session-resume), [v1 session setup](https://agentclientprotocol.com/protocol/v1/session-setup).

**Report attribution:** SC-18 and the v1 part of SC-26: stabilization date and no-replay semantics. The preference for resume is the report's policy inference. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-18 | ACP v1 resume stabilized on 2026-04-22 and restores without history replay. | LIT-120 | yes |
| SC-26 | Canonical thread state, native sessions and prompt caches have distinct semantics; session reuse alone does not ensure a hit. | LIT-120, 127, 135–137 | yes |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The completed RFD separates restoration from history delivery. The current v1 specification requires clients to check `agentCapabilities.sessionCapabilities.resume`. Resume restores context and reconnects requested MCP servers without sending historical `session/update` messages before its response. Load separately requires `loadSession` and replays retained history. Resume is not a promise of persistent storage on every agent, unlimited session lifetime, successful reconstruction, or a warm model cache. These are distinct contracts.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

Resume is not a promise of persistent storage on every agent, unlimited session lifetime, successful reconstruction, or a warm model cache.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-LOG-01 — agrees with the design.** [ADR-0007](../../../../adr/0007-thread-log-and-agent-sessions.md) and [T-5](../../../../components/threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth) already make sessions caches. **Suggestion:** retain that authority and frozen-input provenance across all native restore and compaction paths; no new storage authority is needed. Evidence: LIT-120, 127–129, 136–137.

- **REC-SESSION-RESUME-01 — design differs (how).** [P-15 E-2](../../../../components/processes.md#p-15--local-first-lazy-and-memoised) names `session/load`; the report prefers no-replay resume. **Suggestion:** consider capability-gated v1 resume first, load when supported and needed, then canonical fresh reconstruction, while preserving [T-11](../../../../components/threads.md#t-11--resume-never-repeats-paid-calls-fr-wf-6). Evidence: LIT-120, 132. Resuming context must never authorize repeating an uncertain paid call.

- **REC-SESSION-RESUME-02 — new idea not yet covered.** [CAP-1/CAP-5](../../../../components/capabilities.md) currently name load, not the full restore/version contract. **Suggestion:** record negotiated protocol version and observed resume/fork/replay facts with source and date; keep v2 proposals separate from v1 support. Evidence: LIT-120–124. This follows Johannes's rejection of hardcoded provider facts.

## Open questions

Evidence gap: Resume is not a promise of persistent storage on every agent, unlimited session lifetime, successful reconstruction, or a warm model cache.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-120 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** ACP contributors. Session Setup. v1 living spec, retrieved 2026-10-19; same exact page as prior cluster. [Source](https://agentclientprotocol.com/protocol/v1/session-setup)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Separate loadSession and sessionCapabilities.resume; load and resume have different replay contracts.

### Checks, version and read scope

Separate loadSession and sessionCapabilities.resume; load and resume have different replay contracts.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-23 — no.** *Section 1: session/load and session/resume are both advertised under agentCapabilities.sessionCapabilities.* LIT-397/LIT-120 use top-level loadSession for load; sessionCapabilities.resume for resume.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Separate loadSession and sessionCapabilities.resume; load and resume have different replay contracts.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Resuming of existing sessions / Session Setup evidence within [[Skills MCP and sandboxing]]. Separate loadSession and sessionCapabilities.resume; load and resume have different replay contracts.

### Ours vs theirs

Separate loadSession and sessionCapabilities.resume; load and resume have different replay contracts. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Separate loadSession and sessionCapabilities.resume; load and resume have different replay contracts.

Related source identities: [[gem397-schema-agent-client-protocol|LIT-397]].

## Gemini report attribution: LIT-120 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Agent Client Protocol contributors; session-resume RFD authors @josevalim and @benbrandt retained from original record. *agent-client-protocol/docs/protocol/v1/session-setup.mdx at main · agentclientprotocol/agent-client-protocol · GitHub*. Publisher/platform: github.com. Session Setup v1, living specification; resume RFD completed 2026-04-22. Retrieved/checked 2026-10-19. Citation IDs: 42.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The exact GitHub page is a representation of the already verified Session Setup document. It defines new, load, resume, close and additional roots. Lifecycle support is gated by advertised capabilities. It documents MCP setup but not the report's ephemeral structured-output enforcement system.

### Checks, version and read scope

Exact session-setup.mdx: lifecycle checks, close, roots and MCP sections.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-29 | ACP v1 load, resume, close and additional roots have distinct capability-gated semantics. | yes | LIT-120, LIT-516. Load replays; resume restores without that replay; close cancels/frees resources. Optional capability objects are not plain booleans. |
| GEM-CL-CAP-30 | ACP baseline MCP stdio differs from optional HTTP/SSE support, and MCP lifecycle is revision-specific. | yes | LIT-109, LIT-120, LIT-550, LIT-111. Baseline/optional transports confirmed. DMW uses MCP 2025-11-25; modern 2026-07-28 uses different discovery. |
| GEM-CL-CAP-71 | Direct API client tool loops and ACP-agent MCP attachment occupy different layers. | yes | LIT-503, LIT-109, LIT-120, LIT-550, LIT-111. The distinction is supported. Capability discovery does not itself grant tool execution rights. |
| GEM-CL-CAP-77 | An attached MCP submit tool can capture schema-validated structured output from an ACP agent. | partly | LIT-120, LIT-524, LIT-520, LIT-550. Feasible design inference. Validation protects accepted payloads, not invocation/completion; missing or repeated submission and authorization require explicit state. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Exact session-setup.mdx: lifecycle checks, close, roots and MCP sections.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Resuming of existing sessions / Session Setup evidence within [[Provider capabilities]]. The exact GitHub page is a representation of the already verified Session Setup document.

### Ours vs theirs

It documents MCP setup but not the report's ephemeral structured-output enforcement system. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It documents MCP setup but not the report's ephemeral structured-output enforcement system.

Related source identities: [[acpndinitialization|LIT-109]], [[mcp2026discovery|LIT-111]], [[gem503-coco-ai-academic-cloud|LIT-503]], [[gem516-github-agentclientprotocol-agent-client-protocol-a-protocol-for-c|LIT-516]], [[gem520-calum-murray|LIT-520]], [[gem524-introduction-agent-client-protocol|LIT-524]], [[gem550-lifecycle-mcp-revision-2025-11-25|LIT-550]].

## Gemini report attribution: LIT-120 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** [ACP v1 restore](https://agentclientprotocol.com/protocol/v1/session-setup)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Resume avoids client history replay when advertised. Load replays retained history. The setup example returns an object rather than the report's null, and additional roots require their own capability.

### Checks, version and read scope

Load/resume responses, capability gates and Additional Workspace Roots; resume RFD and April announcement reopened.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-03 | load returns null; context compactions use a generic context/compaction update; v2 session lifecycle is an unconditional current baseline. | LIT-120 setup returns an object; LIT-123 is conditional draft v2. Earlier audit LIT-124 defines compaction_update/chunks, not a generic context event. | no |
| GEM-CL-SESSION-04 | v1 resume stabilized April 22 and omits history replay; load/resume resend intended MCP/roots. | LIT-120, reopened. Additional directories have a separate capability; context restoration need not be instantaneous. | yes |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Load/resume responses, capability gates and Additional Workspace Roots; resume RFD and April announcement reopened.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Resuming of existing sessions / Session Setup evidence within [[Sessions caching and compaction]]. Resume avoids client history replay when advertised.

### Ours vs theirs

The setup example returns an object rather than the report's null, and additional roots require their own capability. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The setup example returns an object rather than the report's null, and additional roots require their own capability.

Related source identities: [[acp2026v2sessions|LIT-123]], [[acp2026compaction|LIT-124]].
