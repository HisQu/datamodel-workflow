---
key: google2026models
aliases: ["LIT-096"]
lit_ids: ["LIT-096"]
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

**Google** · Official publisher material; see fullcitation · 2026

**Full citation:** Google. *Models*. Gemini API reference, Google AI for Developers. Page states last updated 2026-09-23 UTC; retrieved 2026-10-19. REST `v1beta` model list/get resources.

Primary evidence: [source 1](https://ai.google.dev/api/models)

Stable key: `google2026models` · LIT aliases: LIT-096 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-096 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-096--gemini-model-resources). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Google. *Models*. Gemini API reference, Google AI for Developers. Page states last updated 2026-09-23 UTC; retrieved 2026-10-19. REST `v1beta` model list/get resources.

**C-096, attributed report claims:** The Gemini comparison lists `name`, `baseModelId`, `version`, `inputTokenLimit`, `outputTokenLimit`, `supportedGenerationMethods`, `thinking` and sampling information, while noting remaining gaps. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** These are input/output maxima, not proof of a universally additive combined context window.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The resource documents base identity, version, input/output token limits, supported generation methods, thinking support and sampling metadata. It is paginated. It does not provide the full modality, tool, schema-enforcement and pricing matrix proposed in the report. An omitted `topK` has documented parameter semantics, illustrating why adapters must read individual field contracts.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

It does not provide the full modality, tool, schema-enforcement and pricing matrix proposed in the report.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-01 — Data-driven discovery. Agrees with the design.** CAP-1–CAP-2 already require facts with sources, opaque model IDs and shape adapters. Suggestion: retain this foundation and use recorded provider fixtures; ship protocol mappings, not model-family facts. Evidence: LIT-090, LIT-094, LIT-096, LIT-101.

- **REC-CAP-02 — Adapter request contracts. Design differs (how).** CAP-2 says `GET {base_url}/models` always, while native Gemini, Ollama and Anthropic need different paths, headers, methods or versions; CN-6 currently executes OpenAI-compatible chat completions. Suggestion: configure discovery request shape and executable operation separately, so metadata discovery never implies that the route can run that native API. Evidence: LIT-094, LIT-096, LIT-098, LIT-100.

- **REC-CAP-04 — Complete and authoritative inventories. Design differs (how).** CAP-2 treats a model missing from a fresh list as unavailable. Pagination, lifecycle filters, text-only defaults and broker account filtering make some lists incomplete for that purpose. Suggestion: distinguish successful complete inventory, filtered inventory, partial fetch and failure before removing models; distinguish listed from callable. Evidence: LIT-094, LIT-096, LIT-107–LIT-108.

- **REC-CAP-05 — Missing values and protocol defaults. Agrees with the design, with a report correction.** Unknown model facts must stay unknown, but ACP defines some omitted capabilities as unsupported and Gemini defines omitted-field behavior. Suggestion: let each versioned adapter apply documented defaults with evidence; never apply a blanket absent-to-false or absent-to-unknown conversion. Evidence: LIT-096, LIT-109.

- **REC-CAP-06 — Limits and local deployments. New idea not yet covered in full.** CAP vocabulary has context/output keys but does not preserve every input/combined/configured limit distinction. Suggestion: retain separate declared input, output, combined context and configured runtime capacity, using effective local capacity for matching when known. Evidence: LIT-096, LIT-098–LIT-099, LIT-107.

- **REC-CAP-10 — Resolution precedence. Design differs (how).** CAP-3 fixes project override, host override, reported, probed, observed. The report proposes scope/field-aware precedence and sometimes ranks observations above reports. Suggestion: ask Johannes whether same-scope operational failures should constrain advertised support; preserve competing evidence and explicit overrides, without replacing the current order automatically. Evidence: LIT-093–LIT-099, LIT-108; no source mandates one universal resolver.

## Open questions

Evidence gap: It does not provide the full modality, tool, schema-enforcement and pricing matrix proposed in the report.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-096 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Google. *Models  |  Gemini API  |  Google AI for Developers*. Publisher/platform: ai.google.dev. Gemini API reference, v1beta; prior audit recorded last-updated 2026-09-23; no newer publication date established here. Retrieved/checked 2026-10-19. Citation IDs: 14.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The Model resource supplies identity, input/output limits, generation methods, thinking and sampling fields. Listing is paginated. It defines what absent topK means. It does not include the full feature matrix attributed elsewhere, nor define structured output or thinking request parameters merely by listing their model-level support.

### Checks, version and read scope

models.list pagination and Model field definitions. Primary resolution: LIT-545, LIT-546.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-01 | The inspected discovery surfaces expose materially different metadata. | yes | LIT-090, LIT-094, LIT-096, LIT-098, LIT-539. Verified provider contracts support the bounded comparison, not a universal nonexistence theorem. |
| GEM-CL-CAP-10 | Gemini v1beta Model exposes limits, generation methods, thinking and sampling metadata with paginated listing. | yes | LIT-096. Exact field definitions read, including topK omission semantics. |
| GEM-CL-CAP-53 | Absence of evidence can never mean unsupported in a resolver. | no | LIT-109, LIT-516, LIT-096. ACP defines omission defaults; Gemini defines absent topK behavior. Source-specific rules take precedence over a slogan. |
| GEM-CL-CAP-68 | Gemini thinking and traces have one portable thinkingConfig/part mapping. | partly | LIT-096, LIT-544, LIT-545. Controls exist but operations/generations differ; current Interactions also uses thought steps and signatures. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is models.list pagination and Model field definitions. Primary resolution: LIT-545, LIT-546.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Models evidence within [[Provider capabilities]]. The Model resource supplies identity, input/output limits, generation methods, thinking and sampling fields.

### Ours vs theirs

The Model resource supplies identity, input/output limits, generation methods, thinking and sampling fields. It does not include the full feature matrix attributed elsewhere, nor define structured output or thinking request parameters merely by listing their model-level support. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? The Model resource supplies identity, input/output limits, generation methods, thinking and sampling fields. It does not include the full feature matrix attributed elsewhere, nor define structured output or thinking request parameters merely by listing their model-level support.

Related source identities: [[openaindmodelinventory|LIT-090]], [[anthropicndmodels|LIT-094]], [[ollamandmodels|LIT-098]], [[acpndinitialization|LIT-109]], [[gem516-github-agentclientprotocol-agent-client-protocol-a-protocol-for-c|LIT-516]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]], [[gem544-gemini-function-and-generation-contracts|LIT-544]], [[gem545-gemini-thinking|LIT-545]], [[gem546-structured-outputs|LIT-546]].
