---
key: gwdgndsaia
aliases: ["LIT-100"]
lit_ids: ["LIT-100"]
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
# SAIA (API Management) / Available Models / Commercial Models

**Gesellschaft für wissenschaftliche Datenverarbeitung mbH Göttingen (GWDG)** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Gesellschaft für wissenschaftliche Datenverarbeitung mbH Göttingen (GWDG). *SAIA (API Management)*; *Available Models*; *Commercial Models*. Documentation for HPC. Undated living documentation, retrieved 2026-10-19. OpenAI-compatible v1 service and separately provisioned commercial access paths.

Primary evidence: [source 1](https://docs.hpc.gwdg.de/services/ai-services/saia/index.html) · [source 2](https://docs.hpc.gwdg.de/services/ai-services/chat-ai/models/index.html) · [source 3](https://docs.hpc.gwdg.de/services/ai-services/commercial-models/index.html)

Stable key: `gwdgndsaia` · LIT aliases: LIT-100 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-100 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-100--gwdgkisski-saia-and-academic-cloud). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Gesellschaft für wissenschaftliche Datenverarbeitung mbH Göttingen (GWDG). *SAIA (API Management)*; *Available Models*; *Commercial Models*. Documentation for HPC. Undated living documentation, retrieved 2026-10-19. OpenAI-compatible v1 service and separately provisioned commercial access paths.

**C-100, attributed report claims:** The KISSKI subsection says OpenAI-compatible endpoints plus separate model documentation are available, and recommends `/models` as credential-specific availability evidence. **Support: partly. Identity/URL: verified. Checked: 2026-10-19.** Compatibility and separate metadata are supported. A guarantee that every returned model is callable by that key was not established. The present table describes features in columns/prose; its exact old modality-table layout was not recovered. Do not equate institution-hosted service with local execution on the PC.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

GWDG documents compatibility, model and embedding endpoints, and a changing public model catalogue with context and feature descriptions. It distinguishes access routes: SAIA chat-completion APIs are not the separately provisioned Responses API path. Identity, institutional permissions and quotas affect usable access. Public tables therefore do not certify a particular credential's usable model set or rich `/models` capabilities.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

It distinguishes access routes: SAIA chat-completion APIs are not the separately provisioned Responses API path. Public tables therefore do not certify a particular credential's usable model set or rich `/models` capabilities.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-02 — Adapter request contracts. Design differs (how).** CAP-2 says `GET {base_url}/models` always, while native Gemini, Ollama and Anthropic need different paths, headers, methods or versions; CN-6 currently executes OpenAI-compatible chat completions. Suggestion: configure discovery request shape and executable operation separately, so metadata discovery never implies that the route can run that native API. Evidence: LIT-094, LIT-096, LIT-098, LIT-100.

## Open questions

Evidence gap: It distinguishes access routes: SAIA chat-completion APIs are not the separately provisioned Responses API path. Public tables therefore do not certify a particular credential's usable model set or rich `/models` capabilities.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-100 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** GWDG. *GWDG SAIA and available models*. Publisher/platform: docs.hpc.gwdg.de. Undated living primary documentation; page metadata 2026-10-15; reused original source cluster. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The documents confirm the endpoint family, OpenAI-compatible operations, dynamic hosted models and external routes. The current public model table differs from parts of the report. Public documentation and account-specific entitlement are separate. Institutional service hosting is remote execution from DMW's PC perspective.

### Checks, version and read scope

** API Usage endpoint list and entire hosted-model table.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-22 | Academic endpoints share OpenAI-compatible integration paths. | partly | LIT-100, LIT-503, LIT-504, LIT-505, LIT-508. GWDG compatibility is primary verified. Training setup and blocked forum evidence cannot establish every named gateway's precise API. |
| GEM-CL-CAP-23 | The enumerated GWDG model catalog is current and uniformly usable. | partly | LIT-482, LIT-100, LIT-507, LIT-508, LIT-509. The current table verifies many names but differs on entries such as GLM and smaller Qwen variants; institutional access can restrict models. |
| GEM-CL-CAP-24 | Academic /v1/models generally returns model_name, hosted_by and zero token prices. | no | LIT-510, LIT-100. The rich example is Goethe's /model/info. It is not evidence for the asserted common /models response. |
| GEM-CL-CAP-80 | Local inference or an academic host by itself verifies a zero price. | no | LIT-498, LIT-510, LIT-508. Record route-specific actual metering and terms. Local resource cost, subscription-equivalent prices, fair-use access and commercial routes differ. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is ** API Usage endpoint list and entire hosted-model table.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for SAIA (API Management) / Available Models / Commercial Models evidence within [[Provider capabilities]]. Institutional service hosting is remote execution from DMW's PC perspective.

### Ours vs theirs

Institutional service hosting is remote execution from DMW's PC perspective. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Institutional service hosting is remote execution from DMW's PC perspective.

Related source identities: [[gem482-gwdg-kisski-chat-ai-and-saia-free-inferencing|LIT-482]], [[gem498-pi-ollama-cloud-packages-pi|LIT-498]], [[gem503-coco-ai-academic-cloud|LIT-503]], [[gem504-setting-up-aichat-with-academic-cloud-gwdg-supplied-title-only|LIT-504]], [[gem505-setting-up-your-computer-secai-llm-training|LIT-505]], [[gem507-chat-ai-documentation-for-hpc|LIT-507]], [[gem508-institutional-access-to-ai-services-documentation-for-hpc|LIT-508]], [[gem509-components-and-implementations-monapipe|LIT-509]], [[gem510-ai-toollab-llm-api-access-ag-generative-ki|LIT-510]].

## AR-1/AR-2 audit supplement (2026-10-20)

**partly supported.** Code access, key non-sharing and quota header examples exist. The KISSKI service page confirms free-use quotas. Secret group-bot approval is not explicit.

[Claim and access audit](../../../literature/ar1-ar2-audit-research-citation-audit.md).

## AR-1/AR-2 audit supplement (2026-10-20)

**supported.** Institutional IdM supports delegated quotas and multi-tenancy for users/projects. It does not grant unrestricted group use of a free personal key.

[Claim and access audit](../../../literature/ar1-ar2-audit-research-citation-audit.md).
