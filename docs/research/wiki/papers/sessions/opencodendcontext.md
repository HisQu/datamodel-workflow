---
key: opencodendcontext
aliases: ["LIT-130"]
lit_ids: ["LIT-130"]
status: skimmed
relevance: useful
dmw: ["T-4", "T-5", "CN-5", "P-15"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation_cluster
tags: ["sessions"]
---
<!-- meta -->
# Agents / Config / Troubleshooting

**OpenCode documentation contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** OpenCode documentation contributors. *Agents*, *Config* and *Troubleshooting*. Official OpenCode documentation cluster, undated living pages, retrieved 2026-10-19. **URLs:** [agents](https://opencode.ai/docs/agents/), [config](https://opencode.ai/docs/config/), [storage](https://opencode.ai/docs/troubleshooting/#storage).

Primary evidence: [source 1](https://opencode.ai/docs/agents/) · [source 2](https://opencode.ai/docs/config/) · [source 3](https://opencode.ai/docs/troubleshooting/#storage)

Stable key: `opencodendcontext` · LIT aliases: LIT-130 · Area: `sessions`
<!-- /meta -->

## Claims

Origin: [LIT-130 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-130--opencode-agents-compaction-settings-and-disk-storage). Report: [supplied original](../../../2026-10-20-gpt6-pro/session-efficiency.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** OpenCode documentation contributors. *Agents*, *Config* and *Troubleshooting*. Official OpenCode documentation cluster, undated living pages, retrieved 2026-10-19. **URLs:** [agents](https://opencode.ai/docs/agents/), [config](https://opencode.ai/docs/config/), [storage](https://opencode.ai/docs/troubleshooting/#storage).

**Report attribution:** SC-09, SC-11 and SC-13. Local storage being a disposable accelerator for DMW is an architectural inference, not an upstream requirement. **Identity:** verified. **Support:** yes. **Checked:** 2026-10-19.

Related report-ledger rows (verbatim; claims retain their own verdicts):

| Claim ID | Report assertion | Evidence | Verdict |
|---|---|---|---|
| SC-09 | OpenCode has hidden compaction/summary agents and child sessions. | LIT-130 | yes |
| SC-11 | OpenCode exposes `auto`, `prune` and a reserved compaction buffer. | LIT-130 | yes |
| SC-13 | OpenCode persists session/message state locally with project storage. | LIT-130 | yes |

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The agent guide describes hidden compaction and summary agents and navigable child sessions. Configuration exposes automatic compaction, tool-output pruning and a reserved token buffer. Storage documentation places session/message state in local application data with project-specific storage. The current config page describes pruning as disabled by default; the report only names the option, so it does not contradict that default. These pages describe local persistence, not a shared canonical history service.

## For DMW

Design references: `T-4`, `T-5`, `CN-5`, `P-15`. Topic: [[Sessions caching and compaction]].

The current config page describes pruning as disabled by default; the report only names the option, so it does not contradict that default. These pages describe local persistence, not a shared canonical history service.

## Ours vs theirs

The current config page describes pruning as disabled by default; the report only names the option, so it does not contradict that default. These pages describe local persistence, not a shared canonical history service.

No source-specific accepted implementation comparison is established here. Read [LIT-130 in the completed audit](../../../literature/agent-sessions-caching-and-compaction.md#lit-130--opencode-agents-compaction-settings-and-disk-storage) and [[Sessions caching and compaction]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: The current config page describes pruning as disabled by default; the report only names the option, so it does not contradict that default. These pages describe local persistence, not a shared canonical history service.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-130 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** [Current OpenCode agents and config](https://opencode.ai/docs/agents/)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Hidden compaction/title/summary agents and Explore/Scout are documented. Current configuration says pruning defaults to false. This differs from the report's automatic-pruning statement.

### Checks, version and read scope

Built-in agents; config compaction block reopened at https://opencode.ai/docs/config/.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-12 | github.com/opencode-ai/opencode is the current project behind opencode.ai and its TypeScript agent/API features. | LIT-599 is an archived Go project moved to Crush. Current source is anomalyco/opencode. | no |
| GEM-CL-SESSION-14 | OpenCode offers continue/fork, generic TUI replay flags, hidden agents, and automatic pruning unless disabled. | LIT-130/638 support continue/fork and mini replay inputs. Mini is narrower than generic TUI; prune currently defaults false. | partly |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Built-in agents; config compaction block reopened at https://opencode.ai/docs/config/.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Agents / Config / Troubleshooting evidence within [[Sessions caching and compaction]]. Current configuration says pruning defaults to false.

### Ours vs theirs

This differs from the report's automatic-pruning statement. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? This differs from the report's automatic-pruning statement.

Related source identities: [[gem599-archived-go-opencode-repository|LIT-599]], [[gem638-current-opencode-mini-and-accounting-source|LIT-638]].
