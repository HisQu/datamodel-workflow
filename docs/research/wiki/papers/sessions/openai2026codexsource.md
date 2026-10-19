---
key: openai2026codexsource
aliases: ["LIT-129"]
lit_ids: ["LIT-129"]
status: skimmed
relevance: useful
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Pinned slash commands, rollout reconstruction, resume/fork test source; tests not executed"
evidence_scope: "Pinned slash commands, rollout reconstruction, resume/fork test source; tests not executed; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_source_cluster
tags: ["sessions"]
---
<!-- meta -->
# Codex: slash commands, rollout reconstruction and resume/fork tests

**OpenAI, Codex contributors** · Official publisher material; see fullcitation · 2026

**Full citation:** OpenAI and Codex contributors. *Codex*, source cluster at commit `eb354a928b347856055b29fb55ecd740addf8f77`, upstream commit time 2026-10-19 10:22:38 UTC. Publisher: official GitHub repository. **URLs:** [slash commands](https://raw.githubusercontent.com/openai/codex/eb354a928b347856055b29fb55ecd740addf8f77/codex-rs/tui/src/slash_command.rs), [rollout reconstruction](https://raw.githubusercontent.com/openai/codex/eb354a928b347856055b29fb55ecd740addf8f77/codex-rs/core/src/session/rollout_reconstruction.rs), [resume/fork tests](https://raw.githubusercontent.com/openai/codex/eb354a928b347856055b29fb55ecd740addf8f77/codex-rs/core/tests/suite/compact_resume_fork.rs).

Primary evidence: [source 1](https://raw.githubusercontent.com/openai/codex/eb354a928b347856055b29fb55ecd740addf8f77/codex-rs/tui/src/slash_command.rs) · [source 2](https://raw.githubusercontent.com/openai/codex/eb354a928b347856055b29fb55ecd740addf8f77/codex-rs/core/src/session/rollout_reconstruction.rs) · [source 3](https://raw.githubusercontent.com/openai/codex/eb354a928b347856055b29fb55ecd740addf8f77/codex-rs/core/tests/suite/compact_resume_fork.rs)

Stable key: `openai2026codexsource` · LIT aliases: LIT-129 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-129 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-129--codex-source-and-reconstruction-tests). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** OpenAI and Codex contributors. *Codex*, source cluster at commit `eb354a928b347856055b29fb55ecd740addf8f77`, upstream commit time 2026-10-19 10:22:38 UTC. Publisher: official GitHub repository. **URLs:** [slash commands](https://raw.githubusercontent.com/openai/codex/eb354a928b347856055b29fb55ecd740addf8f77/codex-rs/tui/src/slash_command.rs), [rollout reconstruction](https://raw.githubusercontent.com/openai/codex/eb354a928b347856055b29fb55ecd740addf8f77/codex-rs/core/src/session/rollout_reconstruction.rs), [resume/fork tests](https://raw.githubusercontent.com/openai/codex/eb354a928b347856055b29fb55ecd740addf8f77/codex-rs/core/tests/suite/compact_resume_fork.rs).

**Report attribution:** SC-07–SC-08. This independently resolves the substantive slash-command and reconstruction references, without claiming the report's opaque file markers identify this commit. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-01 | Harness behavior makes a canonical DMW log with disposable native sessions the right architecture. | LIT-125, 127–129, 131–132; architectural inference, consistent with ADR-0007 | partly |
| SC-07 | Codex offers saved-chat resume, current-chat fork and context compaction. | LIT-128–129 | yes |
| SC-08 | Codex reconstructs model history and resume/fork hydration from rollouts. | LIT-129 | yes |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The command descriptions match resume, fork and compact. `RolloutReconstruction` explicitly bundles model history with resume/fork hydration metadata. Tests cover compaction followed by resume and fork, including a second compaction. This verifies implementation mechanisms and intended regression coverage at one public revision. The audit read those tests; it did not execute them or infer correctness for every native session.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

The audit read those tests; it did not execute them or infer correctness for every native session.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-LOG-01 — agrees with the design.** [ADR-0007](../../../../adr/0007-thread-log-and-agent-sessions.md) and [T-5](../../../../components/threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth) already make sessions caches. **Suggestion:** retain that authority and frozen-input provenance across all native restore and compaction paths; no new storage authority is needed. Evidence: LIT-120, 127–129, 136–137.

## Open questions

Evidence gap: The audit read those tests; it did not execute them or infer correctness for every native session.

Reading status: **skimmed**. Coverage: Pinned slash commands, rollout reconstruction, resume/fork test source; tests not executed. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
