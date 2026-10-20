---
key: anthropicndcodeskills
aliases: ["LIT-061"]
lit_ids: ["LIT-061"]
status: skimmed
relevance: useful
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation
tags: ["skills-tools"]
---
<!-- meta -->
# Extend Claude with skills

**Anthropic** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Anthropic. *Extend Claude with skills*. Claude Code Docs, undated living documentation; retrieved 2026-10-19. Version-specific behavior appears inline, but the page is not a frozen release. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://code.claude.com/docs/en/skills)

Stable key: `anthropicndcodeskills` · LIT aliases: LIT-061 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-061 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-061--claude-code-skill-loading). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Anthropic. *Extend Claude with skills*. Claude Code Docs, undated living documentation; retrieved 2026-10-19. Version-specific behavior appears inline, but the page is not a frozen release. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-003 — yes:** `~/.claude/skills/<name>/SKILL.md` and `.claude/skills/` are documented locations, with skills selected using descriptions.
- **C-SKILL-004 — yes:** `CLAUDE_SKILL_DIR` is documented. Keeping that substitution out of the portable core is the report's interoperability advice, not a standard requirement.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Claude Code documents personal and repository skill directories, description-based activation, optional host-specific frontmatter and supporting files. It substitutes `CLAUDE_SKILL_DIR` in skill text and applicable tool rules. These are client conventions. They support generating a Claude-specific view from a portable artifact, but do not establish that such a view enforces DMW execution policy. Discovery scope, updates and duplicate names have additional client-specific rules. [Claude Code skills](https://code.claude.com/docs/en/skills)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

They support generating a Claude-specific view from a portable artifact, but do not establish that such a view enforces DMW execution policy.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-02 · Harness projections — agrees with the design.** P-10 configures skill directories and uses MCP as a fallback; the report proposes the same separation. **Suggestion:** keep discovery locations and host metadata in route configuration, with explicit handling for duplicate names and supported host versions. [P-10](../../../../components/processes.md#p-10--how-skills-reach-the-agent-a-synced-folder-and-dmws-mcp), LIT-061 to LIT-064.

## Open questions

Evidence gap: They support generating a Claude-specific view from a portable artifact, but do not establish that such a view enforces DMW execution policy.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-061 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Anthropic. Extend Claude with skills. Living docs, retrieved 2026-10-19. [Source](https://code.claude.com/docs/en/skills)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Discovery/symlinks and exact compaction limits; older skills may be dropped.

### Checks, version and read scope

Discovery/symlinks and exact compaction limits; older skills may be dropped.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-11 — yes.** *Section 1: current Claude, Codex and VS Code skill locations and symlink discovery.* LIT-061, LIT-063 and LIT-064 support the stated current paths. Claude plugin symlinks have separate behavior.
- **GEM-CL-SKILL-13 — yes.** *Section 1: Claude reattaches the first 5,000 tokens per invoked skill within 25,000 shared tokens.* Current official LIT-061 states these exact values.
- **GEM-CL-SKILL-14 — no.** *Sections 1/4/6: putting safety rules in the first 5,000 tokens guarantees compaction survival.* LIT-061 says older invoked skills can be omitted entirely when the shared budget fills. Instructions also do not enforce security.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Discovery/symlinks and exact compaction limits; older skills may be dropped.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Extend Claude with skills evidence within [[Skills MCP and sandboxing]]. Discovery/symlinks and exact compaction limits; older skills may be dropped.

### Ours vs theirs

Discovery/symlinks and exact compaction limits; older skills may be dropped. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Discovery/symlinks and exact compaction limits; older skills may be dropped.

Related source identities: [[openaindbuildskills|LIT-063]], [[microsoftndvscodeskills|LIT-064]].

## AR-1/AR-2 audit supplement (2026-10-20)

**partly supported.** The translated skills page documents Agent SDK / claude -p invocation and non-interactive skill behavior. It supports technical execution, but does not establish subscription or team-use rights.

[Claim and access audit](../../../literature/ar1-ar2-audit-research-citation-audit.md).
