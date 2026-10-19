---
key: openaindbuildskills
aliases: ["LIT-063"]
lit_ids: ["LIT-063"]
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
# Build skills

**OpenAI** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** OpenAI. *Build skills*. ChatGPT Learn / official OpenAI documentation, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://learn.chatgpt.com/docs/build-skills)

Stable key: `openaindbuildskills` · LIT aliases: LIT-063 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-063 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-063--codex-discovery-budget-and-metadata). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** OpenAI. *Build skills*. ChatGPT Learn / official OpenAI documentation, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-007 — yes:** The reported default is at most 2% of the model context window, or 8,000 characters when unknown. The page also describes shortening descriptions and possibly omitting skills.
- **C-SKILL-008 — yes:** `.agents/skills` discovery from the working directory to repository root, `$HOME/.agents/skills`, `/etc/codex/skills`, symlinks, `/skills` and `$` invocation are documented.
- **C-SKILL-009 — yes:** `agents/openai.yaml` can carry UI metadata, invocation policy and MCP tool dependencies. Deriving it from DMW data remains a product choice.

## Numbers

Documented initial skill-list budget: at most 2% of context or 8,000 characters when unknown. This is host behavior, not a model limit.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The official page confirms progressive disclosure, Codex's initial skill-list budget, repository/user/admin discovery paths, symlink support, explicit and implicit invocation, and optional `agents/openai.yaml` metadata. The budget applies to the initial list, not to the full instructions after selection. All are current host behaviors, so DMW should record or configure them rather than treating them as timeless model facts. [Build skills](https://learn.chatgpt.com/docs/build-skills)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

The budget applies to the initial list, not to the full instructions after selection. All are current host behaviors, so DMW should record or configure them rather than treating them as timeless model facts. [Build skills](https://learn.chatgpt.com/docs/build-skills)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-03 · Native skill visibility — agrees with the design, with a limit.** Native delivery exposes a session-wide skill union while MCP checks each turn. **Suggestion:** present native skill visibility as broader than per-turn tool authority; enforce all executable grants at `run_tool` even if an old instruction remains in context. [ADR-0016 consequences](../../../../adr/0016-skills-as-versioned-agent-skills.md#consequences), [P-9](../../../../components/processes.md#p-9--how-a-step-offers-skills-and-how-much-freedom-the-agent-gets), LIT-060 to LIT-063.

## Open questions

Evidence gap: The budget applies to the initial list, not to the full instructions after selection. All are current host behaviors, so DMW should record or configure them rather than treating them as timeless model facts. [Build skills](https://learn.chatgpt.com/docs/build-skills)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-063 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** OpenAI. Build skills. Living docs, retrieved 2026-10-19. [Source](https://learn.chatgpt.com/docs/build-skills)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Native paths, symlinks, explicit invocation and variable catalog budget; no universal 200-skill limit.

### Checks, version and read scope

Native paths, symlinks, explicit invocation and variable catalog budget; no universal 200-skill limit.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-11 — yes.** *Section 1: current Claude, Codex and VS Code skill locations and symlink discovery.* LIT-061, LIT-063 and LIT-064 support the stated current paths. Claude plugin symlinks have separate behavior.

### Numbers and setup limits

Native paths, symlinks, explicit invocation and variable catalog budget; no universal 200-skill limit.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Build skills evidence within [[Skills MCP and sandboxing]]. Native paths, symlinks, explicit invocation and variable catalog budget; no universal 200-skill limit.

### Ours vs theirs

Native paths, symlinks, explicit invocation and variable catalog budget; no universal 200-skill limit. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Native paths, symlinks, explicit invocation and variable catalog budget; no universal 200-skill limit.

Related source identities: [[anthropicndcodeskills|LIT-061]], [[microsoftndvscodeskills|LIT-064]].
