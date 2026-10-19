---
key: microsoftndvscodeskills
aliases: ["LIT-064"]
lit_ids: ["LIT-064"]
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
# Use Agent Skills in VS Code

**Microsoft** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Microsoft. *Use Agent Skills in VS Code*. Visual Studio Code documentation, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://code.visualstudio.com/docs/agent-customization/agent-skills)

Stable key: `microsoftndvscodeskills` · LIT aliases: LIT-064 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-064 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-064--vs-code--copilot-compatibility). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Microsoft. *Use Agent Skills in VS Code*. Visual Studio Code documentation, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-010 — yes:** The report's `.github/skills` and `.claude/skills` compatibility claims are supported. The current documentation also lists `.agents/skills`.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

VS Code supports repository skills in `.github/skills/`, `.claude/skills/` and `.agents/skills/`. It describes progressive loading and distinguishes discovery from guaranteed invocation. This supports a portable renderer with configured client locations. It does not justify assuming that every Copilot product, version or session loads identical folders. [VS Code Agent Skills](https://code.visualstudio.com/docs/agent-customization/agent-skills)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

It does not justify assuming that every Copilot product, version or session loads identical folders. [VS Code Agent Skills](https://code.visualstudio.com/docs/agent-customization/agent-skills)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-02 · Harness projections — agrees with the design.** P-10 configures skill directories and uses MCP as a fallback; the report proposes the same separation. **Suggestion:** keep discovery locations and host metadata in route configuration, with explicit handling for duplicate names and supported host versions. [P-10](../../../../components/processes.md#p-10--how-skills-reach-the-agent-a-synced-folder-and-dmws-mcp), LIT-061 to LIT-064.

## Open questions

Evidence gap: It does not justify assuming that every Copilot product, version or session loads identical folders. [VS Code Agent Skills](https://code.visualstudio.com/docs/agent-customization/agent-skills)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-064 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Microsoft. Use Agent Skills in VS Code. Living docs, retrieved 2026-10-19. [Source](https://code.visualstudio.com/docs/agent-customization/agent-skills)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Supported project locations; discovery is not guaranteed invocation.

### Checks, version and read scope

Supported project locations; discovery is not guaranteed invocation.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-11 — yes.** *Section 1: current Claude, Codex and VS Code skill locations and symlink discovery.* LIT-061, LIT-063 and LIT-064 support the stated current paths. Claude plugin symlinks have separate behavior.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Supported project locations; discovery is not guaranteed invocation.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Use Agent Skills in VS Code evidence within [[Skills MCP and sandboxing]]. Supported project locations; discovery is not guaranteed invocation.

### Ours vs theirs

Supported project locations; discovery is not guaranteed invocation. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Supported project locations; discovery is not guaranteed invocation.

Related source identities: [[anthropicndcodeskills|LIT-061]], [[openaindbuildskills|LIT-063]].
