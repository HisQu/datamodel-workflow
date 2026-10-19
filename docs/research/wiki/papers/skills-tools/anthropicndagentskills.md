---
key: anthropicndagentskills
aliases: ["LIT-062"]
lit_ids: ["LIT-062"]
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
# Agent Skills

**Anthropic** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Anthropic. *Agent Skills*. Claude Platform Docs, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)

Stable key: `anthropicndagentskills` · LIT aliases: LIT-062 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-062 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-062--anthropic-agent-skills-execution-model). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Anthropic. *Agent Skills*. Claude Platform Docs, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-005 — yes:** The report correctly says scripts need not be copied in full into model context before execution.
- **C-SKILL-006 — yes:** Supplemental boundary check: the API skills container is documented as having no network access or runtime package installation. This is a property of that platform, not of the Agent Skills format.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The page describes filesystem-based progressive disclosure. Claude reads instruction and reference files and can execute bundled scripts through its execution environment, receiving their output without loading all source into context. The hosted API implementation uses its code-execution container. That environment's documented restrictions cannot be transferred to arbitrary local Claude Code or DMW processes. [Agent Skills overview](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

That environment's documented restrictions cannot be transferred to arbitrary local Claude Code or DMW processes. [Agent Skills overview](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)

## Ours vs theirs

That environment's documented restrictions cannot be transferred to arbitrary local Claude Code or DMW processes. [Agent Skills overview](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)

No source-specific accepted implementation comparison is established here. Read [LIT-062 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-062--anthropic-agent-skills-execution-model) and [[Skills MCP and sandboxing]] for the report comparison; the audit does not verify DMW implementation.

## Open questions

Evidence gap: That environment's documented restrictions cannot be transferred to arbitrary local Claude Code or DMW processes. [Agent Skills overview](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-062 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Anthropic. *Agent Skills*. Claude Platform Docs, undated living documentation; retrieved **2026-10-19**. **Identity: verified. Source support: partly.** [Working URL](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview). Cite **14**.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The page explains filesystem-based skill loading and executing scripts without first loading their source. It also names Claude-specific reserved names and platform constraints. These are not universal guarantees of the open format or a local Node runtime. Evidence read: execution model and skill structure requirements. New attribution: sections 1 and 4, especially claims 06 and 10.

### Checks, version and read scope

execution model and skill structure requirements. New attribution: sections 1 and 4, especially claims 06 and 10.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-06 — no.** *Section 1: Anthropic/Claude reserved words and XML exclusions are universal Agent Skills validation rules.* LIT-062 contains those host restrictions; LIT-060 does not make them universal.
- **GEM-CL-SKILL-10 — no.** *Section 1: bundled script source never enters model context.* LIT-062 explains that source need not be loaded before running. A harness or agent can still read it; never is unsupported.

### Numbers and setup limits

New attribution: sections 1 and 4, especially claims 06 and 10.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Agent Skills evidence within [[Skills MCP and sandboxing]]. These are not universal guarantees of the open format or a local Node runtime.

### Ours vs theirs

These are not universal guarantees of the open format or a local Node runtime. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? These are not universal guarantees of the open format or a local Node runtime.

Related source identities: [[agentskillsndformat|LIT-060]].

## Gemini report attribution: LIT-062 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Anthropic. *Agent Skills overview*. Publisher/platform: platform.claude.com. Undated living documentation; reused original source identity. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The API skills implementation uses code execution and container skill IDs, with a separate Skills API. This verifies the existence of hosted skills. It does not make skills a property of every model or convert ACP/local execution into that hosted sandbox.

### Checks, version and read scope

** Claude API and skill architecture sections.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-72 | Hosted server tools and /v1/skills can be treated as one uniform model tool-use flag. | partly | LIT-094, LIT-062, LIT-538. Hosted skills are real but require their environment and code-execution surface. Client tools and skills remain separate. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is ** Claude API and skill architecture sections.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Agent Skills evidence within [[Provider capabilities]]. The API skills implementation uses code execution and container skill IDs, with a separate Skills API.

### Ours vs theirs

It does not make skills a property of every model or convert ACP/local execution into that hosted sandbox. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It does not make skills a property of every model or convert ACP/local execution into that hosted sandbox.

Related source identities: [[anthropicndmodels|LIT-094]], [[gem538-llm-provider-configuration-tinymce-documentation|LIT-538]].
