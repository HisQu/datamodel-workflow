---
key: litellmndloader
aliases: ["LIT-104"]
lit_ids: ["LIT-104"]
status: skimmed
relevance: useful
dmw: ["CAP-1", "CAP-2", "CAP-3", "CAP-4", "CAP-5"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_source_cluster
tags: ["capabilities"]
---
<!-- meta -->
# get_model_cost_map.py / LICENSE

**Berri AI and LiteLLM contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Berri AI and LiteLLM contributors. *get_model_cost_map.py*; *LICENSE*. GitHub `BerriAI/litellm`, `main` branch. Undated living source, retrieved 2026-10-19; licence copyright 2023 Berri AI.

Primary evidence: [source 1](https://raw.githubusercontent.com/BerriAI/litellm/main/litellm/litellm_core_utils/get_model_cost_map.py) · [source 2](https://raw.githubusercontent.com/BerriAI/litellm/main/LICENSE)

Stable key: `litellmndloader` · LIT aliases: LIT-104 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-104 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-104--litellm-loading-provenance-and-licence). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Berri AI and LiteLLM contributors. *get_model_cost_map.py*; *LICENSE*. GitHub `BerriAI/litellm`, `main` branch. Undated living source, retrieved 2026-10-19; licence copyright 2023 Berri AI.

**C-104, attributed report claims:** The registry comparison says LiteLLM loads GitHub `main` with a local fallback, calls its repository MIT-licensed and proposes it as an independent second feed. **Support: partly. Identity/URL: verified. Checked: 2026-10-19.** Loading is configuration/version-dependent; the blanket licence statement needs its directory exception. Independence of the data from other registries was not measured.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Current source supports remote and bundled maps, validation, fallback and provenance including source revision and ETag. It also names local-only settings and CLI paths using bundled data. The licence excludes the enterprise directory from the general MIT grant. The top-level map is outside that exception. This is evidence from current moving source, not a claim that all released LiteLLM versions behave alike.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

This is evidence from current moving source, not a claim that all released LiteLLM versions behave alike.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-08 — Optional registry enrichment. Design differs (how).** CAP-1 names five sources and excludes shipped model tables; it has no registry source. The report adds Models.dev, LiteLLM and a preferred registry ranking. Suggestion: discuss an optional, revisioned, locally cached registry source as a later extension; do not make an online registry a new MVP dependency or silently treat its records as provider reports. Evidence: LIT-101–LIT-105; C-CAP-02 remains unverified.

- **REC-CAP-12 — Freshness and fallback. New idea not yet covered in full.** CAP-2 timestamps facts; P-15's immutable-content caches do not by themselves solve mutable discovery freshness. Suggestion: retain source revision/response digest, adapter version, fetched/observed times and fallback status, with bounded local last-known-good caching and visible staleness. Evidence: LIT-104–LIT-105, LIT-107. A fresh failed fetch must not erase good historical evidence or become current access proof.

- **REC-CAP-16 — Pricing by route and meter. New idea not yet covered in the capability spec.** The report proposes extensible meters and conditions rather than two fixed prices. Suggestion: keep prices scoped to provider path, currency, unit, tier and conditions; distinguish unknown cost from zero and flag skipped unknown pricing conditions rather than silently treating an estimate as complete. Evidence: LIT-103–LIT-105, LIT-107. OpenRouter says to skip unknown overrides; marking the estimate incomplete is a DMW recommendation.

## Open questions

Evidence gap: This is evidence from current moving source, not a claim that all released LiteLLM versions behave alike.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-104 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Berri AI / LiteLLM contributors. *LiteLLM model-cost-map loader*. Publisher/platform: raw.githubusercontent.com. Undated moving main source; reused original source cluster. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The loader documents remote/local modes, CLI exceptions, validation and provenance. Its source fields include fallback reason, source revision and ETag. The report's claim about import loading is grounded, but not unconditional across configuration and entry points.

### Checks, version and read scope

** Module documentation, loader settings and source-info types.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-46 | LiteLLM always synchronously fetches the remote map on import unless only one environment flag is set. | partly | LIT-530, LIT-525, LIT-104. Import/startup fetch is real. Current loader has local-only configuration and CLI exceptions, so 'always' is too broad. |
| GEM-CL-CAP-55 | Bundled snapshots plus asynchronous refresh guarantee uninterrupted air-gapped operation. | partly | LIT-484, LIT-498, LIT-525, LIT-104. They can avoid network-dependent metadata startup. They cannot guarantee hosted inference, fresh access or model availability. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is ** Module documentation, loader settings and source-info types.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for get_model_cost_map.py / LICENSE evidence within [[Provider capabilities]]. The report's claim about import loading is grounded, but not unconditional across configuration and entry points.

### Ours vs theirs

The report's claim about import loading is grounded, but not unconditional across configuration and entry points. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The report's claim about import loading is grounded, but not unconditional across configuration and entry points.

Related source identities: [[gem484-raycast-store-models-dev|LIT-484]], [[gem498-pi-ollama-cloud-packages-pi|LIT-498]], [[gem525-auto-sync-new-models-day-0-launches-litellm|LIT-525]], [[gem530-bug-on-litellm-import-an-http-request-to-model-prices-and-context|LIT-530]].
