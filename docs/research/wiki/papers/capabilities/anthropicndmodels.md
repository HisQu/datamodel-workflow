---
key: anthropicndmodels
aliases: ["LIT-094"]
lit_ids: ["LIT-094"]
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
# List Models

**Anthropic** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Anthropic. *List Models*. Claude API Reference. Undated living documentation, retrieved 2026-10-19. REST `/v1/models`; API version is supplied through `anthropic-version`.

Primary evidence: [source 1](https://platform.claude.com/docs/en/api/models/list)

Stable key: `anthropicndmodels` · LIT aliases: LIT-094 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-094 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-094--anthropic-models-api). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **partly**. Audit checked: **2026-10-19**.

**Audit citation:** Anthropic. *List Models*. Claude API Reference. Undated living documentation, retrieved 2026-10-19. REST `/v1/models`; API version is supplied through `anthropic-version`.

**C-094, attributed report claims:** The Anthropic subsection lists these fields, thinking types and effort controls, calls known capability keys complete, and calls Anthropic the best native example. **Support: partly. Identity/URL: verified. Checked: 2026-10-19.** The documented fields are supported. The report omits the nullable parent and lifecycle/account qualifications. “Best” is an unevaluated comparison. A `server_tools` flag does not itself establish arbitrary client-defined tool support.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The schema includes lifecycle dates, model line, input/output limits and a nullable capability object. Known capability keys are present when that object is provided. It distinguishes thinking, effort, image/PDF input, structured outputs and server tools. The line field explicitly forbids deriving the line from the ID. Pagination, workspace selection and lifecycle filtering matter. Deprecated models may remain callable only for organizations with existing access; retired entries require an explicit lifecycle filter.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

The schema includes lifecycle dates, model line, input/output limits and a nullable capability object. Known capability keys are present when that object is provided. It distinguishes thinking, effort, image/PDF input, structured outputs and server tools. The line field explicitly forbids deriving the line from the ID. Pagination, workspace selection and lifecycle filtering matter. Deprecated models may remain callable only for organizations with existing access; retired entries require an explicit lifecycle filter.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-01 — Data-driven discovery. Agrees with the design.** CAP-1–CAP-2 already require facts with sources, opaque model IDs and shape adapters. Suggestion: retain this foundation and use recorded provider fixtures; ship protocol mappings, not model-family facts. Evidence: LIT-090, LIT-094, LIT-096, LIT-101.

- **REC-CAP-02 — Adapter request contracts. Design differs (how).** CAP-2 says `GET {base_url}/models` always, while native Gemini, Ollama and Anthropic need different paths, headers, methods or versions; CN-6 currently executes OpenAI-compatible chat completions. Suggestion: configure discovery request shape and executable operation separately, so metadata discovery never implies that the route can run that native API. Evidence: LIT-094, LIT-096, LIT-098, LIT-100.

- **REC-CAP-04 — Complete and authoritative inventories. Design differs (how).** CAP-2 treats a model missing from a fresh list as unavailable. Pagination, lifecycle filters, text-only defaults and broker account filtering make some lists incomplete for that purpose. Suggestion: distinguish successful complete inventory, filtered inventory, partial fetch and failure before removing models; distinguish listed from callable. Evidence: LIT-094, LIT-096, LIT-107–LIT-108.

- **REC-CAP-07 — Richer feature semantics. Design differs (how).** CAP-5 uses scalar equality/minimum requirements, and its generic `tools` rule does not express provider tools, native schema guarantees, parallel calls, reasoning control or conditional API support. Suggestion: add only the namespaced distinctions needed by real steps, preserving operation and constraints rather than adopting the report's entire nested schema at once. Evidence: LIT-092, LIT-094, LIT-106–LIT-110.

- **REC-CAP-09 — Explicit identity joins. Agrees with the design.** CAP-3 avoids merging provider routes merely because model IDs match. Suggestion: use explicit canonical links for display/enrichment, preserve provider overrides, and leave unknown joins unset instead of deriving capability or provider identity from names. Evidence: LIT-094, LIT-101.

- **REC-CAP-10 — Resolution precedence. Design differs (how).** CAP-3 fixes project override, host override, reported, probed, observed. The report proposes scope/field-aware precedence and sometimes ranks observations above reports. Suggestion: ask Johannes whether same-scope operational failures should constrain advertised support; preserve competing evidence and explicit overrides, without replacing the current order automatically. Evidence: LIT-093–LIT-099, LIT-108; no source mandates one universal resolver.

## Open questions

Evidence gap: The schema includes lifecycle dates, model line, input/output limits and a nullable capability object. Known capability keys are present when that object is provided. It distinguishes thinking, effort, image/PDF input, structured outputs and server tools. The line field explicitly forbids deriving the line from the ID. Pagination, workspace selection and lifecycle filtering matter. Deprecated models may remain callable only for organizations with existing access; retired entries require an explicit lifecycle filter.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-094 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Anthropic. *List Models - Claude API Reference*. Publisher/platform: platform.claude.com. Undated living Claude API Reference; REST /v1/models. Retrieved/checked 2026-10-19. Citation IDs: 6.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The exact schema includes nullable capabilities and limits, model line, lifecycle and retirement metadata. Retired entries require an explicit lifecycle filter. A past retirement date alone is not proof of retirement. The schema distinguishes feature substructures rather than one universal supported flag for every concept.

### Checks, version and read scope

Query lifecycle/limit, ModelInfo, capability example and retirement field descriptions.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-01 | The inspected discovery surfaces expose materially different metadata. | yes | LIT-090, LIT-094, LIT-096, LIT-098, LIT-539. Verified provider contracts support the bounded comparison, not a universal nonexistence theorem. |
| GEM-CL-CAP-03 | OpenAI is the industry's most minimalist and Anthropic the most granular native discovery API. | not verifiable | LIT-090, LIT-094. No exhaustive comparative coverage/quality study was supplied. |
| GEM-CL-CAP-07 | Anthropic ModelInfo supplies limits, line, capability and lifecycle structures exactly as summarized. | partly | LIT-094, LIT-495. Fields exist, but parent capabilities and limits can be null; some substructures have more than one supported flag. |
| GEM-CL-CAP-08 | Haiku 3 retired 2026-04-20; Sonnet 4 and Opus 4 retired 2026-06-15; retirement is operationally important. | yes | LIT-094, LIT-541. Current primary history confirms dates. June is past, not upcoming. Default listings omit retired records; scheduled dates can change. |
| GEM-CL-CAP-57 | Live provider fields must always override external data in exactly the proposed precedence order. | not verifiable | LIT-094, LIT-108, LIT-488. Scope-aware operational limits are useful. One universal precedence policy is not standardized or validated. |
| GEM-CL-CAP-67 | Anthropic effort, manual budgets and context clearing normalize transparently. | partly | LIT-094, LIT-542, LIT-538. Controls exist. Manual-budget exceptions, generation differences and context-editing beta/config rules defeat automatic proportional equivalence. |
| GEM-CL-CAP-72 | Hosted server tools and /v1/skills can be treated as one uniform model tool-use flag. | partly | LIT-094, LIT-062, LIT-538. Hosted skills are real but require their environment and code-execution surface. Client tools and skills remain separate. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Query lifecycle/limit, ModelInfo, capability example and retirement field descriptions.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for List Models evidence within [[Provider capabilities]]. The exact schema includes nullable capabilities and limits, model line, lifecycle and retirement metadata.

### Ours vs theirs

The exact schema includes nullable capabilities and limits, model line, lifecycle and retirement metadata. A past retirement date alone is not proof of retirement. The schema distinguishes feature substructures rather than one universal supported flag for every concept. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The exact schema includes nullable capabilities and limits, model line, lifecycle and retirement metadata. A past retirement date alone is not proof of retirement. The schema distinguishes feature substructures rather than one universal supported flag for every concept.

Related source identities: [[anthropicndagentskills|LIT-062]], [[openaindmodelinventory|LIT-090]], [[google2026models|LIT-096]], [[ollamandmodels|LIT-098]], [[openrouterndrouting|LIT-108]], [[gem488-models-dev-api-routing-pricing-and-capability-checks-wavespeed-bl|LIT-488]], [[gem495-issue-auto-fetch-models-fails-for-anthropic-connection-due-to-non|LIT-495]], [[gem538-llm-provider-configuration-tinymce-documentation|LIT-538]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]], [[gem541-model-deprecations|LIT-541]], [[gem542-thinking-controls-manual-budgets-and-migration|LIT-542]].
