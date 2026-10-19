---
key: litellmndcostmap
aliases: ["LIT-103"]
lit_ids: ["LIT-103"]
status: skimmed
relevance: useful
dmw: ["CAP-1", "CAP-2", "CAP-3", "CAP-4", "CAP-5"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_data_cluster
tags: ["capabilities"]
---
<!-- meta -->
# model_prices_and_context_window.json

**Berri AI and LiteLLM contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Berri AI and LiteLLM contributors. *model_prices_and_context_window.json*, including `sample_spec`. GitHub `BerriAI/litellm`, `main` branch. Undated living data file, retrieved 2026-10-19.

Primary evidence: [source 1](https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json) · [source 2](https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json)

Stable key: `litellmndcostmap` · LIT aliases: LIT-103 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-103 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-103--litellm-model-cost-and-capability-map). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Berri AI and LiteLLM contributors. *model_prices_and_context_window.json*, including `sample_spec`. GitHub `BerriAI/litellm`, `main` branch. Undated living data file, retrieved 2026-10-19.

**C-103, attributed report claims:** The LiteLLM subsection lists a broad feature and pricing matrix beyond simple input/output prices. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** Schema breadth does not establish row completeness or accuracy.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The sample specification documents input/output limits, several billing meters, regions and support flags for reasoning, vision, audio, function calls, parallel calls, response schemas, caching and web search. Legacy `max_tokens` has fallback semantics and is not an unambiguous combined context limit. `sample_spec` itself is not a real model entry. Not every model row contains every field.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

Legacy `max_tokens` has fallback semantics and is not an unambiguous combined context limit. `sample_spec` itself is not a real model entry.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-08 — Optional registry enrichment. Design differs (how).** CAP-1 names five sources and excludes shipped model tables; it has no registry source. The report adds Models.dev, LiteLLM and a preferred registry ranking. Suggestion: discuss an optional, revisioned, locally cached registry source as a later extension; do not make an online registry a new MVP dependency or silently treat its records as provider reports. Evidence: LIT-101–LIT-105; C-CAP-02 remains unverified.

- **REC-CAP-16 — Pricing by route and meter. New idea not yet covered in the capability spec.** The report proposes extensible meters and conditions rather than two fixed prices. Suggestion: keep prices scoped to provider path, currency, unit, tier and conditions; distinguish unknown cost from zero and flag skipped unknown pricing conditions rather than silently treating an estimate as complete. Evidence: LIT-103–LIT-105, LIT-107. OpenRouter says to skip unknown overrides; marking the estimate incomplete is a DMW recommendation.

## Open questions

Evidence gap: Legacy `max_tokens` has fallback semantics and is not an unambiguous combined context limit. `sample_spec` itself is not a real model entry.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-103 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Berri AI and LiteLLM contributors. *litellm/model_prices_and_context_window.json at main · BerriAI/litellm · GitHub*. Publisher/platform: github.com. Moving GitHub main data file; undated. Retrieved/checked 2026-10-19. Citation IDs: 56.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The GitHub file wrapper was reachable but refused to render the large file. The raw URL was then fetched and parsed. Its sample_spec verifies broad limits, feature flags and pricing meters. The current main file had 76086 lines and 2926690 bytes; the cited fork had 41180 lines and 1471430 bytes.

### Checks, version and read scope

GitHub wrapper plus raw JSON sample_spec; full bytes parsed, not every model row independently validated.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-41 | Models.dev is architecturally cleanest and LiteLLM uniquely largest. | not verifiable | LIT-488, LIT-526, LIT-527, LIT-103. No comparative coverage, accuracy, independence or architecture study establishes the superlatives. |
| GEM-CL-CAP-42 | LiteLLM's raw map contains broad feature, limit and price-meter data. | yes | LIT-103, LIT-489. sample_spec and parsed current data verify the breadth, not every row's completeness. |
| GEM-CL-CAP-43 | The cited LiteLLM map has one coherent 2.78 MB / 41000-line snapshot. | partly | LIT-103, LIT-528, LIT-527. Current upstream is 76086 lines / 2926690 bytes; fork is 41180 / 1471430. Historical essays are separate snapshots. |
| GEM-CL-CAP-52 | Unknown limits/prices must remain distinct from verified zero values. | yes | LIT-489, LIT-488, LIT-103. Supported as an evidence distinction. It does not imply every source implements it correctly. |
| GEM-CL-CAP-81 | The proposed token-only pricing schema preserves every billing meter discussed. | no | LIT-103, LIT-107. Data includes non-token meters and conditions. The proposal loses some of the source information. |

### Numbers and setup limits

The current main file had 76086 lines and 2926690 bytes; the cited fork had 41180 lines and 1471430 bytes.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for model_prices_and_context_window.json evidence within [[Provider capabilities]]. The GitHub file wrapper was reachable but refused to render the large file.

### Ours vs theirs

Its sample_spec verifies broad limits, feature flags and pricing meters. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Its sample_spec verifies broad limits, feature flags and pricing meters.

Related source identities: [[openrouterndcatalogue|LIT-107]], [[gem488-models-dev-api-routing-pricing-and-capability-checks-wavespeed-bl|LIT-488]], [[gem489-catalog-package-github-com-voocel-litellm-catalog-go-packages|LIT-489]], [[gem526-models-dev-makes-model-routing-feel-like-infrastructure|LIT-526]], [[gem527-how-model-use-has-changed-in-2025|LIT-527]], [[gem528-litellm-1-model-prices-and-context-window-json-at-litellm-interna|LIT-528]].
