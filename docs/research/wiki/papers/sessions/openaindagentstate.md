---
key: openaindagentstate
aliases: ["LIT-137"]
lit_ids: ["LIT-137"]
status: skimmed
relevance: useful
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation
tags: ["sessions"]
---
<!-- meta -->
# Results and state

**OpenAI** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** OpenAI. *Results and state*. Agents SDK guide, official API documentation, undated living document, retrieved 2026-10-19. **URL:** [official SDK guide](https://developers.openai.com/api/docs/guides/agents/results).

Primary evidence: [source 1](https://developers.openai.com/api/docs/guides/agents/results)

Stable key: `openaindagentstate` · LIT aliases: LIT-137 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-137 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-137--openai-agents-sdk-state-supplementary). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** OpenAI. *Results and state*. Agents SDK guide, official API documentation, undated living document, retrieved 2026-10-19. **URL:** [official SDK guide](https://developers.openai.com/api/docs/guides/agents/results).

**Report attribution:** Supplement S-05, related to the distinction in SC-26. This source was added for SDK comparison, rather than presented as an original report citation. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-26 | Canonical thread state, native sessions and prompt caches have distinct semantics; session reuse alone does not ensure a hit. | LIT-120, 127, 135–137 | yes |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The guide distinguishes application-owned history, SDK session persistence, provider-managed response chaining and serialized interrupted-run state. It advises keeping the chosen continuation mode consistent. An interrupted run with pending approvals is not a completed answer. This supplies a useful vocabulary for DMW: a native session transcript, a provider continuation ID and a suspended workflow are different forms of state. The guide does not prescribe DMW's storage authority or prove a capsule format sufficient.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

An interrupted run with pending approvals is not a completed answer. This supplies a useful vocabulary for DMW: a native session transcript, a provider continuation ID and a suspended workflow are different forms of state. The guide does not prescribe DMW's storage authority or prove a capsule format sufficient.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-LOG-01 — agrees with the design.** [ADR-0007](../../../../adr/0007-thread-log-and-agent-sessions.md) and [T-5](../../../../components/threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth) already make sessions caches. **Suggestion:** retain that authority and frozen-input provenance across all native restore and compaction paths; no new storage authority is needed. Evidence: LIT-120, 127–129, 136–137.

- **REC-SESSION-USAGE-01 — agrees with the design.** [T-12](../../../../components/threads.md#t-12--usage-fr-conn-7) records per-exchange usage and nulls for unknowns. **Suggestion:** retain provider-specific raw categories alongside normalized cache reads/writes, actual versus estimated costs, source, currency and a dated pricing reference; avoid double-counting cached input. Evidence: LIT-122, 134–139. Cumulative cost differences are reliable only across compatible observations with no reset or shared-session ambiguity.

## Open questions

Evidence gap: An interrupted run with pending approvals is not a completed answer. This supplies a useful vocabulary for DMW: a native session transcript, a provider continuation ID and a suspended workflow are different forms of state. The guide does not prescribe DMW's storage authority or prove a capsule format sufficient.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
