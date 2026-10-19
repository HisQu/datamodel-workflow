---
key: openaindappserver
aliases: ["LIT-128"]
lit_ids: ["LIT-128"]
status: skimmed
relevance: core
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation
tags: ["sessions"]
---
<!-- meta -->
# Codex App Server

**OpenAI** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** OpenAI. *Codex App Server*. Official developer documentation, undated living document, retrieved 2026-10-19. **URL:** [official App Server documentation](https://learn.chatgpt.com/docs/app-server) (the developer-site URL redirects here).

Primary evidence: [source 1](https://learn.chatgpt.com/docs/app-server)

Stable key: `openaindappserver` · LIT aliases: LIT-128 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-128 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-128--codex-app-server-lifecycle). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** OpenAI. *Codex App Server*. Official developer documentation, undated living document, retrieved 2026-10-19. **URL:** [official App Server documentation](https://learn.chatgpt.com/docs/app-server) (the developer-site URL redirects here).

**Report attribution:** SC-07–SC-08 and corroboration of the general Codex paragraph. Completed-turn native forks do not equal arbitrary DMW-entry forks. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-01 | Harness behavior makes a canonical DMW log with disposable native sessions the right architecture. | LIT-125, 127–129, 131–132; architectural inference, consistent with ADR-0007 | partly |
| SC-07 | Codex offers saved-chat resume, current-chat fork and context compaction. | LIT-128–129 | yes |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The interface exposes thread start, resume, fork and compaction. Persistent histories can be paginated. Fork can copy through a completed `lastTurnId`, inclusive; an in-progress boundary is rejected. Manual compaction acknowledges immediately and reports completion through later lifecycle events. Native Codex thread identity and its live session-tree root are distinct fields. These documented methods establish real lifecycle support without proving the report's exact Rust enumeration.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

The interface exposes thread start, resume, fork and compaction. Persistent histories can be paginated. Fork can copy through a completed `lastTurnId`, inclusive; an in-progress boundary is rejected. Manual compaction acknowledges immediately and reports completion through later lifecycle events. Native Codex thread identity and its live session-tree root are distinct fields. These documented methods establish real lifecycle support without proving the report's exact Rust enumeration.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-LOG-01 — agrees with the design.** [ADR-0007](../../../../adr/0007-thread-log-and-agent-sessions.md) and [T-5](../../../../components/threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth) already make sessions caches. **Suggestion:** retain that authority and frozen-input provenance across all native restore and compaction paths; no new storage authority is needed. Evidence: LIT-120, 127–129, 136–137.

- **REC-SESSION-FORK-01 — agrees with the design.** [T-10](../../../../components/threads.md#t-10--forks) creates a canonical fork and a fresh first session. **Suggestion:** keep that portable fallback; native forks may accelerate only boundaries with a verified mapping to the requested DMW entry. Evidence: LIT-121, 128, 131, 133. No native fork is required for correctness.

## Open questions

Evidence gap: The interface exposes thread start, resume, fork and compaction. Persistent histories can be paginated. Fork can copy through a completed `lastTurnId`, inclusive; an in-progress boundary is rejected. Manual compaction acknowledges immediately and reports completion through later lifecycle events. Native Codex thread identity and its live session-tree root are distinct fields. These documented methods establish real lifecycle support without proving the report's exact Rust enumeration.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
