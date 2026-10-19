---
key: dockerndrootless
aliases: ["LIT-084"]
lit_ids: ["LIT-084"]
status: skimmed
relevance: useful
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation_cluster
tags: ["skills-tools"]
---
<!-- meta -->
# Rootless mode / Docker Engine security

**Docker Inc** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Docker Inc. *Rootless mode* and *Docker Engine security*. Docker Docs, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

Primary evidence: [source 1](https://docs.docker.com/engine/security/rootless/) · [source 2](https://docs.docker.com/engine/security/)

Stable key: `dockerndrootless` · LIT aliases: LIT-084 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-084 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-084--rootless-containers). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Docker Inc. *Rootless mode* and *Docker Engine security*. Docker Docs, undated living documentation; retrieved 2026-10-19. **Identity verified: yes. Support verdict: partly. Checked: 2026-10-19.**

- **C-SKILL-044 — partly:** Rootless isolation is real, but “high security” and its startup position in the comparison table are configuration judgments. There is no report benchmark or threat-model-based ranking to verify.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Rootless mode runs the daemon and containers without host-root privileges using a user namespace, subject to host prerequisites. Container isolation still depends on kernel, capabilities, mounts and configuration. On desktop systems the Linux host may itself be a VM. The report's “high” security and “higher” startup rankings are not measured by these pages. [Rootless mode](https://docs.docker.com/engine/security/rootless/), [Engine security](https://docs.docker.com/engine/security/)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

The report's “high” security and “higher” startup rankings are not measured by these pages. [Rootless mode](https://docs.docker.com/engine/security/rootless/), [Engine security](https://docs.docker.com/engine/security/)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-17 · Containers — agrees with the design as a later option.** CN-8 leaves a container or separate OS user open; the report treats containers as optional. **Suggestion:** keep rootless containers optional and assess kernel/mount policy and desktop VM costs before recommending them as a default. [CN-8](../../../../components/connector.md#cn-8--permissions-and-isolation-on-the-pc), LIT-084.

## Open questions

Evidence gap: The report's “high” security and “higher” startup rankings are not measured by these pages. [Rootless mode](https://docs.docker.com/engine/security/rootless/), [Engine security](https://docs.docker.com/engine/security/)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-084 · Skills MCP and sandboxing

[[Gemini Skills MCP and sandboxing]] · [Completed source audit](../../../literature/gemini/skills-and-tool-sandboxing.md) · [Captured report](../../../2026-10-20-gemini/safe-versioned-agent-skills.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Docker Inc. Rootless mode. Living docs, retrieved 2026-10-19. [Source](https://docs.docker.com/engine/security/rootless/)

**Source identity:** verified. **This report’s source-bundle support:** yes.

### English source summary

Installation/run without root is possible when uid-map and host prerequisites already hold.

### Checks, version and read scope

Installation/run without root is possible when uid-map and host prerequisites already hold.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

- **GEM-CL-SKILL-79 — no.** *Section 2: containers invariably require privileged installation and are unavailable to unprivileged users.* LIT-084 documents rootless Docker with host prerequisites. Desktop VM/install requirements cannot be generalized to all Linux rootless deployments.

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Installation/run without root is possible when uid-map and host prerequisites already hold.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Rootless mode / Docker Engine security evidence within [[Skills MCP and sandboxing]]. Installation/run without root is possible when uid-map and host prerequisites already hold.

### Ours vs theirs

Installation/run without root is possible when uid-map and host prerequisites already hold. The report-level comparison and advisory recommendations are in [[Gemini Skills MCP and sandboxing]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Installation/run without root is possible when uid-map and host prerequisites already hold.

