---
key: acp2026compaction
aliases: ["LIT-124"]
lit_ids: ["LIT-124"]
status: skimmed
relevance: core
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard
tags: ["sessions"]
---
<!-- meta -->
# Session Compaction

**@benbrandt, Agent Client Protocol contributors** · Agent Client Protocol; exact draft/completed status retained in fullcitation · 2026

**Full citation:** @benbrandt; Agent Client Protocol contributors. *Session Compaction*. ACP RFD, **Completed** when checked; stabilization preparation dated 2026-10-06, metadata clarification 2026-10-13. **URL:** [compaction RFD](https://agentclientprotocol.com/rfds/session-compaction).

Primary evidence: [source 1](https://agentclientprotocol.com/rfds/session-compaction)

Stable key: `acp2026compaction` · LIT aliases: LIT-124 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-124 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-124--acp-compaction-lifecycle-supplementary). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** @benbrandt; Agent Client Protocol contributors. *Session Compaction*. ACP RFD, **Completed** when checked; stabilization preparation dated 2026-10-06, metadata clarification 2026-10-13. **URL:** [compaction RFD](https://agentclientprotocol.com/rfds/session-compaction).

**Report attribution:** Supplement S-02. The report discusses provider hooks and a DMW capsule but omits this common lifecycle signal. It is not evidence that ACP can export a portable complete context. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-38 | A natural-language compaction summary can lose details and should not be treated as exact history. | LIT-125; no universal losslessness guarantee in LIT-124/136 | yes |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The completed document defines ID-addressed `compaction_update` and `compaction_summary_chunk` events. A client can correlate progress and an optional displayable summary. In v1, the client advertises `clientCapabilities.session.compaction`; v2 needs no added capability. Summary patches can replace or clear prior content. The summary is explicitly not the agent's complete replacement history. It can omit role-bearing items, hidden instructions or encrypted state. A lifecycle event and `usage_update` report different facts.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

In v1, the client advertises `clientCapabilities.session.compaction`; v2 needs no added capability. The summary is explicitly not the agent's complete replacement history. A lifecycle event and `usage_update` report different facts.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-RESUME-02 — new idea not yet covered.** [CAP-1/CAP-5](../../../../components/capabilities.md) currently name load, not the full restore/version contract. **Suggestion:** record negotiated protocol version and observed resume/fork/replay facts with source and date; keep v2 proposals separate from v1 support. Evidence: LIT-120–124. This follows Johannes's rejection of hardcoded provider facts.

- **REC-SESSION-COMPACT-01 — design differs (how).** [CN-5](../../../../components/connector.md#cn-5--running-a-turn-through-acp-the-subscription-route) records a compaction signal but does not describe complete ID/chunk patch handling. **Suggestion:** consider the completed ACP lifecycle contract and preserve optional display summaries as observations; never mistake them for exact replacement model history. Evidence: LIT-124, 126, 136. Native automatic compaction may occur between DMW-selected epochs.

## Open questions

Evidence gap: In v1, the client advertises `clientCapabilities.session.compaction`; v2 needs no added capability. The summary is explicitly not the agent's complete replacement history. A lifecycle event and `usage_update` report different facts.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-124 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** ACP contributors; @benbrandt. Session Compaction. Completed RFD, retrieved 2026-10-19. [Source](https://agentclientprotocol.com/rfds/session-compaction)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Capability-gated compaction events; a display summary is not complete portable agent state.

### Checks, version and read scope

Capability-gated compaction events; a display summary is not complete portable agent state.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-25 — partly.** *Section 1: sending Resource content avoids disk reads and all agents stream thoughts/plans/compaction notices.* Embedded content is capability-dependent. Compaction requires a client capability (LIT-124/LIT-397); optional event support and fewer disk reads are not universal guarantees.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Capability-gated compaction events; a display summary is not complete portable agent state.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Session Compaction evidence within [[Skills MCP and sandboxing]]. Capability-gated compaction events; a display summary is not complete portable agent state.

### Ours vs theirs

Capability-gated compaction events; a display summary is not complete portable agent state. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Capability-gated compaction events; a display summary is not complete portable agent state.

Related source identities: [[gem397-schema-agent-client-protocol|LIT-397]].
