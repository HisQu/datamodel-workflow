---
key: alexander2026skillsextension
aliases: ["LIT-087"]
lit_ids: ["LIT-087"]
status: skimmed
relevance: useful
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard_cluster
tags: ["skills-tools"]
---
<!-- meta -->
# SEP-2640: Skills Extension / Skills

**Peter Alexander, Ola Hungerford, Sambhav Kothari, Aditya Kumar** · Model Context Protocol; exact revision retained in fullcitation · 2026

**Full citation:** Peter Alexander, Ola Hungerford, Sambhav Kothari and Aditya Kumar, on behalf of the Skills Over MCP Working Group. *SEP-2640: Skills Extension*, created **23 April 2026**, Final; official charter records final merge **13 September 2026**. Cluster includes *Skills* extension overview and official `ext-skills` repository. Model Context Protocol, 2026; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source.**

Primary evidence: [source 1](https://modelcontextprotocol.io/seps/2640-skills-extension) · [source 2](https://modelcontextprotocol.io/extensions/skills/overview) · [source 3](https://github.com/modelcontextprotocol/ext-skills) · [source 4](https://modelcontextprotocol.io/community/working-groups/skills-over-mcp)

Stable key: `alexander2026skillsextension` · LIT aliases: LIT-087 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-087 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-087--official-skills-over-mcp-extension). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Peter Alexander, Ola Hungerford, Sambhav Kothari and Aditya Kumar, on behalf of the Skills Over MCP Working Group. *SEP-2640: Skills Extension*, created **23 April 2026**, Final; official charter records final merge **13 September 2026**. Cluster includes *Skills* extension overview and official `ext-skills` repository. Model Context Protocol, 2026; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19. Supplemental source.**

- **C-SKILL-047 — yes:** Supplemental check: an official extension now exists. DMW's custom `list_skills` / `read_skill` tools are not automatically that extension's `skills/list` / `skills/get` methods.
- **C-SKILL-048 — yes:** Supplemental check: the extension distinguishes content integrity from trust and binds persisted approval to the complete file manifest. Its cached files must preserve MCP origin and stay outside native filesystem-skill discovery paths.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The official optional extension uses skills discovery and Resources-based file reading, with origin identity, file manifests, digest checks and approval rules. Its current overview warns that SDK and host support is still being implemented. This is directly relevant to DMW's proposed skill reads, but optional extension existence is not universal host support. [Overview](https://modelcontextprotocol.io/extensions/skills/overview), [Charter](https://modelcontextprotocol.io/community/working-groups/skills-over-mcp)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

This is directly relevant to DMW's proposed skill reads, but optional extension existence is not universal host support. [Overview](https://modelcontextprotocol.io/extensions/skills/overview), [Charter](https://modelcontextprotocol.io/community/working-groups/skills-over-mcp)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-08 · Standards-based skill delivery — new idea not yet covered.** DMW defines custom skill-reading tools, while an optional official Skills extension now exists. **Suggestion:** keep the current fallback and evaluate a later extension view only for hosts that report and demonstrate support; keep MCP-origin caches outside filesystem discovery. [P-10](../../../../components/processes.md#p-10--how-skills-reach-the-agent-a-synced-folder-and-dmws-mcp), [Capabilities](../../../../components/capabilities.md), LIT-087.

- **REC-SKILL-29 · Capability discovery — agrees with the design.** Runtime availability, native skills, extension support and model support are different facts. **Suggestion:** keep each fact sourced and dated, leave unknowns unknown and use explicit probes rather than hardcoded provider/model assumptions or a single scalar sandbox-strength label. [Capabilities CAP-1 to CAP-5](../../../../components/capabilities.md#cap-1--facts-come-from-five-places-each-named), [ADR-0017](../../../../adr/0017-capabilities-as-discovered-facts.md), LIT-065, LIT-076 and LIT-087.

## Open questions

Evidence gap: This is directly relevant to DMW's proposed skill reads, but optional extension existence is not universal host support. [Overview](https://modelcontextprotocol.io/extensions/skills/overview), [Charter](https://modelcontextprotocol.io/community/working-groups/skills-over-mcp)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-087 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** MCP Skills extension maintainers. Skills. Living extension overview, retrieved 2026-10-19. [Source](https://modelcontextprotocol.io/extensions/skills/overview)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

MCP-origin content must remain outside filesystem-skill discovery; digest consistency is not trust.

### Checks, version and read scope

MCP-origin content must remain outside filesystem-skill discovery; digest consistency is not trust.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

The source register attributes the following bounded claims; the linked report audit holds the complete independent claim ledger.

| LIT-087 | MCP Skills extension maintainers. Skills. Living extension overview, retrieved 2026-10-19. [Source](https://modelcontextprotocol.io/extensions/skills/overview) | MCP-origin content must remain outside filesystem-skill discovery; digest consistency is not trust. | yes |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is MCP-origin content must remain outside filesystem-skill discovery; digest consistency is not trust.

No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for SEP-2640: Skills Extension / Skills evidence within [[Skills MCP and sandboxing]]. MCP-origin content must remain outside filesystem-skill discovery; digest consistency is not trust.

### Ours vs theirs

MCP-origin content must remain outside filesystem-skill discovery; digest consistency is not trust. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? MCP-origin content must remain outside filesystem-skill discovery; digest consistency is not trust.

