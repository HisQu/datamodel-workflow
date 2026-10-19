---
key: ollamandcontext
aliases: ["LIT-099"]
lit_ids: ["LIT-099"]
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
# Context length

**Ollama contributors** · Official publisher material; see fullcitation · undated / unknown

**Full citation:** Ollama contributors. *Context length*. Ollama documentation. Undated living documentation, retrieved 2026-10-19.

Primary evidence: [source 1](https://docs.ollama.com/context-length)

Stable key: `ollamandcontext` · LIT aliases: LIT-099 · Area: `capabilities`
<!-- /meta -->

## Claims

Origin: [LIT-099 in the completed audit](../../../literature/provider-capability-apis-and-registries.md#lit-099--ollama-effective-context). Report: [supplied original](../../../2026-10-20-gpt6-pro/capability-discovery.md). Identity: verified. Source-bundle support: **yes**. Audit checked: **2026-10-19**.

**Audit citation:** Ollama contributors. *Context length*. Ollama documentation. Undated living documentation, retrieved 2026-10-19.

**C-099, attributed report claims:** Two installations of the same nominal model can have different practical limits due to local deployment configuration. **Support: yes. Identity/URL: verified. Checked: 2026-10-19.** No local Ollama instance was contacted.

## Numbers

No empirical performance numbers were separately audited for this entry. Documented versions, limits or settings in the summary retain their source scope; they are not DMW measurements.

## Techniques

The following source summary is copied exactly from the completed audit; it is not a full-text extract:

Runtime context allocation is configurable and depends on available memory and settings. Running-model inspection can show the allocated context. Thus architecture metadata alone cannot certify the request capacity of the deployed runtime. This supports keeping declared maxima, configured capacity and observations separate.

## For DMW

Design references: `CAP-1`, `CAP-2`, `CAP-3`, `CAP-4`, `CAP-5`. Topic: [[Provider capabilities]].

Thus architecture metadata alone cannot certify the request capacity of the deployed runtime.

## Ours vs theirs

Source-linked comparison advice from the audit. These are proposals, not accepted decisions:


- **REC-CAP-06 — Limits and local deployments. New idea not yet covered in full.** CAP vocabulary has context/output keys but does not preserve every input/combined/configured limit distinction. Suggestion: retain separate declared input, output, combined context and configured runtime capacity, using effective local capacity for matching when known. Evidence: LIT-096, LIT-098–LIT-099, LIT-107.

- **REC-CAP-10 — Resolution precedence. Design differs (how).** CAP-3 fixes project override, host override, reported, probed, observed. The report proposes scope/field-aware precedence and sometimes ranks observations above reports. Suggestion: ask Johannes whether same-scope operational failures should constrain advertised support; preserve competing evidence and explicit overrides, without replacing the current order automatically. Evidence: LIT-093–LIT-099, LIT-108; no source mandates one universal resolver.

## Open questions

Evidence gap: Thus architecture metadata alone cannot certify the request capacity of the deployed runtime.

Reading status: **skimmed**. Coverage: Relevant official documentation sections described in the source summary; no exhaustive section inventory supplied. No claim of full-paper study or independent replication.

[Research index](../../../index.md) · [Implications for DMW](../../../implications-for-dmw.md) · [[00 Index]]

## Gemini report attribution: LIT-099 · Provider capabilities

[[Gemini Provider capabilities]] · [Completed source audit](../../../literature/gemini/capability-discovery.md) · [Captured report](../../../2026-10-20-gemini/multi-provider-capability-discovery.md). Checked 2026-10-19; report label 2026-10-20. This attribution does not replace any earlier report verdict.

**Actual audit citation:** Ollama contributors. *Context length*. Publisher/platform: docs.ollama.com. Undated living documentation; reused original source. Retrieved/checked 2026-10-19.

**Source identity:** verified. **This report’s source-bundle support:** partly.

### English source summary

Context allocation depends on settings and available memory. The page shows runtime inspection with ollama ps and says cloud models use maximum context by default. Model metadata, request options and allocated runtime context are different facts. A show parameters example cannot substitute for every one of them.

### Checks, version and read scope

** Setting context length and checking allocated context.

Imported evidence only. This integration performed no primary-source reading. A title, abstract, registry response or working URL does not mean full text was read. Revision and date limits are retained in the citation above.

### Attributed claims and verdicts

Ledger rows retain their original denominators and verdicts.

| Claim ID | Report assertion | Verdict | Evidence / qualification |
|---|---|---|---|
| GEM-CL-CAP-14 | num_ctx read from show proves active allocated capacity and guarantees over-limit prompts hard-fail. | no | LIT-098, LIT-099. Configuration defaults, request settings, allocated runtime and overflow behavior are distinct. This guarantee is not established. |
| GEM-CL-CAP-15 | Cloud output limits need a fallback of 32768 when absent. | partly | LIT-498, LIT-099. 32768 is the plugin's fallback, not a verified provider limit or a DMW requirement. Keep unknown instead. |

### Numbers and setup limits

Context allocation depends on settings and available memory.

The claim rows above retain the reported numerical conditions and corrections. No DMW benchmark, hardware measurement or independent reproduction was performed by this integration. Conditions absent from the imported source record remain unknown.

### For DMW

Use this source for Context length evidence within [[Provider capabilities]]. The page shows runtime inspection with ollama ps and says cloud models use maximum context by default. Model metadata, request options and allocated runtime context are different facts.

### Ours vs theirs

Model metadata, request options and allocated runtime context are different facts. A show parameters example cannot substitute for every one of them. The report-level comparison and advisory recommendations are in [[Gemini Provider capabilities]].

### Open questions

What evidence would close the following source-specific gap for the intended DMW workflow? Model metadata, request options and allocated runtime context are different facts. A show parameters example cannot substitute for every one of them.

Related source identities: [[ollamandmodels|LIT-098]], [[gem498-pi-ollama-cloud-packages-pi|LIT-498]].
