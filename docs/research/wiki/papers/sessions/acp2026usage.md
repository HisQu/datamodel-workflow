---
key: acp2026usage
aliases: ["LIT-122"]
lit_ids: ["LIT-122"]
status: skimmed
relevance: useful
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard_cluster
tags: ["sessions"]
---
<!-- meta -->
# Session Context Size and Cost / End-Turn Token Usage

**@ahmedhesham6, author, @benbrandt, champion, Agent Client Protocol contributors** · Agent Client Protocol; exact draft/completed status retained in fullcitation · 2026

**Full citation:** @ahmedhesham6, author; @benbrandt, champion; Agent Client Protocol contributors. *Session Context Size and Cost*, completed 2026-06-05; and *End-Turn Token Usage*, Draft, split out 2026-06-02. ACP RFD cluster. **URLs:** [session usage](https://agentclientprotocol.com/rfds/session-usage), [end-turn usage](https://agentclientprotocol.com/rfds/end-turn-token-usage).

Primary evidence: [source 1](https://agentclientprotocol.com/rfds/session-usage) · [source 2](https://agentclientprotocol.com/rfds/end-turn-token-usage)

Stable key: `acp2026usage` · LIT aliases: LIT-122 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-122 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-122--acp-session-usage-and-unfinished-turn-accounting). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** @ahmedhesham6, author; @benbrandt, champion; Agent Client Protocol contributors. *Session Context Size and Cost*, completed 2026-06-05; and *End-Turn Token Usage*, Draft, split out 2026-06-02. ACP RFD cluster. **URLs:** [session usage](https://agentclientprotocol.com/rfds/session-usage), [end-turn usage](https://agentclientprotocol.com/rfds/end-turn-token-usage).

**Report attribution:** SC-21–SC-25. Session-level reporting and warning bands are supported. Interpreting the bands as an automatic DMW governor is an additional proposal. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-21 | Stable `usage_update` reports used context, context size and optional cumulative currency cost. | LIT-122 | yes |
| SC-22 | ACP recommends warning bands at 75%, 90% and above 95%. | LIT-122 | yes |
| SC-23 | Those bands justify preparing/forcing DMW compaction or handoff at the same thresholds. | LIT-122 supports warnings, not this automatic policy | partly |
| SC-24 | Session usage does not define stable detailed turn-token accounting. | LIT-122 | yes |
| SC-25 | Cache-hit tokens still count toward context-window occupancy. | LIT-122 | yes |

## Numbers

Recommended display bands: below 75%, 75–90%, 90–95%, above 95%. They are not mandatory compaction thresholds.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

`usage_update` reports required `used` and `size` values plus optional cumulative cost and explicit currency. Sending this update is optional. The size must be meaningful and non-null. Cached tokens still occupy context. The document suggests display bands below 75%, 75–90%, 90–95% and above 95%. Those are recommended client warnings, not mandatory compaction triggers. The separate turn-accounting draft explicitly leaves token categories and per-turn versus cumulative semantics unresolved.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

Those are recommended client warnings, not mandatory compaction triggers.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-RESUME-02 — new idea not yet covered.** [CAP-1/CAP-5](../../../../components/capabilities.md) currently name load, not the full restore/version contract. **Suggestion:** record negotiated protocol version and observed resume/fork/replay facts with source and date; keep v2 proposals separate from v1 support. Evidence: LIT-120–124. This follows Johannes's rejection of hardcoded provider facts.

- **REC-SESSION-USAGE-01 — agrees with the design.** [T-12](../../../../components/threads.md#t-12--usage-fr-conn-7) records per-exchange usage and nulls for unknowns. **Suggestion:** retain provider-specific raw categories alongside normalized cache reads/writes, actual versus estimated costs, source, currency and a dated pricing reference; avoid double-counting cached input. Evidence: LIT-122, 134–139. Cumulative cost differences are reliable only across compatible observations with no reset or shared-session ambiguity.

- **REC-SESSION-BUDGET-01 — new idea not yet covered.** [T-12/Q-50](../../../../components/threads.md#t-12--usage-fr-conn-7) leaves budgets open. **Suggestion:** present configurable money/context/turn/operation limits and possible parent/branch reservations to Johannes as a separate decision; keep warning percentages as configurable advice rather than automatic routing or forced compaction. Evidence: LIT-122; the report's reservation policy is untested. Unknown cost cannot honestly enforce a strict monetary ceiling.

## Open questions

Evidence gap: Those are recommended client warnings, not mandatory compaction triggers.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
