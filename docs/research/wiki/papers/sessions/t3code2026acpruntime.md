---
key: t3code2026acpruntime
aliases: ["LIT-132"]
lit_ids: ["LIT-132"]
status: skimmed
relevance: useful
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Pinned client, adapter, runtime and switching design; code not executed"
evidence_scope: "Pinned client, adapter, runtime and switching design; code not executed; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_source_cluster
tags: ["sessions"]
---
<!-- meta -->
# T3 Code: ACP client, runtime, Antigravity preference and provider-switching design

**T3 Code contributors, pingdotgg/t3code** · Official publisher material; see fullcitation · 2026

**Full citation:** T3 Code contributors, pingdotgg/t3code. Source cluster at commit `1451e7cb23034d29774338608368a15d8845df36`, 2026-10-19 06:03:58 UTC. **URLs:** [effect-acp client](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/packages/effect-acp/src/client.ts), [Antigravity adapter](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/apps/server/src/orchestration-v2/Adapters/AntigravityAdapterV2.ts), [ACP runtime](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/packages/provider-acp/src/server/AcpSessionRuntime.ts), [provider switching design](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/docs/orchestration-v2/provider-switching-and-context.md).

Primary evidence: [source 1](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/packages/effect-acp/src/client.ts) · [source 2](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/apps/server/src/orchestration-v2/Adapters/AntigravityAdapterV2.ts) · [source 3](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/packages/provider-acp/src/server/AcpSessionRuntime.ts) · [source 4](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/docs/orchestration-v2/provider-switching-and-context.md)

Stable key: `t3code2026acpruntime` · LIT aliases: LIT-132 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-132 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-132--t3-code-acp-client-runtime-and-antigravity-preference). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** T3 Code contributors, pingdotgg/t3code. Source cluster at commit `1451e7cb23034d29774338608368a15d8845df36`, 2026-10-19 06:03:58 UTC. **URLs:** [effect-acp client](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/packages/effect-acp/src/client.ts), [Antigravity adapter](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/apps/server/src/orchestration-v2/Adapters/AntigravityAdapterV2.ts), [ACP runtime](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/packages/provider-acp/src/server/AcpSessionRuntime.ts), [provider switching design](https://raw.githubusercontent.com/pingdotgg/t3code/1451e7cb23034d29774338608368a15d8845df36/docs/orchestration-v2/provider-switching-and-context.md).

**Report attribution:** SC-14–SC-16. Avoiding replay means avoiding historical event delivery, not re-executing historical tool calls. No DMW latency result follows from the flag. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-01 | Harness behavior makes a canonical DMW log with disposable native sessions the right architecture. | LIT-125, 127–129, 131–132; architectural inference, consistent with ADR-0007 | partly |
| SC-14 | T3 effect-acp exposes resume and fork methods. | LIT-132 | yes |
| SC-15 | T3 Antigravity prefers resume to avoid historical tool-event replay. | LIT-132 | yes |
| SC-16 | T3 runtime distinguishes a stored native session ID and load/resume operations. | LIT-132 | yes |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The client exposes resume and fork. The Antigravity adapter sets `preferResumeSession: true` with a comment about avoiding tool-history replay. The runtime distinguishes restore methods and capability support. The client also translates load compatibility calls into v2 resume with replay. The switching document recommends reusing a prior provider thread plus a delta, with full-summary fallback for failure or incompatibility. That document is design advice, while the adapter flag is executable source.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

The client exposes resume and fork. The Antigravity adapter sets `preferResumeSession: true` with a comment about avoiding tool-history replay. The runtime distinguishes restore methods and capability support. The client also translates load compatibility calls into v2 resume with replay. The switching document recommends reusing a prior provider thread plus a delta, with full-summary fallback for failure or incompatibility. That document is design advice, while the adapter flag is executable source.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-RESUME-01 — design differs (how).** [P-15 E-2](../../../../components/processes.md#p-15--local-first-lazy-and-memoised) names `session/load`; the report prefers no-replay resume. **Suggestion:** consider capability-gated v1 resume first, load when supported and needed, then canonical fresh reconstruction, while preserving [T-11](../../../../components/threads.md#t-11--resume-never-repeats-paid-calls-fr-wf-6). Evidence: LIT-120, 132. Resuming context must never authorize repeating an uncertain paid call.

- **REC-SESSION-DELTA-01 — agrees with the design.** [P-15 E-3](../../../../components/processes.md#p-15--local-first-lazy-and-memoised) already records `seen_through_entry` and renders deterministic deltas. **Suggestion:** advance coverage only after the corresponding accepted result, and validate it against the selected ancestor path before reuse. This preserves factual provenance and avoids treating sibling activity as changes to the parent. Evidence: LIT-132; coverage correctness is a DMW invariant to test.

## Open questions

Evidence gap: The client exposes resume and fork. The Antigravity adapter sets `preferResumeSession: true` with a comment about avoiding tool-history replay. The runtime distinguishes restore methods and capability support. The client also translates load compatibility calls into v2 resume with replay. The switching document recommends reusing a prior provider thread plus a delta, with full-summary fallback for failure or incompatibility. That document is design advice, while the adapter flag is executable source.

Reading status: **skimmed**. Coverage: Pinned client, adapter, runtime and switching design; code not executed. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
