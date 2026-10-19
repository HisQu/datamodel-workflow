---
key: modelsdevndrecords
aliases: ["LIT-101"]
lit_ids: ["LIT-101"]
status: skimmed
relevance: useful
dmw: ["CAP-1", "CAP-2", "CAP-3", "CAP-4", "CAP-5"]
read: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied"
evidence_scope: "Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied; imported from the completed DMW audit, not a new primary-source reading"
checked_date: 2026-10-19
identity_verified: true
source_type: software_documentation_cluster
tags: ["capabilities"]
---
<!-- meta -->
# Models.dev: An open-source database of AI models

**Models.dev contributors, hosted by Anomaly** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Models.dev contributors, hosted by Anomaly. *Models.dev: An open-source database of AI models*, README. GitHub repository `anomalyco/models.dev`, `dev` branch. Undated living repository documentation, retrieved 2026-10-19.

Primary evidence: [source 1](https://github.com/anomalyco/models.dev) · [source 2](https://raw.githubusercontent.com/anomalyco/models.dev/dev/README.md)

Stable key: `modelsdevndrecords` · LIT aliases: LIT-101 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-101 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-101--modelsdev-canonical-and-provider-records). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Models.dev contributors, hosted by Anomaly. *Models.dev: An open-source database of AI models*, README. GitHub repository `anomalyco/models.dev`, `dev` branch. Undated living repository documentation, retrieved 2026-10-19.

**C-101, attributed report claims:** “Externe Registries” and “Opaque IDs” describe canonical/provider separation, field overrides and explicit canonical IDs instead of name guessing. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** The recommendation to rank this registry first is evaluated separately in C-CAP-02.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Community-maintained TOML records distinguish canonical models from provider deployments. Provider records can inherit through `base_model`, override fields and expose `canonical_model_id` in generated output. Fields include features, modalities, limits and costs. Separate model-only and combined catalogues are documented. The documentation establishes explicit relationships; it does not certify their correctness for every deployment or account.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

The documentation establishes explicit relationships; it does not certify their correctness for every deployment or account.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-01 — Data-driven discovery. Agrees with the design.** CAP-1–CAP-2 already require facts with sources, opaque model IDs and shape adapters. Suggestion: retain this foundation and use recorded provider fixtures; ship protocol mappings, not model-family facts. Evidence: LIT-090, LIT-094, LIT-096, LIT-101.

- **REC-CAP-08 — Optional registry enrichment. Design differs (how).** CAP-1 names five sources and excludes shipped model tables; it has no registry source. The report adds Models.dev, LiteLLM and a preferred registry ranking. Suggestion: discuss an optional, revisioned, locally cached registry source as a later extension; do not make an online registry a new MVP dependency or silently treat its records as provider reports. Evidence: LIT-101–LIT-105; C-CAP-02 remains unverified.

- **REC-CAP-09 — Explicit identity joins. Agrees with the design.** CAP-3 avoids merging provider routes merely because model IDs match. Suggestion: use explicit canonical links for display/enrichment, preserve provider overrides, and leave unknown joins unset instead of deriving capability or provider identity from names. Evidence: LIT-094, LIT-101.

## Open questions

Evidence gap: The documentation establishes explicit relationships; it does not certify their correctness for every deployment or account.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-101 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Models.dev contributors; Anomaly. *GitHub - anomalyco/models.dev: An open-source database of AI models. · GitHub*. Publisher/platform: github.com. Undated living GitHub README on dev. Retrieved/checked 2026-10-19. Citation IDs: 53.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The README documents canonical model metadata, provider overrides and explicit base_model/canonical_model_id links. It lists three public catalogs and type filters. Its exact TOML paths and field names differ from parts of the report and the blog's internal TypeScript names. It gives no safe prefix/date/quantization stripping algorithm.

### Checks, version and read scope

API, Adding Model Metadata and inheritance examples.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-39 | Models.dev separates canonical facts from provider overrides and provides api.json, models.json and catalog.json. | yes | LIT-101. README and live payloads verify endpoints and explicit base_model/canonical_model_id links. |
| GEM-CL-CAP-40 | The report gives Models.dev's exact paths and field names. | partly | LIT-101, LIT-488. The blog labels camelCase names as its own internal type; native [limit].context/input/output and provider model paths differ. |
| GEM-CL-CAP-56 | Stripping vendor prefixes, date suffixes and quantization tags safely resolves canonical model identity. | no | LIT-101, LIT-489, LIT-487. Primary evidence supplies explicit relationships or exact keys, not this lossy heuristic. Deployment/model revisions must remain distinct. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is API, Adding Model Metadata and inheritance examples.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Models.dev: An open-source database of AI models evidence within [[Provider capabilities]]. The README documents canonical model metadata, provider overrides and explicit base_model/canonical_model_id links.

### Ours vs theirs

It gives no safe prefix/date/quantization stripping algorithm. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? It gives no safe prefix/date/quantization stripping algorithm.

Related source identities: [[gem487-vllm-quirks-netclaw|LIT-487]], [[gem488-models-dev-api-routing-pricing-and-capability-checks-wavespeed-bl|LIT-488]], [[gem489-catalog-package-github-com-voocel-litellm-catalog-go-packages|LIT-489]].
