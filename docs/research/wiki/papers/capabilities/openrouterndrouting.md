---
key: openrouterndrouting
aliases: ["LIT-108"]
lit_ids: ["LIT-108"]
status: skimmed
relevance: useful
dmw: ["CAP-1", "CAP-2", "CAP-3", "CAP-4", "CAP-5"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation_cluster
tags: ["capabilities"]
---
<!-- meta -->
# Provider Routing / Models / Endpoints

**OpenRouter** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** OpenRouter. *Provider Routing*; *Models* SDK reference; *Endpoints* SDK reference. OpenRouter documentation. Undated living documentation, retrieved 2026-10-19.

Primary evidence: [source 1](https://openrouter.ai/docs/guides/routing/provider-selection) · [source 2](https://openrouter.ai/docs/client-sdks/typescript/sdks/models/README.md) · [source 3](https://openrouter.ai/docs/client-sdks/typescript/sdks/endpoints/README.md)

Stable key: `openrouterndrouting` · LIT aliases: LIT-108 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-108 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-108--openrouter-routing-and-user-filtered-discovery). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** OpenRouter. *Provider Routing*; *Models* SDK reference; *Endpoints* SDK reference. OpenRouter documentation. Undated living documentation, retrieved 2026-10-19.

**C-108, attributed report claims:** The report says supported parameters describe the broker path and that account/region/endpoint scope matters. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** The user-filtered listing and `require_parameters` are concrete additions to the report's implementation advice.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Routing can select among providers with different parameter support. The routing guide says unsupported parameters can be ignored unless strict parameter requirements apply. The SDK documents `listForUser`, filtered by preferences, privacy settings, guardrails and regional hostname, plus endpoint listing for a model. These surfaces give more specific evidence than the global catalogue while still not guaranteeing a successful future request.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

Routing can select among providers with different parameter support. These surfaces give more specific evidence than the global catalogue while still not guaranteeing a successful future request.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-03 — Account and endpoint identity. Design differs (how).** CAP subjects and cross-route reuse use route kind and base URL host; the report proposes richer account/region/operation scope. Suggestion: include base path, API version, deployment, account/project/workspace scope and operation in evidence/cache identity, using opaque local IDs and never credentials or credential hashes. Evidence: LIT-093, LIT-095, LIT-097, LIT-108.

- **REC-CAP-04 — Complete and authoritative inventories. Design differs (how).** CAP-2 treats a model missing from a fresh list as unavailable. Pagination, lifecycle filters, text-only defaults and broker account filtering make some lists incomplete for that purpose. Suggestion: distinguish successful complete inventory, filtered inventory, partial fetch and failure before removing models; distinguish listed from callable. Evidence: LIT-094, LIT-096, LIT-107–LIT-108.

- **REC-CAP-07 — Richer feature semantics. Design differs (how).** CAP-5 uses scalar equality/minimum requirements, and its generic `tools` rule does not express provider tools, native schema guarantees, parallel calls, reasoning control or conditional API support. Suggestion: add only the namespaced distinctions needed by real steps, preserving operation and constraints rather than adopting the report's entire nested schema at once. Evidence: LIT-092, LIT-094, LIT-106–LIT-110.

- **REC-CAP-10 — Resolution precedence. Design differs (how).** CAP-3 fixes project override, host override, reported, probed, observed. The report proposes scope/field-aware precedence and sometimes ranks observations above reports. Suggestion: ask Johannes whether same-scope operational failures should constrain advertised support; preserve competing evidence and explicit overrides, without replacing the current order automatically. Evidence: LIT-093–LIT-099, LIT-108; no source mandates one universal resolver.

## Open questions

Evidence gap: Routing can select among providers with different parameter support. These surfaces give more specific evidence than the global catalogue while still not guaranteeing a successful future request.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-108 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** OpenRouter. *Provider Routing*. Publisher/platform: openrouter.ai. Undated living documentation; reused original source cluster. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The routing contract defaults require_parameters to false. Requesting it restricts eligible providers to those supporting all parameters. Thus model-catalog advertisement does not automatically enforce route support. The broker's scope remains distinct from a direct Anthropic account or local engine.

### Checks, version and read scope

** Provider preference table and strict-parameter option.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-51 | Broker context/parameter metadata is generally a union or lowest-common denominator transferable to direct/local routes. | no | LIT-107, LIT-108, LIT-535. Primary schema names top-provider fields; strict parameter routing is optional. No generic transfer rule follows. |
| GEM-CL-CAP-57 | Live provider fields must always override external data in exactly the proposed precedence order. | not verifiable | LIT-094, LIT-108, LIT-488. Scope-aware operational limits are useful. One universal precedence policy is not standardized or validated. |
| GEM-CL-CAP-73 | Every listed provider's structured-output strategy is equivalent native constrained grammar. | partly | LIT-092, LIT-543, LIT-546, LIT-539, LIT-108, LIT-551. Documented native schema mechanisms exist; request shapes, schema subsets, routing and failure cases differ. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is ** Provider preference table and strict-parameter option.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Provider Routing / Models / Endpoints evidence within [[Provider capabilities]]. The routing contract defaults require_parameters to false.

### Ours vs theirs

Thus model-catalog advertisement does not automatically enforce route support. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Thus model-catalog advertisement does not automatically enforce route support.

Related source identities: [[openaindreasoningoutputs|LIT-092]], [[anthropicndmodels|LIT-094]], [[openrouterndcatalogue|LIT-107]], [[gem488-models-dev-api-routing-pricing-and-capability-checks-wavespeed-bl|LIT-488]], [[gem535-migrate-to-openrouter-in-one-prompt|LIT-535]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]], [[gem543-structured-outputs|LIT-543]], [[gem546-structured-outputs|LIT-546]], [[gem551-migrate-to-the-responses-api|LIT-551]].
