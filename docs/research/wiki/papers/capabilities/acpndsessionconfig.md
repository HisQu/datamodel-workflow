---
key: acpndsessionconfig
aliases: ["LIT-110"]
lit_ids: ["LIT-110"]
status: skimmed
relevance: core
dmw: ["CAP-1", "CAP-2", "CAP-3", "CAP-4", "CAP-5"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: standard
tags: ["capabilities"]
---
<!-- meta -->
# Session Config Options

**Agent Client Protocol contributors** · Agent Client Protocol; exact draft/completed status retained in fullcitation · undated / unknown

**Full citation:** Agent Client Protocol contributors. *Session Config Options*. Agent Client Protocol specification, v1 living documentation, retrieved 2026-10-19. No independent publication date established.

Primary evidence: [source 1](https://agentclientprotocol.com/protocol/v1/session-config-options)

Stable key: `acpndsessionconfig` · LIT aliases: LIT-110 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-110 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-110--acp-session-configuration). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Agent Client Protocol contributors. *Session Config Options*. Agent Client Protocol specification, v1 living documentation, retrieved 2026-10-19. No independent publication date established.

**C-110, attributed report claims:** The ACP and reasoning sections say these categories enable dynamic model and thought-level discovery, while not proving underlying model capacity. **Support: partly. Identity/URL: verified. Checked: 2026-10-19.** This is supported when the agent supplies the metadata. Treating category presence as a mandatory correctness contract would exceed the specification. No agent session was opened to obtain it.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Configuration options expose values, current selections and optional semantic categories such as `model`, `model_config` and `thought_level`. Categories are UX metadata; clients must handle unknown or missing categories and must not require categories for correctness. This can expose model choices or controls from a real session. It is not a universal certificate of the selected model's limits or reasoning implementation.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

Categories are UX metadata; clients must handle unknown or missing categories and must not require categories for correctness. It is not a universal certificate of the selected model's limits or reasoning implementation.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-07 — Richer feature semantics. Design differs (how).** CAP-5 uses scalar equality/minimum requirements, and its generic `tools` rule does not express provider tools, native schema guarantees, parallel calls, reasoning control or conditional API support. Suggestion: add only the namespaced distinctions needed by real steps, preserving operation and constraints rather than adopting the report's entire nested schema at once. Evidence: LIT-092, LIT-094, LIT-106–LIT-110.

- **REC-CAP-17 — Agent skills and MCP tools. Agrees with the design.** P-8–P-10 and ADR-0016 already version skill instructions separately from tools and native delivery. Suggestion: retain that separation; use real ACP/config evidence for agent controls and DMW's allowed skill set for skill availability, rather than inventing a universal model `skills[]` contract. Evidence: LIT-109–LIT-111.

## Open questions

Evidence gap: Categories are UX metadata; clients must handle unknown or missing categories and must not require categories for correctness. It is not a universal certificate of the selected model's limits or reasoning implementation.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-110 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Agent Client Protocol contributors. *Session Config Options, ACP v1*. Publisher/platform: agentclientprotocol.com. Undated living v1 specification; reused original source. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Session options can expose model, mode and thought-level choices. Categories are UX metadata and must not be required for correctness. Controls are returned by session setup and changed through a config operation; they are not arbitrary fields passed inside session/new.

### Checks, version and read scope

** Initial state, categories and configuration setting.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-32 | ACP categories and session setup provide a universal model/effort control contract. | partly | LIT-110, LIT-514, LIT-518. Options are agent-provided, categories are optional UX metadata, and launch-time controls can differ. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is ** Initial state, categories and configuration setting.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Session Config Options evidence within [[Provider capabilities]]. Session options can expose model, mode and thought-level choices.

### Ours vs theirs

Categories are UX metadata and must not be required for correctness. Controls are returned by session setup and changed through a config operation; they are not arbitrary fields passed inside session/new. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Categories are UX metadata and must not be required for correctness. Controls are returned by session setup and changed through a config operation; they are not arbitrary fields passed inside session/new.

Related source identities: [[gem514-copilot-cli-acp-server-github-docs|LIT-514]], [[gem518-acpruntime-package-github-com-saaskit-dev-acp-runtime-go-go-packa|LIT-518]].

## Gemini report attribution: LIT-110 · Sessions caching and compaction

[[Gemini Sessions caching and compaction]] · [Completed source audit](../../../literature/gemini/session-efficiency.md) · [Captured report](../../../2026-10-20-gemini/efficient-forkable-agent-sessions.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** [ACP session configuration](https://agentclientprotocol.com/protocol/v1/session-config-options)

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Config options expose agent-defined settings. They do not standardize a writable ThreadBudgetPolicy or guarantee a thinking/output control.

### Checks, version and read scope

Initial configOptions, setter response and relationship to modes.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Checked evidence / correction | Verdict |
|---|---|---|---|
| GEM-CL-SESSION-05 | set_config_option is preferred over set_mode and exposes available model/mode/effort settings. | LIT-110/611; only agent-advertised options are available. | yes |
| GEM-CL-SESSION-67 | A standardized ThreadBudgetPolicy synchronizes via ACP config and update. | LIT-110 offers only advertised agent options; no such standardized budget record or arbitrary-setting channel was found. | no |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Initial configOptions, setter response and relationship to modes.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Session Config Options evidence within [[Sessions caching and compaction]]. Config options expose agent-defined settings.

### Ours vs theirs

They do not standardize a writable ThreadBudgetPolicy or guarantee a thinking/output control. The report-level comparison and advisory recommendations are in [[Gemini Sessions caching and compaction]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? They do not standardize a writable ThreadBudgetPolicy or guarantee a thinking/output control.

Related source identities: [[gem611-acp-session-modes|LIT-611]].
