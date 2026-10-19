---
key: denondbroker
aliases: ["LIT-072"]
lit_ids: ["LIT-072"]
status: skimmed
relevance: useful
dmw: ["P-2", "P-4", "P-6", "P-8", "P-10", "CN-8"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_documentation_cluster
tags: ["skills-tools"]
---
<!-- meta -->
# Permission broker

**Deno authors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Deno authors. *Permission broker* section and `permission-broker-request.v1.json` / `permission-broker-response.v1.json`. Deno Docs and official Deno repository, broker schema **v1**, moving `main`; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

Primary evidence: [source 1](https://docs.deno.com/runtime/fundamentals/security/#permission-broker) · [source 2](https://github.com/denoland/deno/blob/main/cli/schemas/permission-broker-request.v1.json) · [source 3](https://github.com/denoland/deno/blob/main/cli/schemas/permission-broker-response.v1.json)

Stable key: `denondbroker` · LIT aliases: LIT-072 · Area: `skills-tools`
<!-- /meta -->

## Claims

Origin: [LIT-072 in the completed audit](../../../literature/agent-skills-mcp-and-sandboxing.md#lit-072--deno-permission-broker-protocol). Report: [supplied original](../../../2026-10-20-gpt6-pro/skills-and-tool-sandboxing.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Deno authors. *Permission broker* section and `permission-broker-request.v1.json` / `permission-broker-response.v1.json`. Deno Docs and official Deno repository, broker schema **v1**, moving `main`; retrieved 2026-10-19. **Identity verified: yes. Support verdict: yes. Checked: 2026-10-19.**

- **C-SKILL-024 — yes:** The report's broker transport and fail-closed claims are supported. Its proposed Node integration is untested.
- **C-SKILL-025 — yes:** Supplemental correction: `DENO_PERMISSION_BROKER_PATH` replaces CLI permission decisions; it does not merely supplement them.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Broker mode delegates permission decisions over Unix sockets or Windows named pipes and terminates on protocol failure. CLI allow/deny flags are ignored. The broker owns the policy; flags supply no independent deny layer. [Broker documentation](https://docs.deno.com/runtime/fundamentals/security/#permission-broker)

## For DMW

Design references: `P-2`, `P-4`, `P-6`, `P-8`, `P-10`, `CN-8`. Topic: [[Skills MCP and sandboxing]].

The broker owns the policy; flags supply no independent deny layer. [Broker documentation](https://docs.deno.com/runtime/fundamentals/security/#permission-broker)

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-SKILL-11 · Deno broker authority — new idea not yet covered.** The broker replaces CLI allow/deny decisions. **Suggestion:** if introduced, make one tested broker policy authoritative, fail closed on any broker fault, and verify the actual runtime build and broker schema. [Connector](../../../../components/connector.md), LIT-072.

## Open questions

Evidence gap: The broker owns the policy; flags supply no independent deny layer. [Broker documentation](https://docs.deno.com/runtime/fundamentals/security/#permission-broker)

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]
