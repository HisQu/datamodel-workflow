---
key: acp2026v2sessions
aliases: ["LIT-123"]
lit_ids: ["LIT-123"]
status: skimmed
relevance: useful
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard_draft_cluster
tags: ["sessions"]
---
<!-- meta -->
# v2 Session Resume Replay / v2 Required Session Methods

**@benbrandt, Agent Client Protocol contributors** · Agent Client Protocol; exact draft/completed status retained in fullcitation · 2026

**Full citation:** @benbrandt; Agent Client Protocol contributors. *v2 Session Resume Replay* and *v2 Required Session Methods*. ACP v2 RFDs, listed under **Active**, rather than Completed; replay revision 2026-10-13. **URLs:** [resume replay](https://agentclientprotocol.com/rfds/v2/session-resume-replay), [required methods](https://agentclientprotocol.com/rfds/v2/required-session-methods).

Primary evidence: [source 1](https://agentclientprotocol.com/rfds/v2/session-resume-replay) · [source 2](https://agentclientprotocol.com/rfds/v2/required-session-methods)

Stable key: `acp2026v2sessions` · LIT aliases: LIT-123 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-123 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-123--acp-v2-session-proposals-supplementary). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** @benbrandt; Agent Client Protocol contributors. *v2 Session Resume Replay* and *v2 Required Session Methods*. ACP v2 RFDs, listed under **Active**, rather than Completed; replay revision 2026-10-13. **URLs:** [resume replay](https://agentclientprotocol.com/rfds/v2/session-resume-replay), [required methods](https://agentclientprotocol.com/rfds/v2/required-session-methods).

**Report attribution:** Supplement S-01. The report gives the v1 distinction without this newer version boundary. It does not explicitly claim v2 semantics. **Identity:** verified. **Support:** yes for this bounded update. **Checked:** 2026-10-19.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

These v2 proposals merge load into resume. Omitting `replayFrom`, or setting it to null, means no replay. `{type: "start"}` requests retained history. Unsupported cursors must fail rather than silently resume differently. The proposed v2 session capability implies a baseline lifecycle instead of separate v1 markers. This is useful migration evidence, but its Active status must remain visible. A v1 client must not assume v2's surface.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

Omitting `replayFrom`, or setting it to null, means no replay. `{type: "start"}` requests retained history. Unsupported cursors must fail rather than silently resume differently. A v1 client must not assume v2's surface.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-RESUME-02 — new idea not yet covered.** [CAP-1/CAP-5](../../../../components/capabilities.md) currently name load, not the full restore/version contract. **Suggestion:** record negotiated protocol version and observed resume/fork/replay facts with source and date; keep v2 proposals separate from v1 support. Evidence: LIT-120–124. This follows Johannes's rejection of hardcoded provider facts.

## Open questions

Evidence gap: Omitting `replayFrom`, or setting it to null, means no replay. `{type: "start"}` requests retained history. Unsupported cursors must fail rather than silently resume differently. A v1 client must not assume v2's surface.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-123 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** [ACP v2 session proposal](https://agentclientprotocol.com/rfds/v2/required-session-methods)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The required lifecycle applies to agents advertising the proposed v2 session capability. It is draft v2 behavior, not unconditional stable-v1 baseline support.

### Checks, version and read scope

Elevator pitch, capability condition and replay/load transition.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-03 | load returns null; context compactions use a generic context/compaction update; v2 session lifecycle is an unconditional current baseline. | LIT-120 setup returns an object; LIT-123 is conditional draft v2. Earlier audit LIT-124 defines compaction_update/chunks, not a generic context event. | no |

### Numbers and setup limits

The required lifecycle applies to agents advertising the proposed v2 session capability. It is draft v2 behavior, not unconditional stable-v1 baseline support.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for v2 Session Resume Replay / v2 Required Session Methods evidence within [[Sessions caching and compaction]]. The required lifecycle applies to agents advertising the proposed v2 session capability.

### Ours vs theirs

The required lifecycle applies to agents advertising the proposed v2 session capability. It is draft v2 behavior, not unconditional stable-v1 baseline support. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The required lifecycle applies to agents advertising the proposed v2 session capability. It is draft v2 behavior, not unconditional stable-v1 baseline support.

Related source identities: [[acp2026resume|LIT-120]], [[acp2026compaction|LIT-124]].
