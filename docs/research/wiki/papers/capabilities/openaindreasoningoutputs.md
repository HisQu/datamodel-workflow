---
key: openaindreasoningoutputs
aliases: ["LIT-092"]
lit_ids: ["LIT-092"]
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
# Reasoning models / Structured model outputs

**OpenAI** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** OpenAI. *Reasoning models*; *Structured model outputs*. OpenAI API documentation. Undated living documentation, retrieved 2026-10-19. Responses and Chat Completions are separate API operations.

Primary evidence: [source 1](https://developers.openai.com/api/docs/guides/reasoning) · [source 2](https://developers.openai.com/api/docs/guides/structured-outputs)

Stable key: `openaindreasoningoutputs` · LIT aliases: LIT-092 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-092 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-092--openai-reasoning-and-structured-output-semantics). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** OpenAI. *Reasoning models*; *Structured model outputs*. OpenAI API documentation. Undated living documentation, retrieved 2026-10-19. Responses and Chat Completions are separate API operations.

**C-092, attributed report claims:** “Einheitliche Semantik” separates reasoning availability, control and returned representation, and separates JSON syntax, schema enforcement and tool-argument schemas. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** These docs support the distinctions; the report’s proposed universal hierarchy remains a DMW design proposal.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Reasoning effort and its defaults depend on the model and API surface. Structured Outputs and JSON mode have different guarantees: schema adherence versus JSON syntax, with documented exceptions and restrictions. These distinctions support preserving mechanism and operation in evidence. They do not permit inferring support from fluent output, a model-name prefix or a single valid JSON response.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

Structured Outputs and JSON mode have different guarantees: schema adherence versus JSON syntax, with documented exceptions and restrictions. They do not permit inferring support from fluent output, a model-name prefix or a single valid JSON response.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-07 — Richer feature semantics. Design differs (how).** CAP-5 uses scalar equality/minimum requirements, and its generic `tools` rule does not express provider tools, native schema guarantees, parallel calls, reasoning control or conditional API support. Suggestion: add only the namespaced distinctions needed by real steps, preserving operation and constraints rather than adopting the report's entire nested schema at once. Evidence: LIT-092, LIT-094, LIT-106–LIT-110.

## Open questions

Evidence gap: Structured Outputs and JSON mode have different guarantees: schema adherence versus JSON syntax, with documented exceptions and restrictions. They do not permit inferring support from fluent output, a model-name prefix or a single valid JSON response.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-092 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** OpenAI. *Reasoning models and Structured model outputs*. Publisher/platform: developers.openai.com. Undated living guides; reused original source cluster. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The guides distinguish API operations, model-dependent effort, structured schema output, strict function calls and JSON mode. The Responses reasoning example uses reasoning.effort. This supports separate semantic dimensions, not a universal low/medium/high parameter vocabulary or an automatic equivalence of constrained generation and tool emulation.

### Checks, version and read scope

** Reasoning request example and compatibility; structured output/JSON mode and strict-tool sections.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-59 | A 1–5-token probe and HTTP 200/400/422 can resolve feature support reliably. | no | LIT-487, LIT-498, LIT-092, LIT-539. Acceptance can ignore input/parameters; failures can reflect auth, limits, schema or parser setup. No reliability experiment was run. |
| GEM-CL-CAP-66 | OpenAI Responses and Chat Completions both accept native reasoning_effort and response_format identically. | no | LIT-092, LIT-551, LIT-491, LIT-537. Responses uses reasoning.effort and text.format. Allowed levels and compatible tools vary by model/operation. |
| GEM-CL-CAP-73 | Every listed provider's structured-output strategy is equivalent native constrained grammar. | partly | LIT-092, LIT-543, LIT-546, LIT-539, LIT-108, LIT-551. Documented native schema mechanisms exist; request shapes, schema subsets, routing and failure cases differ. |
| GEM-CL-CAP-74 | A canonicalizer can inject additionalProperties:false or remove unsupported schema parts without changing the step contract. | no | LIT-092, LIT-543, LIT-546. These can change permitted outputs. Validate against the original schema and reject unsupported requirements or explicitly version the transformation. |
| GEM-CL-CAP-75 | JSON syntax mode needs prompt guidance and client-side schema validation to meet a richer contract. | yes | LIT-497, LIT-092. Ollama documents whitespace risk without JSON instructions. Syntax alone is not schema enforcement. |
| GEM-CL-CAP-76 | Forcing any tool-capable model to call a synthetic function guarantees strict schema output. | no | LIT-092, LIT-543, LIT-539. Generic tool support does not imply strict argument constraints or native grammar support. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is ** Reasoning request example and compatibility; structured output/JSON mode and strict-tool sections.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Reasoning models / Structured model outputs evidence within [[Provider capabilities]]. The guides distinguish API operations, model-dependent effort, structured schema output, strict function calls and JSON mode.

### Ours vs theirs

This supports separate semantic dimensions, not a universal low/medium/high parameter vocabulary or an automatic equivalence of constrained generation and tool emulation. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? This supports separate semantic dimensions, not a universal low/medium/high parameter vocabulary or an automatic equivalence of constrained generation and tool emulation.

Related source identities: [[openrouterndrouting|LIT-108]], [[gem487-vllm-quirks-netclaw|LIT-487]], [[gem491-openai-language-models-spice-ai-cloud-docs-spice-ai|LIT-491]], [[gem497-ollama-docs-api-md-at-main-ollama-ollama-github|LIT-497]], [[gem498-pi-ollama-cloud-packages-pi|LIT-498]], [[gem537-scorecontent-ai-writer-wordpress-plugin-wordpress-org-deutsch|LIT-537]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]], [[gem543-structured-outputs|LIT-543]], [[gem546-structured-outputs|LIT-546]], [[gem551-migrate-to-the-responses-api|LIT-551]].
