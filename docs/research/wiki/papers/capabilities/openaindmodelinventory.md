---
key: openaindmodelinventory
aliases: ["LIT-090"]
lit_ids: ["LIT-090"]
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
# List models / Deprecations

**OpenAI** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** OpenAI. *List models*; *Deprecations*. OpenAI API Reference / OpenAI API documentation. Undated living documentation, retrieved 2026-10-19. REST API `/v1/models`; no publication year asserted.

Primary evidence: [source 1](https://developers.openai.com/api/reference/resources/models/methods/list) · [source 2](https://developers.openai.com/api/docs/deprecations)

Stable key: `openaindmodelinventory` · LIT aliases: LIT-090 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-090 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-090--openai-model-inventory-and-retirement-metadata). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** OpenAI. *List models*; *Deprecations*. OpenAI API Reference / OpenAI API documentation. Undated living documentation, retrieved 2026-10-19. REST API `/v1/models`; no publication year asserted.

**C-090, attributed report claims:** In “OpenAI: `/models` ist absichtlich nur ein Inventar”, `id`, `created`, `object`, `owned_by` and `shutdown_date` are available; context, modalities, reasoning, tools, structured output and prices are absent from this list schema. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** Calling the inventory proof of successful inference would go beyond this evidence; account constraints are covered by LIT-093.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

The list resource documents model identity, creation time, object type, owner and optional `shutdown_date`. It does not expose the capability matrix discussed in the report. The retirement page explicitly recommends the field for programmatic monitoring. Its absence or null value means no announced shutdown date, rather than a promise of indefinite availability. The evidence is the documented contract, not a live account response.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

It does not expose the capability matrix discussed in the report. Its absence or null value means no announced shutdown date, rather than a promise of indefinite availability. The evidence is the documented contract, not a live account response.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-01 — Data-driven discovery. Agrees with the design.** CAP-1–CAP-2 already require facts with sources, opaque model IDs and shape adapters. Suggestion: retain this foundation and use recorded provider fixtures; ship protocol mappings, not model-family facts. Evidence: LIT-090, LIT-094, LIT-096, LIT-101.

## Open questions

Evidence gap: It does not expose the capability matrix discussed in the report. Its absence or null value means no announced shutdown date, rather than a promise of indefinite availability. The evidence is the documented contract, not a live account response.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-090 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** OpenAI. *List models | OpenAI API Reference*. Publisher/platform: developers.openai.com. Undated living API Reference; /v1/models. Retrieved/checked 2026-10-19. Citation IDs: 12.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

The exact list response defines id, created, object, owned_by and optional shutdown_date. The schema omits context, modalities, price, reasoning controls and endpoint compatibility. This verifies the inventory limitation. It does not prove an industry-wide ranking or the reliability of an undocumented dashboard endpoint.

### Checks, version and read scope

List response Model fields and examples.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-01 | The inspected discovery surfaces expose materially different metadata. | yes | LIT-090, LIT-094, LIT-096, LIT-098, LIT-539. Verified provider contracts support the bounded comparison, not a universal nonexistence theorem. |
| GEM-CL-CAP-02 | OpenAI models list contains basic identity and optional shutdown_date, without a complete capability or endpoint matrix. | yes | LIT-090. Exact response fields read; no account response requested. |
| GEM-CL-CAP-03 | OpenAI is the industry's most minimalist and Anthropic the most granular native discovery API. | not verifiable | LIT-090, LIT-094. No exhaustive comparative coverage/quality study was supplied. |
| GEM-CL-CAP-06 | An undocumented dashboard models endpoint is a usable discovery alternative. | not verifiable | LIT-492. The community post exists; no authenticated call or official stable contract was established. |

### Numbers and setup limits

The imported source entry supplies no quantitative experimental setup. Its bounded evidence is List response Model fields and examples.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for List models / Deprecations evidence within [[Provider capabilities]]. The exact list response defines id, created, object, owned_by and optional shutdown_date.

### Ours vs theirs

This verifies the inventory limitation. It does not prove an industry-wide ranking or the reliability of an undocumented dashboard endpoint. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? This verifies the inventory limitation. It does not prove an industry-wide ranking or the reliability of an undocumented dashboard endpoint.

Related source identities: [[anthropicndmodels|LIT-094]], [[google2026models|LIT-096]], [[ollamandmodels|LIT-098]], [[gem492-feature-request-machine-readable-model-capabilities-api-5-by-j-fe|LIT-492]], [[gem539-vllm-serving-and-parser-contracts|LIT-539]].
