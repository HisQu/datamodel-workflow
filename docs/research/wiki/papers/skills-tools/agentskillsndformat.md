---
key: agentskillsndformat
aliases: ["LIT-060"]
lit_ids: ["LIT-060"]
status: skimmed
relevance: core
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation_cluster
tags: ["skills-tools"]
---
<!-- meta -->
# Specification / Agent Skills Overview

**Agent Skills maintainers** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Agent Skills maintainers. *Specification* and *Agent Skills Overview*. Agent Skills, undated living documentation; retrieved 2026-10-19. No numbered format release is shown. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://agentskills.io/specification) · [source 2](https://agentskills.io/home)

Stable key: `agentskillsndformat` · LIT aliases: LIT-060 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-060 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-060--agent-skills-format-and-progressive-disclosure). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Agent Skills maintainers. *Specification* and *Agent Skills Overview*. Agent Skills, undated living documentation; retrieved 2026-10-19. No numbered format release is shown. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-001 — yes:** The report's required fields, optional resource directories, lowercase naming restrictions and relative-file conventions match the specification. Names must also match the parent directory and cannot contain consecutive hyphens.
- **C-SKILL-002 — yes:** Metadata first, instructions on activation and resources on demand are documented. This does not promise a particular DMW download policy or maximum library size.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

A skill is a directory containing `SKILL.md`, with YAML frontmatter and Markdown instructions. `name` and `description` are required. Optional fields include `license`, `compatibility`, string-valued `metadata`, and experimental `allowed-tools`. The specification describes staged loading of metadata, instructions and supporting files. It defines a portable content format, not an OS execution boundary. The report's recommendation to keep security policy outside natural-language instructions is an architectural inference from this distinction. [Specification](https://agentskills.io/specification)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

It defines a portable content format, not an OS execution boundary.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-01 · Portable skills — agrees with the design.** P-8 and ADR-0016 already render valid Agent Skills from versioned DMW items. **Suggestion:** preserve this renderer, short descriptions and lazy references; validate the output, including parent-name rules, without replacing DMW's stored header. [P-8](../../../../components/processes.md#p-8--skills-are-versioned-items-in-the-agent-skills-format), [ADR-0016](../../../../adr/0016-skills-as-versioned-agent-skills.md), LIT-060.

- **REC-SKILL-03 · Native skill visibility — agrees with the design, with a limit.** Native delivery exposes a session-wide skill union while MCP checks each turn. **Suggestion:** present native skill visibility as broader than per-turn tool authority; enforce all executable grants at `run_tool` even if an old instruction remains in context. [ADR-0016 consequences](../../../../adr/0016-skills-as-versioned-agent-skills.md#consequences), [P-9](../../../../components/processes.md#p-9--how-a-step-offers-skills-and-how-much-freedom-the-agent-gets), LIT-060 to LIT-063.

## Open questions

Evidence gap: It defines a portable content format, not an OS execution boundary.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-060 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Agent Skills maintainers. *Specification* and *Agent Skills Overview*. Agent Skills, undated living format documentation; retrieved **2026-10-19**. **Identity: verified. Source support: partly.** URLs: [Specification](https://agentskills.io/specification), [Overview](https://agentskills.io/home). Cites **9 and 12**.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The specification defines the portable folder/frontmatter format and progressive disclosure. It recommends small instruction bodies and shallow reference chains. The report mostly follows it, but imports host-specific name restrictions and hard validation rules that the portable format does not impose. Evidence read: directory structure, fields, optional directories, disclosure and validation. New attribution: report sections 1, 4–6; claims 05–10, 15–17.

### Checks, version and read scope

directory structure, fields, optional directories, disclosure and validation. New attribution: report sections 1, 4–6; claims 05–10, 15–17.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-05 — yes.** *Section 1: a skill directory has SKILL.md, required name/description and optional scripts, references and assets.* LIT-060 supports this format. Extra directories are permitted.
- **GEM-CL-SKILL-06 — no.** *Section 1: Anthropic/Claude reserved words and XML exclusions are universal Agent Skills validation rules.* LIT-062 contains those host restrictions; LIT-060 does not make them universal.
- **GEM-CL-SKILL-07 — yes.** *Section 1: required name lengths, parent-name match, single hyphens, description/compatibility limits and string metadata.* These are specified by LIT-060. Compatibility is optional and must be non-empty if present.
- **GEM-CL-SKILL-08 — partly.** *Section 1: allowed-tools grants portable scoped execution permission.* LIT-060 calls it experimental and host-dependent. It does not set an OS policy or override DMW authorization.
- **GEM-CL-SKILL-09 — yes.** *Section 1: discovery, activation and on-demand resources; approximately 100 metadata tokens and recommended small bodies.* LIT-060 describes these estimates and recommendations. They are not fixed costs or hard size limits.
- **GEM-CL-SKILL-16 — no.** *Sections 1/4: skills-ref validates the claimed third-person description rule, and the report mandates two-level nesting for universal default interoperability.* LIT-060 recommends shallow reference chains and validates frontmatter, not third-person grammar. LIT-390 documents configurable depth. A stricter nesting rule is report advice, not a universal format requirement.

### Numbers and setup limits

New attribution: report sections 1, 4–6; claims 05–10, 15–17.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Specification / Agent Skills Overview evidence within [[Skills MCP and sandboxing]]. The specification defines the portable folder/frontmatter format and progressive disclosure.

### Ours vs theirs

The report mostly follows it, but imports host-specific name restrictions and hard validation rules that the portable format does not impose. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The report mostly follows it, but imports host-specific name restrictions and hard validation rules that the portable format does not impose.

Related source identities: [[anthropicndagentskills|LIT-062]], [[gem390-agent-skills-microsoft-learn|LIT-390]].
