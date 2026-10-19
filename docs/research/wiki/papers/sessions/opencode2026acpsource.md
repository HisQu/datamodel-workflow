---
key: opencode2026acpsource
aliases: ["LIT-131"]
lit_ids: ["LIT-131"]
status: skimmed
relevance: useful
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Pinned TUI commands, ACP service and request registration; code not executed"
evidence_scope: "Pinned TUI commands, ACP service and request registration; code not executed; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_source_cluster
tags: ["sessions"]
---
<!-- meta -->
# OpenCode: TUI fork commands and ACP implementation

**OpenCode contributors, anomalyco/opencode** · Official publisher material; see fullcitation · 2026

**Full citation:** OpenCode contributors, anomalyco/opencode. Source cluster at commit `ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e`, 2026-10-19 03:59:45 UTC, branch `dev`. **URLs:** [TUI session commands](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/tui/src/routes/session/index.tsx), [ACP service](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/cli/src/acp/service.ts), [request registration](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/cli/src/acp/agent.ts).

Primary evidence: [source 1](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/tui/src/routes/session/index.tsx) · [source 2](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/cli/src/acp/service.ts) · [source 3](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/cli/src/acp/agent.ts)

Stable key: `opencode2026acpsource` · LIT aliases: LIT-131 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-131 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-131--opencode-fork-and-acp-implementation). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** OpenCode contributors, anomalyco/opencode. Source cluster at commit `ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e`, 2026-10-19 03:59:45 UTC, branch `dev`. **URLs:** [TUI session commands](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/tui/src/routes/session/index.tsx), [ACP service](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/cli/src/acp/service.ts), [request registration](https://raw.githubusercontent.com/anomalyco/opencode/ba06ff9e0bf2dcefbbbc3a1d6094f3572d77c84e/packages/cli/src/acp/agent.ts).

**Report attribution:** SC-10 and SC-12. The source layout has changed from the report's unidentified snapshot. Relevant behavior is independently verified. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-01 | Harness behavior makes a canonical DMW log with disposable native sessions the right architecture. | LIT-125, 127–129, 131–132; architectural inference, consistent with ADR-0007 | partly |
| SC-10 | OpenCode offers a TUI fork command. | LIT-131 | yes |
| SC-12 | OpenCode accepts MCP configuration for new/load/resume/fork. | LIT-131 | yes |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The TUI registers a fork command. The ACP service handles new, load, resume and fork, parses supplied MCP configuration, and attaches it to the session. Load invokes history replay; resume does not. Fork creates a new native session and returns its ID. The code reports protocol version 1 with optional session capabilities. Its support for draft forking is implementation evidence, not proof that all ACP agents implement a stable fork contract.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

Load invokes history replay; resume does not. Its support for draft forking is implementation evidence, not proof that all ACP agents implement a stable fork contract.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-FORK-01 — agrees with the design.** [T-10](../../../../components/threads.md#t-10--forks) creates a canonical fork and a fresh first session. **Suggestion:** keep that portable fallback; native forks may accelerate only boundaries with a verified mapping to the requested DMW entry. Evidence: LIT-121, 128, 131, 133. No native fork is required for correctness.

## Open questions

Evidence gap: Load invokes history replay; resume does not. Its support for draft forking is implementation evidence, not proof that all ACP agents implement a stable fork contract.

Reading status: **skimmed**. Coverage: Pinned TUI commands, ACP service and request registration; code not executed. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
