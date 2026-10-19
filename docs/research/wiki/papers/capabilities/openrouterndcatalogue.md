---
key: openrouterndcatalogue
aliases: ["LIT-107"]
lit_ids: ["LIT-107"]
status: skimmed
relevance: useful
dmw: ["CAP-1", "CAP-2", "CAP-3", "CAP-4", "CAP-5"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: documentation
tags: ["capabilities"]
---
<!-- meta -->
# Models

**OpenRouter** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** OpenRouter. *Models*. OpenRouter documentation. Undated living documentation, retrieved 2026-10-19. `/api/v1/models` catalogue contract.

Primary evidence: [source 1](https://openrouter.ai/docs/guides/overview/models)

Stable key: `openrouterndcatalogue` · LIT aliases: LIT-107 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-107 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-107--openrouter-model-catalogue-and-conditional-pricing). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** OpenRouter. *Models*. OpenRouter documentation. Undated living documentation, retrieved 2026-10-19. `/api/v1/models` catalogue contract.

**C-107, attributed report claims:** The report describes `supported_parameters`, provider-specific context/output limits and extensible pricing conditions, and recommends treating OpenRouter as endpoint/broker evidence. **Support: partly. Identity/URL: verified. Checked: 2026-10-19.** The fields and scope are supported. The default listing is not a complete all-modality inventory. “Live” needs qualification because the schema is cached. No general open licence for the Models API dataset was established; free access is not itself such a licence.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The catalogue exposes architecture, parameter support, pricing and top-provider limits. It documents a shared input/output context budget, conditional pricing overrides and skipping unrecognized condition fields. The catalogue is edge-cached. Current defaults return text-output models; discovering embeddings and other output types requires the corresponding modality or `all`. Optional pagination also changes completeness. These are broker records, not intrinsic facts about all hosts.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

These are broker records, not intrinsic facts about all hosts.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-04 — Complete and authoritative inventories. Design differs (how).** CAP-2 treats a model missing from a fresh list as unavailable. Pagination, lifecycle filters, text-only defaults and broker account filtering make some lists incomplete for that purpose. Suggestion: distinguish successful complete inventory, filtered inventory, partial fetch and failure before removing models; distinguish listed from callable. Evidence: LIT-094, LIT-096, LIT-107–LIT-108.

- **REC-CAP-06 — Limits and local deployments. New idea not yet covered in full.** CAP vocabulary has context/output keys but does not preserve every input/combined/configured limit distinction. Suggestion: retain separate declared input, output, combined context and configured runtime capacity, using effective local capacity for matching when known. Evidence: LIT-096, LIT-098–LIT-099, LIT-107.

- **REC-CAP-07 — Richer feature semantics. Design differs (how).** CAP-5 uses scalar equality/minimum requirements, and its generic `tools` rule does not express provider tools, native schema guarantees, parallel calls, reasoning control or conditional API support. Suggestion: add only the namespaced distinctions needed by real steps, preserving operation and constraints rather than adopting the report's entire nested schema at once. Evidence: LIT-092, LIT-094, LIT-106–LIT-110.

- **REC-CAP-12 — Freshness and fallback. New idea not yet covered in full.** CAP-2 timestamps facts; P-15's immutable-content caches do not by themselves solve mutable discovery freshness. Suggestion: retain source revision/response digest, adapter version, fetched/observed times and fallback status, with bounded local last-known-good caching and visible staleness. Evidence: LIT-104–LIT-105, LIT-107. A fresh failed fetch must not erase good historical evidence or become current access proof.

- **REC-CAP-16 — Pricing by route and meter. New idea not yet covered in the capability spec.** The report proposes extensible meters and conditions rather than two fixed prices. Suggestion: keep prices scoped to provider path, currency, unit, tier and conditions; distinguish unknown cost from zero and flag skipped unknown pricing conditions rather than silently treating an estimate as complete. Evidence: LIT-103–LIT-105, LIT-107. OpenRouter says to skip unknown overrides; marking the estimate incomplete is a DMW recommendation.

## Open questions

Evidence gap: These are broker records, not intrinsic facts about all hosts.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-107 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** OpenRouter. *OpenRouter Models - Unified Access to 400+ AI Models*. Publisher/platform: openrouter.ai. Undated living Models guide and API schema. Retrieved/checked 2026-10-19. Citation IDs: 51.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The catalog is edge-cached and returns a response object containing data. By default it includes text-output models only. It exposes parameter support, modalities, primary-provider pricing and optional pagination. These qualifications contradict the report's entire live catalog, raw array and undefined union/lowest-common-denominator descriptions.

### Checks, version and read scope

Query parameters, Root Response, pagination, Model and TopProvider objects.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-48 | OpenRouter exposes modalities and parameters through an unauthenticated models API. | partly | LIT-107, LIT-534, LIT-531, LIT-532. Unauthenticated retrieval succeeded. It returns an object containing data, not a bare JSON array. |
| GEM-CL-CAP-49 | Unqualified /api/v1/models returns the entire all-modality catalog. | no | LIT-107, LIT-534. Default output is text only; other types need filters/all. Optional pagination must also be completed. |
| GEM-CL-CAP-50 | OpenRouter catalog metadata is strictly real-time and uncached. | no | LIT-107. The primary guide explicitly says edge-cached. 'Live' must mean current retrieved broker evidence with a timestamp. |
| GEM-CL-CAP-51 | Broker context/parameter metadata is generally a union or lowest-common denominator transferable to direct/local routes. | no | LIT-107, LIT-108, LIT-535. Primary schema names top-provider fields; strict parameter routing is optional. No generic transfer rule follows. |
| GEM-CL-CAP-81 | The proposed token-only pricing schema preserves every billing meter discussed. | no | LIT-103, LIT-107. Data includes non-token meters and conditions. The proposal loses some of the source information. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Query parameters, Root Response, pagination, Model and TopProvider objects.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Models evidence within [[Provider capabilities]]. The catalog is edge-cached and returns a response object containing data.

### Ours vs theirs

These qualifications contradict the report's entire live catalog, raw array and undefined union/lowest-common-denominator descriptions. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? These qualifications contradict the report's entire live catalog, raw array and undefined union/lowest-common-denominator descriptions.

Related source identities: [[litellmndcostmap|LIT-103]], [[openrouterndrouting|LIT-108]], [[gem531-openrouter-api-base-url-openai-compatible-endpoints|LIT-531]], [[gem532-for-ai-crawlers-text-only-openrouter|LIT-532]], [[gem534-multimodal-decisions-images-audio-and-video-in-the-openrouter-dec|LIT-534]], [[gem535-migrate-to-openrouter-in-one-prompt|LIT-535]].
