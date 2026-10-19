---
key: anthropicndcodelifecycle
aliases: ["LIT-125"]
lit_ids: ["LIT-125"]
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
# How Claude Code works

**Anthropic** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Anthropic. *How Claude Code works*. Claude Code documentation, undated living document, retrieved 2026-10-19. **URL:** [official guide](https://code.claude.com/docs/en/how-claude-code-works).

Primary evidence: [source 1](https://code.claude.com/docs/en/how-claude-code-works)

Stable key: `anthropicndcodelifecycle` · LIT aliases: LIT-125 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-125 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-125--claude-code-lifecycle-and-context-management). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Anthropic. *How Claude Code works*. Claude Code documentation, undated living document, retrieved 2026-10-19. **URL:** [official guide](https://code.claude.com/docs/en/how-claude-code-works).

**Report attribution:** SC-02–SC-04 and SC-38. These support replaceable session state and caution about summary loss. They do not establish lossless reconstruction or DMW performance. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-01 | Harness behavior makes a canonical DMW log with disposable native sessions the right architecture. | LIT-125, 127–129, 131–132; architectural inference, consistent with ADR-0007 | partly |
| SC-02 | Claude continue/resume retains the ID; fork creates a new history copy. | LIT-125, 127 | yes |
| SC-03 | Claude clears old tool output, then summarizes; early details can be lost; persistent rules and compact focus help. | LIT-125 | yes |
| SC-04 | Claude MCP tool definitions are deferred and loaded as needed. | LIT-125 | yes |
| SC-38 | A natural-language compaction summary can lose details and should not be treated as exact history. | LIT-125; no universal losslessness guarantee in LIT-124/136 | yes |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Continue and resume append under the original session ID. Forking copies conversation history to a new ID. Automatic context management clears older tool outputs before summarizing. The guide warns that detailed early instructions can be lost and recommends persistent rules in `CLAUDE.md`. Focused `/compact` instructions can influence retention. MCP tool definitions are deferred by default. The same guide explains that changing workspace files does not automatically change the conversation's historical account.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

The same guide explains that changing workspace files does not automatically change the conversation's historical account.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SESSION-TOOLS-01 — agrees with the design.** [MCP tools/list](../../../../components/mcp-endpoint.md#transport) already lists a session-wide union while calls enforce per-turn allowances; [P-10](../../../../components/processes.md#p-10--how-skills-reach-the-agent-a-synced-folder-and-dmws-mcp) fixes skills for a session. **Suggestion:** preserve these stable definitions and enforce current permissions at call time; use supported deferred loading or call restrictions where available. Evidence: LIT-125, 135. Cache reuse never grants permission.

- **REC-SESSION-CAPSULE-01 — new idea not yet covered.** [T-4/T-5](../../../../components/threads.md#t-4--turns-and-frozen-input) records compaction versions but uses full/recent deterministic preambles. **Suggestion:** trial a separately versioned, bounded capsule plus exact constraints, source-entry ranges and an uncompressed recent tail, with retained original history. Its creation can run locally; the canonical log records the chosen artifact and inputs. Evidence: LIT-125, 140–141 motivates testing, not sufficiency.

## Open questions

Evidence gap: The same guide explains that changing workspace files does not automatically change the conversation's historical account.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-125 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** [Claude Code lifecycle](https://code.claude.com/docs/en/how-claude-code-works)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The official guide supports local resume/fork and clearing before summarization. It does not establish a fixed universal 95–97% auto-compaction threshold.

### Checks, version and read scope

Sessions and automatic context management.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-17 | Claude has project/worktree-local transcripts, resume/rewind, 100 checkpoint snapshots and roughly 30-day retention. | LIT-125/596/597; checkpointed files follow session editing coverage, not simply Git tracked files. | partly |
| GEM-CL-SESSION-18 | Claude auto-compacts at a documented fixed 95–97% window threshold. | LIT-125 lacks that universal numeric contract; secondary LIT-586 cannot establish it for current installations. | not verifiable |
| GEM-CL-SESSION-49 | Compaction loses four particular classes of state and causes repeated failed work. | LIT-584 is an anecdote; LIT-125 supports possible detail loss, not deterministic occurrence or that taxonomy's completeness. | partly |

### Numbers and setup limits

It does not establish a fixed universal 95–97% auto-compaction threshold.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for How Claude Code works evidence within [[Sessions caching and compaction]]. The official guide supports local resume/fork and clearing before summarization.

### Ours vs theirs

It does not establish a fixed universal 95–97% auto-compaction threshold. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not establish a fixed universal 95–97% auto-compaction threshold.

Related source identities: [[gem584-compaction-workflow-anecdote|LIT-584]], [[gem586-morph-deletion-compaction-guide|LIT-586]], [[gem596-claude-code-checkpointing|LIT-596]], [[gem597-claude-code-session-management|LIT-597]].
