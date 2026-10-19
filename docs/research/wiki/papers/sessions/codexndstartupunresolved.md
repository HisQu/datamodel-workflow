---
key: codexndstartupunresolved
aliases: ["LIT-142"]
lit_ids: ["LIT-142"]
status: unread
relevance: useful
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Exact original source not located; related current code is insufficient to resolve identity"
evidence_scope: "Exact original source not located; related current code is insufficient to resolve identity; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: false
source_type: unresolved_source
tags: ["sessions"]
---
<!-- meta -->
# Unresolved report-attributed Codex startup-source enumeration

**Unresolved authorship** · Unresolved source attribution; exact publisher record not established · undated / unknown

**Full citation:** Report-attributed OpenAI Codex source, described as one enumeration with `Startup`, `Resume`, `Clear`, `Compact` and `Fork`. Original filename, author list, version and publication date are missing. Publisher is asserted to be the OpenAI Codex repository. **Working exact source URL:** not established. Related verified repository evidence is LIT-129; it is not substituted for this identity.

Primary evidence: **No verified exact source URL.**

Stable key: `codexndstartupunresolved` · LIT aliases: LIT-142 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-142 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-142--unresolved-original-codex-startup-source-enumeration). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: unresolved. Source-bundle support: **not verifiable**. Audit checked: **2026-10-19**.

**Audit citation:** Report-attributed OpenAI Codex source, described as one enumeration with `Startup`, `Resume`, `Clear`, `Compact` and `Fork`. Original filename, author list, version and publication date are missing. Publisher is asserted to be the OpenAI Codex repository. **Working exact source URL:** not established. Related verified repository evidence is LIT-129; it is not substituted for this identity.

**Report attribution:** SC-06 only. **Identity:** not verified. **Support:** not verifiable. **Checked:** 2026-10-19. See failed paths and invention flags below.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-06 | Codex has the exact named five-way startup-source enumeration. | LIT-142 | not verifiable |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The report gives an opaque file citation and line range, without a recoverable path or revision. The checked current `tui/src/session_start.rs` defines a different `SessionStartAction` with resume/fork variants. The inspected TUI commands verify the user actions, and rollout reconstruction verifies resume/fork hydration. Neither proves the report's exact five-member enumeration. It may refer to another file or older revision. Absence from these checks is not evidence of fabrication.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

The checked current `tui/src/session_start.rs` defines a different `SessionStartAction` with resume/fork variants. Absence from these checks is not evidence of fabrication.

## Ours vs theirs

The checked current `tui/src/session_start.rs` defines a different `SessionStartAction` with resume/fork variants. Absence from these checks is not evidence of fabrication.

No source-specific accepted implementation comparison is established here. Read [LIT-142 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-142--unresolved-original-codex-startup-source-enumeration) and [[Sessions caching and compaction]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Locate the original filename and revision before accepting SC-06. Related evidence [[openai2026codexsource]] does not resolve this identity.

Reading status: **unread**. Coverage: Exact original source not located; related current code is insufficient to resolve identity. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
