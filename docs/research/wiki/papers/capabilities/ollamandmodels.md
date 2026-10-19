---
key: ollamandmodels
aliases: ["LIT-098"]
lit_ids: ["LIT-098"]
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
# List models / Show model details

**Ollama contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Ollama contributors. *List models*; *Show model details*. Ollama API documentation. Undated living documentation, retrieved 2026-10-19. `GET /api/tags`; `POST /api/show`.

Primary evidence: [source 1](https://docs.ollama.com/api/tags) · [source 2](https://docs.ollama.com/api-reference/show-model-details) · [source 3](https://docs.ollama.com/llms.txt)

Stable key: `ollamandmodels` · LIT aliases: LIT-098 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-098 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-098--ollama-inventory-and-model-details). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Ollama contributors. *List models*; *Show model details*. Ollama API documentation. Undated living documentation, retrieved 2026-10-19. `GET /api/tags`; `POST /api/show`.

**C-098, attributed report claims:** The Ollama subsection says tags and show provide complementary discovery information, including `<architecture>.context_length` and a `capabilities` array. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** The originally attempted documentation path `/api/show` failed; the REST endpoint itself is still `/api/show`.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Tags supplies artifact and model details such as digest, size and quantization. Show supplies capabilities, parameters and architecture-specific metadata. Current show documentation additionally exposes thinking controls and renderer/parser metadata. A model's architecture context maximum is distinguishable from its configured context. These are local deployment observations, not globally transferable facts about every installation with the same name.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

These are local deployment observations, not globally transferable facts about every installation with the same name.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-02 — Adapter request contracts. Design differs (how).** CAP-2 says `GET {base_url}/models` always, while native Gemini, Ollama and Anthropic need different paths, headers, methods or versions; CN-6 currently executes OpenAI-compatible chat completions. Suggestion: configure discovery request shape and executable operation separately, so metadata discovery never implies that the route can run that native API. Evidence: LIT-094, LIT-096, LIT-098, LIT-100.

- **REC-CAP-06 — Limits and local deployments. New idea not yet covered in full.** CAP vocabulary has context/output keys but does not preserve every input/combined/configured limit distinction. Suggestion: retain separate declared input, output, combined context and configured runtime capacity, using effective local capacity for matching when known. Evidence: LIT-096, LIT-098–LIT-099, LIT-107.

- **REC-CAP-10 — Resolution precedence. Design differs (how).** CAP-3 fixes project override, host override, reported, probed, observed. The report proposes scope/field-aware precedence and sometimes ranks observations above reports. Suggestion: ask Johannes whether same-scope operational failures should constrain advertised support; preserve competing evidence and explicit overrides, without replacing the current order automatically. Evidence: LIT-093–LIT-099, LIT-108; no source mandates one universal resolver.

## Open questions

Evidence gap: These are local deployment observations, not globally transferable facts about every installation with the same name.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-098 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Ollama contributors. *Show model details - Ollama*. Publisher/platform: docs.ollama.com. Undated living API documentation; POST /api/show. Retrieved/checked 2026-10-19. Citation IDs: 13.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The show response documents capability names, thinking choices, template origin, model metadata and parameters. The example's num_ctx is a configuration value. Separate official context documentation describes runtime settings and inspection. A show example cannot certify the active allocation or every request's limit.

### Checks, version and read scope

Request/response fields, example and template_source. Primary resolution: LIT-099.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-01 | The inspected discovery surfaces expose materially different metadata. | yes | LIT-090, LIT-094, LIT-096, LIT-098, LIT-539. Verified provider contracts support the bounded comparison, not a universal nonexistence theorem. |
| GEM-CL-CAP-13 | Ollama show exposes capabilities, thinking controls, model_info, parameters and template origin. | yes | LIT-098. Current show contract confirms these fields; individual presence and meaning still matter. |
| GEM-CL-CAP-14 | num_ctx read from show proves active allocated capacity and guarantees over-limit prompts hard-fail. | no | LIT-098, LIT-099. Configuration defaults, request settings, allocated runtime and overflow behavior are distinct. This guarantee is not established. |
| GEM-CL-CAP-69 | Ollama thinking is universally a reversible boolean inferred from show. | partly | LIT-098, LIT-497, LIT-498. Some contracts expose boolean values; generation accepts levels too. Use the actual advertised choices, not a fixed toggle. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is Request/response fields, example and template_source. Primary resolution: LIT-099.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for List models / Show model details evidence within [[Provider capabilities]]. The example's num_ctx is a configuration value. Separate official context documentation describes runtime settings and inspection.

### Ours vs theirs

A show example cannot certify the active allocation or every request's limit. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? A show example cannot certify the active allocation or every request's limit.

Related source identities: [[openaindmodelinventory|LIT-090]], [[anthropicndmodels|LIT-094]], [[google2026models|LIT-096]], [[ollamandcontext|LIT-099]], [[gem497-ollama-docs-api-md-at-main-ollama-ollama-github|LIT-497]], [[gem498-pi-ollama-cloud-packages-pi|LIT-498]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]].
