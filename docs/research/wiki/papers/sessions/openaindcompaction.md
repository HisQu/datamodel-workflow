---
key: openaindcompaction
aliases: ["LIT-136"]
lit_ids: ["LIT-136"]
status: skimmed
relevance: core
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation_cluster
tags: ["sessions"]
---
<!-- meta -->
# Compaction / Conversation state / Data controls in the OpenAI platform

**OpenAI** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** OpenAI. *Compaction*, *Conversation state* and *Data controls in the OpenAI platform*. Official API documentation cluster, undated living documents, retrieved 2026-10-19. **URLs:** [compaction](https://developers.openai.com/api/docs/guides/compaction), [conversation state](https://developers.openai.com/api/docs/guides/conversation-state), [data controls](https://developers.openai.com/api/docs/guides/your-data).

Primary evidence: [source 1](https://developers.openai.com/api/docs/guides/compaction) · [source 2](https://developers.openai.com/api/docs/guides/conversation-state) · [source 3](https://developers.openai.com/api/docs/guides/your-data)

Stable key: `openaindcompaction` · LIT aliases: LIT-136 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-136 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-136--openai-compaction-conversation-state-and-persistence). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** OpenAI. *Compaction*, *Conversation state* and *Data controls in the OpenAI platform*. Official API documentation cluster, undated living documents, retrieved 2026-10-19. **URLs:** [compaction](https://developers.openai.com/api/docs/guides/compaction), [conversation state](https://developers.openai.com/api/docs/guides/conversation-state), [data controls](https://developers.openai.com/api/docs/guides/your-data).

**Report attribution:** Supplement S-04 and clarification of SC-26/SC-39. The report's layer separation is supported. Treating all three lifetimes as one would be wrong. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-26 | Canonical thread state, native sessions and prompt caches have distinct semantics; session reuse alone does not ensure a hit. | LIT-120, 127, 135–137 | yes |

## Numbers

Default Responses state at least 30 days; Conversations until deletion; separate GPU-local prompt-cache maximum 24 hours. These are different lifetimes.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Responses supports threshold-driven and standalone compaction. Returned compacted windows can contain retained items plus an opaque encrypted item; standalone output should be passed on intact. This is not an inspectable portable DMW summary. Provider-managed continuation reduces client resending, but prior input in a response chain remains billed. Responses application state, Conversations persistence and prompt-cache retention have different rules. The checked controls page describes default stored Responses state of at least 30 days, Conversations until deletion, and a separate maximum 24-hour GPU-local cache retention. A minimum cache TTL is not that maximum retention period.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

This is not an inspectable portable DMW summary. Responses application state, Conversations persistence and prompt-cache retention have different rules. A minimum cache TTL is not that maximum retention period.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-LOG-01 — agrees with the design.** [ADR-0007](../../../../adr/0007-thread-log-and-agent-sessions.md) and [T-5](../../../../components/threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth) already make sessions caches. **Suggestion:** retain that authority and frozen-input provenance across all native restore and compaction paths; no new storage authority is needed. Evidence: LIT-120, 127–129, 136–137.

- **REC-SESSION-COMPACT-01 — design differs (how).** [CN-5](../../../../components/connector.md#cn-5--running-a-turn-through-acp-the-subscription-route) records a compaction signal but does not describe complete ID/chunk patch handling. **Suggestion:** consider the completed ACP lifecycle contract and preserve optional display summaries as observations; never mistake them for exact replacement model history. Evidence: LIT-124, 126, 136. Native automatic compaction may occur between DMW-selected epochs.

- **REC-SESSION-COMPACT-02 — new idea not yet covered.** The report recommends stable compaction epochs. **Suggestion:** compare total token cost and quality before choosing an epoch policy; a reduced context can save money despite a cache miss. [T-4](../../../../components/threads.md#t-4--turns-and-frozen-input) can record the selected method/version. Evidence: LIT-135–136; SC-47 remains conditional.

- **REC-SESSION-USAGE-01 — agrees with the design.** [T-12](../../../../components/threads.md#t-12--usage-fr-conn-7) records per-exchange usage and nulls for unknowns. **Suggestion:** retain provider-specific raw categories alongside normalized cache reads/writes, actual versus estimated costs, source, currency and a dated pricing reference; avoid double-counting cached input. Evidence: LIT-122, 134–139. Cumulative cost differences are reliable only across compatible observations with no reset or shared-session ambiguity.

## Open questions

Evidence gap: This is not an inspectable portable DMW summary. Responses application state, Conversations persistence and prompt-cache retention have different rules. A minimum cache TTL is not that maximum retention period.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
