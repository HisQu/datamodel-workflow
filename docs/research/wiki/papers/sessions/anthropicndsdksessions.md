---
key: anthropicndsdksessions
aliases: ["LIT-127"]
lit_ids: ["LIT-127"]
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
# Work with sessions

**Anthropic** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Anthropic. *Work with sessions*. Claude Agent SDK documentation, undated living document, retrieved 2026-10-19. **URL:** [sessions guide](https://code.claude.com/docs/en/agent-sdk/sessions) (opened through the older platform URL, which redirects here).

Primary evidence: [source 1](https://code.claude.com/docs/en/agent-sdk/sessions)

Stable key: `anthropicndsdksessions` · LIT aliases: LIT-127 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-127 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-127--claude-agent-sdk-sessions-supplementary-detail). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Anthropic. *Work with sessions*. Claude Agent SDK documentation, undated living document, retrieved 2026-10-19. **URL:** [sessions guide](https://code.claude.com/docs/en/agent-sdk/sessions) (opened through the older platform URL, which redirects here).

**Report attribution:** Supplement S-03 and bounded corroboration for SC-02/SC-26. For DMW, an explicit app-to-native ID mapping is safer than choosing whichever directory session is most recent. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-01 | Harness behavior makes a canonical DMW log with disposable native sessions the right architecture. | LIT-125, 127–129, 131–132; architectural inference, consistent with ADR-0007 | partly |
| SC-02 | Claude continue/resume retains the ID; fork creates a new history copy. | LIT-125, 127 | yes |
| SC-26 | Canonical thread state, native sessions and prompt caches have distinct semantics; session reuse alone does not ensure a hit. | LIT-120, 127, 135–137 | yes |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

SDK transcripts persist conversation history on disk by default. Continue selects the most recent session in a directory; explicit resume selects an ID. Fork copies history without changing the original. Sessions preserve conversation, not filesystem state. Across hosts, the guide offers transcript transfer or reconstructing application state in a fresh prompt, describing the latter as often more robust. These are harness facilities, not a cross-provider export format.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

Sessions preserve conversation, not filesystem state. These are harness facilities, not a cross-provider export format.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-LOG-01 — agrees with the design.** [ADR-0007](../../../../adr/0007-thread-log-and-agent-sessions.md) and [T-5](../../../../components/threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth) already make sessions caches. **Suggestion:** retain that authority and frozen-input provenance across all native restore and compaction paths; no new storage authority is needed. Evidence: LIT-120, 127–129, 136–137.

## Open questions

Evidence gap: Sessions preserve conversation, not filesystem state. These are harness facilities, not a cross-provider export format.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
