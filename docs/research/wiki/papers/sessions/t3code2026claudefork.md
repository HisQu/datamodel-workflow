---
key: t3code2026claudefork
aliases: ["LIT-133"]
lit_ids: ["LIT-133"]
status: skimmed
relevance: useful
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Pinned fork/rollback regression test cases; tests not executed"
evidence_scope: "Pinned fork/rollback regression test cases; tests not executed; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_source
tags: ["sessions"]
---
<!-- meta -->
# ClaudeAdapterV2.test.ts

**T3 Code contributors, pingdotgg/t3code** · Official publisher material; see fullcitation · 2026

**Full citation:** T3 Code contributors, pingdotgg/t3code. *ClaudeAdapterV2.test.ts*, same commit and date as LIT-132. **URL:** [upstream tests](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.test.ts).

Primary evidence: [source 1](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.test.ts)

Stable key: `t3code2026claudefork` · LIT aliases: LIT-133 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-133 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-133--t3-code-claude-fork-and-rollback-tests). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** T3 Code contributors, pingdotgg/t3code. *ClaudeAdapterV2.test.ts*, same commit and date as LIT-132. **URL:** [upstream tests](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.test.ts).

**Report attribution:** SC-17, which groups the claim about explicit Claude `resumeSessionAt`/`forkSession` tests. The broader test claim is corroborated; the exact cited snapshot and implied equivalence of boundary semantics remain unproven. **Identity:** verified independently. **Support:** partly. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-17 | T3 Claude tests establish the cited resume-at/fork rollback cases as equivalents of collaborative Thread boundaries. | LIT-133; native tests exist, exact original case and boundary equivalence not established | partly |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The file includes a test for forking at an assistant cursor and resuming the child. Other cases check rollback boundaries and ensure a subagent message is not mistaken for the main conversation's resume cursor. One assertion explicitly requires `resumeSessionAt` to be absent when the whole transcript should be resumed. This supports careful native cursor mapping. It does not recover the report's precise earlier test or establish that every desired DMW boundary has a native cursor.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

Other cases check rollback boundaries and ensure a subagent message is not mistaken for the main conversation's resume cursor. It does not recover the report's precise earlier test or establish that every desired DMW boundary has a native cursor.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-FORK-01 — agrees with the design.** [T-10](../../../../components/threads.md#t-10--forks) creates a canonical fork and a fresh first session. **Suggestion:** keep that portable fallback; native forks may accelerate only boundaries with a verified mapping to the requested DMW entry. Evidence: LIT-121, 128, 131, 133. No native fork is required for correctness.

## Open questions

Evidence gap: Other cases check rollback boundaries and ensure a subagent message is not mistaken for the main conversation's resume cursor. It does not recover the report's precise earlier test or establish that every desired DMW boundary has a native cursor.

Reading status: **skimmed**. Coverage: Pinned fork/rollback regression test cases; tests not executed. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
