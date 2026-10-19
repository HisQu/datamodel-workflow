---
key: acp2025fork
aliases: ["LIT-121"]
lit_ids: ["LIT-121"]
status: skimmed
relevance: useful
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard_draft
tags: ["sessions"]
---
<!-- meta -->
# Forking of existing sessions

**@josevalim, author, @benbrandt, champion, Agent Client Protocol contributors** · Agent Client Protocol; exact draft/completed status retained in fullcitation · 2025

**Full citation:** @josevalim, author; @benbrandt, champion; Agent Client Protocol contributors. *Forking of existing sessions*. ACP RFD, **Draft**; revisions 2025-11-17 through 2026-10-12. **URL:** [fork RFD](https://agentclientprotocol.com/rfds/session-fork).

Primary evidence: [source 1](https://agentclientprotocol.com/rfds/session-fork)

Stable key: `acp2025fork` · LIT aliases: LIT-121 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-121 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-121--acp-fork-proposal). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** @josevalim, author; @benbrandt, champion; Agent Client Protocol contributors. *Forking of existing sessions*. ACP RFD, **Draft**; revisions 2025-11-17 through 2026-10-12. **URL:** [fork RFD](https://agentclientprotocol.com/rfds/session-fork).

**Report attribution:** SC-19–SC-20: draft status, request shape and absence of a standardized arbitrary-message fork. The report accurately quotes the draft shape, but should not present it as a stable v1 capability path. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-19 | ACP fork remains Draft; the proposal takes session/cwd/MCP options and returns an active child. | LIT-121 | yes |
| SC-20 | A fork at an arbitrary message ID is not guaranteed by that proposal. | LIT-121 | yes |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The proposal creates a distinct active session from an existing session. Its request includes the source session ID, working directory and MCP configuration. Its October revision says the returned fork can be prompted immediately. An optional message ID is described as a possible future addition. The draft example still uses `session: {fork: {}}`; implementations can expose a different versioned capability shape. A proposal example is not a safe substitute for checking the negotiated schema and agent response.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

The draft example still uses `session: {fork: {}}`; implementations can expose a different versioned capability shape. A proposal example is not a safe substitute for checking the negotiated schema and agent response.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-RESUME-02 — new idea not yet covered.** [CAP-1/CAP-5](../../../../components/capabilities.md) currently name load, not the full restore/version contract. **Suggestion:** record negotiated protocol version and observed resume/fork/replay facts with source and date; keep v2 proposals separate from v1 support. Evidence: LIT-120–124. This follows Johannes's rejection of hardcoded provider facts.

- **REC-SESSION-FORK-01 — agrees with the design.** [T-10](../../../../components/threads.md#t-10--forks) creates a canonical fork and a fresh first session. **Suggestion:** keep that portable fallback; native forks may accelerate only boundaries with a verified mapping to the requested DMW entry. Evidence: LIT-121, 128, 131, 133. No native fork is required for correctness.

## Open questions

Evidence gap: The draft example still uses `session: {fork: {}}`; implementations can expose a different versioned capability shape. A proposal example is not a safe substitute for checking the negotiated schema and agent response.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-121 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** [ACP fork proposal](https://agentclientprotocol.com/rfds/session-fork)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

The draft returns an active child and leaves arbitrary-message boundaries for a possible extension. This supports capability-gated local acceleration, not a portable historical fork.

### Checks, version and read scope

Request, capability example, active fork clarification and optional-message future.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-08 | fork is draft/head-oriented, Claude adapter supports it, dart_acp implements it as an agent, and Goose limitations show codex-acp universally lacks it. | LIT-121/598 support the bounded fork case. LIT-612 is a client. LIT-602/613 are integration-specific. | partly |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Request, capability example, active fork clarification and optional-message future.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Forking of existing sessions evidence within [[Sessions caching and compaction]]. This supports capability-gated local acceleration, not a portable historical fork.

### Ours vs theirs

This supports capability-gated local acceleration, not a portable historical fork. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? This supports capability-gated local acceleration, not a portable historical fork.

Related source identities: [[gem598-claude-acp-adapter|LIT-598]], [[gem602-goose-acp-providers|LIT-602]], [[gem612-dart-acp-client-library|LIT-612]], [[gem613-snappy-host-skill-bundle|LIT-613]].
