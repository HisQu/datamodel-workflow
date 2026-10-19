---
key: anthropicndcompacthooks
aliases: ["LIT-126"]
lit_ids: ["LIT-126"]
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
# Hooks reference

**Anthropic** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Anthropic. *Hooks reference*, sections PreCompact and PostCompact. Claude Code documentation, undated living document, retrieved 2026-10-19. **URL:** [hook reference](https://code.claude.com/docs/en/hooks#precompact).

Primary evidence: [source 1](https://code.claude.com/docs/en/hooks#precompact)

Stable key: `anthropicndcompacthooks` · LIT aliases: LIT-126 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-126 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-126--claude-code-compaction-hooks). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Anthropic. *Hooks reference*, sections PreCompact and PostCompact. Claude Code documentation, undated living document, retrieved 2026-10-19. **URL:** [hook reference](https://code.claude.com/docs/en/hooks#precompact).

**Report attribution:** SC-05. Capturing a summary and validating selected DMW invariants are application proposals; the hook fields themselves are documented. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-05 | PreCompact/PostCompact exist; the latter supplies `compact_summary`. | LIT-126 | yes |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

PreCompact receives the trigger and custom instructions and can block compaction. Blocking after a context-limit failure can surface that failure. PostCompact receives `compact_summary` and can perform follow-up work, but has no decision control over the completed compaction. A hook can therefore provide observability and a retained text projection. The source offers no guarantee that this summary is complete, portable between models, or sufficient to reconstruct hidden runtime state.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

PostCompact receives `compact_summary` and can perform follow-up work, but has no decision control over the completed compaction. The source offers no guarantee that this summary is complete, portable between models, or sufficient to reconstruct hidden runtime state.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-COMPACT-01 — design differs (how).** [CN-5](../../../../components/connector.md#cn-5--running-a-turn-through-acp-the-subscription-route) records a compaction signal but does not describe complete ID/chunk patch handling. **Suggestion:** consider the completed ACP lifecycle contract and preserve optional display summaries as observations; never mistake them for exact replacement model history. Evidence: LIT-124, 126, 136. Native automatic compaction may occur between DMW-selected epochs.

## Open questions

Evidence gap: PostCompact receives `compact_summary` and can perform follow-up work, but has no decision control over the completed compaction. The source offers no guarantee that this summary is complete, portable between models, or sufficient to reconstruct hidden runtime state.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
